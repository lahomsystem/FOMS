"""옛 알림 코드와 새 알림 코드를 같은 자료로 한 번씩 돌려, 남긴 것이 모두 같은지 견준다."""

import datetime as dt
import logging
import re
import sys
import types
from contextlib import contextmanager
from functools import partial

from sqlalchemy import event

from db import db_session, engine
from models import (
    Notification,
    NotificationEvent,
    NotificationPushSubscription,
    NotificationUserState,
    Order,
)
from tests.support.users import create_user

NOW = dt.datetime(2026, 3, 2, 1, 0, 0)
#: 시간대까지 적은 같은 시각. 시간대가 없으면 컴퓨터마다 다른 시각으로 읽는 함수에 넘긴다.
NOW_UTC = NOW.replace(tzinfo=dt.timezone.utc)
_TIME = re.compile(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d(\.\d+)?")

person = partial(create_user, password="x", hash_password=False, commit=False, role="STAFF")


class PushError(Exception):
    """pywebpush 가 내는 예외 흉내. `code` 가 없으면 답 자체가 없었던 것이다."""

    def __init__(self, code=None):
        super().__init__(f"push {code}")
        self.response = types.SimpleNamespace(status_code=code) if code else None


class PushService:
    """주소마다 정해 둔 답을 하는 가짜 푸시 서비스. 받은 것을 그대로 적어 둔다."""

    def __init__(self, answers=None):
        self.answers = answers or {}
        self.calls = []

    def __call__(self, info, data, **options):
        self.calls.append((repr(info), data, repr(sorted(options.items()))))
        # 진짜 꾸러미도 받은 dict 에 주소를 써 넣는다. 한 dict 를 돌려쓰면 다음 부름의 기록에 드러난다.
        options["vapid_claims"]["aud"] = info["endpoint"]
        options["headers"]["seen"] = "1"
        answer = self.answers.get(info["endpoint"])
        if answer is not None:
            raise answer


def order(name="홍길동", **data):
    """주문 한 건."""
    row = Order(received_date="2026-03-01", customer_name="김철수", phone="010-0000-0000", address="서울",
                product="붙박이장", structured_data={"parties": {"customer": {"name": name}}, **data})
    db_session.add(row)
    db_session.flush()
    return row


def notice(ntype="DRAWING_REVISION", minutes_ago=0, **values):
    """알림 한 줄. `minutes_ago` 는 멈춰 둔 지금부터 몇 분 전에 만들었는지다."""
    values = {"target_type": "USER", "title": "알림", "message": "글", "is_urgent": False,
              "created_at": NOW - dt.timedelta(minutes=minutes_ago), **values}
    row = Notification(notification_type=ntype, **values)
    db_session.add(row)
    db_session.flush()
    return row


def receiver(notif, user, status="pending", *endpoints, **values):
    """`user` 가 알림을 받는 줄과 그 사람의 기기들."""
    db_session.add(NotificationUserState(notification_id=notif.id, user_id=user.id, recipient_source="target_user",
                                         last_delivery_status=status, **values))
    for endpoint in endpoints:
        db_session.add(NotificationPushSubscription(user_id=user.id, endpoint=endpoint, p256dh="p", auth="a"))
    db_session.flush()


class _Lines(logging.Handler):
    def __init__(self):
        super().__init__(logging.DEBUG)
        self.lines = []

    def emit(self, record):
        self.lines.append((record.name, record.levelname, record.getMessage(), bool(record.exc_info)))


@contextmanager
def _watch(monkeypatch):
    """SQL · 기록 글 · 커밋 차례를 적는다. 커밋은 자료를 다시 지울 수 있게 flush 로 바꾼다."""
    steps, logs, session = [], _Lines(), db_session()

    def on_sql(_conn, _cursor, statement, parameters, _context, _many):
        steps.append(("sql", statement, _TIME.sub("<때>", repr(parameters))))

    def commit():
        steps.append(("commit",))
        session.flush()

    root = logging.getLogger()
    level = root.level
    with monkeypatch.context() as patch:
        patch.setattr(session, "commit", commit)
        patch.setattr(session, "rollback", lambda: steps.append(("rollback",)))
        patch.setattr(db_session, "remove", lambda: steps.append(("remove",)))
        event.listen(engine, "before_cursor_execute", on_sql)
        root.addHandler(logs)
        root.setLevel(logging.INFO)
        try:
            yield steps, logs.lines
        finally:
            root.setLevel(level)
            root.removeHandler(logs)
            event.remove(engine, "before_cursor_execute", on_sql)


def _saved():
    """알림에 딸린 표에 남은 것."""
    db_session.flush()
    db_session.expire_all()
    events = [(e.notification_id, e.user_state_id, e.recipient_user_id, e.event_type, e.channel, e.endpoint_hash,
               e.metadata_json) for e in db_session.query(NotificationEvent).order_by(NotificationEvent.id)]
    states = [(s.notification_id, s.user_id, s.recipient_source, s.last_delivery_status, s.read_at)
              for s in db_session.query(NotificationUserState).order_by(NotificationUserState.id)]
    devices = [(d.endpoint, d.revoked_at)
               for d in db_session.query(NotificationPushSubscription).order_by(NotificationPushSubscription.id)]
    return {"events": events, "states": states, "devices": devices}


def run(monkeypatch, seed, call, answers=None, installed=True):
    """자료를 심고 `call(심은 것)` 을 부른 뒤, 남긴 것을 모두 돌려주고 자료를 지운다."""
    service = PushService(answers)
    module = types.ModuleType("pywebpush") if installed else None
    if module:
        module.webpush, module.WebPushException = service, PushError
    monkeypatch.setitem(sys.modules, "pywebpush", module)
    try:
        seeded = seed()
        db_session.flush()
        db_session.expire_all()
        with _watch(monkeypatch) as (steps, logs):
            try:
                answer = call(seeded)
            except Exception as exc:  # noqa: BLE001 — 예외가 나는 것까지 옛것과 같아야 한다
                answer = (type(exc).__name__, str(exc))
        return {"answer": answer, "pushes": service.calls, "steps": steps, "logs": logs, **_saved()}
    finally:
        db_session.rollback()
        db_session.expunge_all()


def same(monkeypatch, seed, old, new, **options):
    """옛것과 새것을 차례로 돌려 모두 같은지 보고, 새것이 남긴 것을 돌려준다."""
    before = run(monkeypatch, seed, old, **options)
    after = run(monkeypatch, seed, new, **options)
    for part, value in before.items():
        assert after[part] == value, part
    return after
