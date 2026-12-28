"""옛 tasks.py 와 새 tasks.py 를 같은 장면으로 나란히 돌려 견준다(사본의 tests/areas/frame/ 에 잠깐 복사해 돌리고 지운다).

견주는 것: 돌려준 값 · 오류 종류와 글 · 네이버 요청 · 대기열과 푸시 · 바뀐 DB 줄 · commit/rollback 차례(naver_twin),
여기에 더해 작업 로거의 기록 · close/remove/commit/rollback 부름 차례 · 바깥 흉내를 부른 모습.
바깥(네이버 · 채널톡 · 푸시 · 지도 · 저장소)은 모두 흉내다.
"""

from __future__ import annotations

import collections
import json
import logging
import os
import random
import subprocess
import sys
import types
from pathlib import Path
from unittest import mock

import pytest
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from db import db_session
from foms.services.integrations.naver_commerce.fulfillment import FulfillmentError
from foms.services.jobs import tasks as NEW
from models import ExternalOrderLink, Notification, Order, OrderAttachment
from tests.support.naver_twin import Twin, differences

ROOT = Path(NEW.__file__).resolve().parents[3]
ROUNDS = int(os.environ.get("W2_ROUNDS", "120"))
FUL = "foms.services.integrations.naver_commerce.fulfillment:"
LOG_SEEN: dict[str, collections.Counter] = {}


def _load_old():
    kept = ROOT.parent / "w2_old_tasks.py"
    source = kept.read_text(encoding="utf-8") if kept.exists() else subprocess.run(
        ["git", "show", "39592d011:foms/services/jobs/tasks.py"], cwd=ROOT,
        capture_output=True, check=True).stdout.decode("utf-8")
    module = types.ModuleType("foms.w2_old_tasks")
    module.__file__ = NEW.__file__
    sys.modules[module.__name__] = module
    exec(compile(source, str(ROOT / "w2_old_tasks.py"), "exec"), module.__dict__)
    return module


OLD = _load_old()
assert OLD.run_naver_fulfillment_task.__code__ is not NEW.run_naver_fulfillment_task.__code__


def boom(kind: str = "db"):
    if kind == "db":
        raise OperationalError("SELECT 1", {}, Exception("db down"))
    if kind == "rule":
        raise FulfillmentError("네이버가 거절했다")
    raise RuntimeError("밖에서 넘어짐")


class Capture(logging.Handler):
    def __init__(self, events: list) -> None:
        super().__init__(logging.DEBUG)
        self.events = events

    def emit(self, record: logging.LogRecord) -> None:
        name = "tasks" if record.name in ("foms.services.jobs.tasks", "foms.w2_old_tasks") else record.name
        self.events.append(("log", name, record.levelname, record.getMessage(),
                            record.exc_info[0].__name__ if record.exc_info else None))


def observed(function, events: list, fail: dict):
    """작업을 부르는 동안 로그 · 세션 부름을 적고, ``fail`` 대로 DB 를 넘어뜨린다."""

    def run(*args, **kwargs):
        loggers = [logging.getLogger("foms.services.jobs.tasks"), logging.getLogger("foms.w2_old_tasks")]
        handler = Capture(events)
        kept = [(lg.level, lg.disabled) for lg in loggers]
        for lg in loggers:
            lg.addHandler(handler)
            lg.setLevel(logging.DEBUG)
            lg.disabled = False
        count: collections.Counter = collections.Counter()

        def step(name, real):
            def method(self, *a, **k):
                count[name] += 1
                events.append((name,))
                if fail.get(name) == count[name]:
                    boom()
                return real(self, *a, **k)

            return method

        patches = [mock.patch.object(Session, name, step(name, getattr(Session, name)))
                   for name in ("query", "commit", "rollback", "close")]
        real_remove = db_session.remove
        patches.append(mock.patch.object(db_session, "remove",
                                         lambda: (events.append(("remove",)), real_remove())[1]))
        if fail.get("open"):
            class Broken:
                def __call__(self):
                    events.append(("open",))
                    boom()

                def remove(self):
                    events.append(("remove",))

            patches.append(mock.patch("db.db_session", Broken()))
        for patch in patches:
            patch.start()
        try:
            result = function(*args, **kwargs)
            events.append(("return", repr(result)))
            return result
        except BaseException as error:
            events.append(("raise", type(error).__name__, str(error)))
            raise
        finally:
            for patch in reversed(patches):
                patch.stop()
            for lg, (level, disabled) in zip(loggers, kept):
                lg.removeHandler(handler)
                lg.setLevel(level)
                lg.disabled = disabled

    return run


# ---- 장면: (자리 인자, 이름 인자, 가짜, DB 넘어뜨리기, 대기열 켬) ----


def one(rng, *values):
    return rng.choice(values)


def rarely(rng, value, chance=0.25):
    return value if rng.random() < chance else None


def teller(events: list, label: str, answer):
    def fake(*args, **kwargs):
        shown = [a if isinstance(a, (str, int, float, bool, type(None), list, dict)) else type(a).__name__ for a in args]
        extra = {k: (v if isinstance(v, (str, int, float, bool, type(None), list, dict)) else repr(type(v).__name__))
                 for k, v in kwargs.items()}
        events.append(("call", label, repr(shown), repr(extra)))
        return answer(*args, **kwargs) if callable(answer) else answer

    return fake


def pick(rng, ok, *bad, chance=0.3):
    return rng.choice(bad) if rng.random() < chance else ok


def thumbnail(rng, ids, ev):
    attachment = one(rng, ids["plain"], ids["plain"], ids["thumbed"], 999999, str(ids["plain"]), "abc", None, 0)
    key = one(rng, "k/a.jpg", "k/a.jpg", "k/a.jpg", "", None)
    answer = pick(rng, {"success": True, "thumbnail_key": "t/a.jpg"}, {"success": False},
                  {"success": True, "thumbnail_key": None}, {"success": True}, "raise")

    def generate(k):
        return boom("out") if answer == "raise" else answer

    storage = types.SimpleNamespace(generate_thumbnail_from_storage_key=teller(ev, "thumb", generate))
    get = (lambda: boom("out")) if rng.random() < 0.05 else (lambda: storage)
    fail = one(rng, {}, {}, {}, {"query": 1}, {"commit": 1}, {"open": 1})
    return (attachment, key), {}, {"foms.services.storage:get_storage": get}, fail


def list_thumb(rng, ids, ev):
    key = one(rng, "k/a.jpg", "k/b.png", 7, "", None)
    size = one(rng, None, 320, 640, "640", "x")
    broken = rng.random() < 0.2
    make = teller(ev, "list_thumb", lambda k, size: boom("out") if broken else f"made-{k}-{size}")
    args = (key,) if size is None else (key, size)
    return args, {}, {"attr:create_list_thumb": make}, {}


def part_thumb(rng, ids, ev):
    key = one(rng, "k/a.jpg", "k/a.jpg", 7, "", None)
    answer = one(rng, "created", "exists", "missing_source", "store_failed", "raise")
    make = teller(ev, "part_thumb", lambda k: boom("out") if answer == "raise" else answer)
    return (key,), {}, {"attr:create_part_thumb": make,
                        "attr:release_part_thumb_lock": teller(ev, "release", None)}, {}


def heic(rng, ids, ev):
    args = (one(rng, 3, "4", "x", 0, None), one(rng, "k/a.heic", "k/a.heic", "", None))
    broken = rng.random() < 0.25
    make = teller(ev, "heic", lambda *a: boom("out") if broken else {"success": True, "id": a[0]})
    return args, {}, {"foms.services.order_attachment_heic:convert_order_attachment_heic": make}, {}


def geocode(rng, ids, ev):
    order = one(rng, ids["order"], ids["order"], ids["order"], 999999, str(ids["order"]), "x", None, 0)
    outcome = one(rng, "success", "success", "failed", "skipped", "raise")

    def apply(row):
        row.address = f"새 주소 {outcome}"
        return boom("out") if outcome == "raise" else outcome

    fail = one(rng, {}, {}, {}, {"query": 1}, {"commit": 1}, {"open": 1})
    return (order,), {}, {"foms.services.geocode_helpers:apply_geocode_to_order": teller(ev, "geo", apply)}, fail


def channeltalk(rng, ids, ev):
    event = one(rng, 5, 17, "8", None, 0)
    broken = one(rng, None, None, "out", "db")
    make = teller(ev, "inbound", lambda _i: boom(broken) if broken else None)
    return (event,), {}, {"foms.services.channel_inbound:process_inbound_job": make}, {}


def push(rng, ids, ev):
    number = one(rng, 5, "7", "x", None, 0)
    broken = one(rng, None, None, "out", "db")
    make = teller(ev, "send", lambda *_a, **_k: boom(broken) if broken else {"sent": 1})
    return (number,), {}, {"foms.services.notifications.push_sender:send_push_for_notification": make}, {}


def refresh_queue(rng, ev):
    answer = one(rng, True, True, False, "raise")
    return teller(ev, "enqueue_refresh", lambda *_a, **_k: boom("out") if answer == "raise" else answer)


def fulfillment(rng, ids, ev):
    action = one(rng, "confirm", "dispatch", "cancel", "return", "return-reject", "cancel-approve", "return-approve",
                 " Cancel ", "nope", None)
    link = one(rng, ids["link"], ids["link"], ids["link"], str(ids["link"]), "abc", None)
    how = one(rng, "ok", "ok", "ok", "rule", "out", "db")
    record = one(rng, "ok", "ok", "raise", "raise_db")

    def service(name):
        def run(session, client, **kwargs):
            row = session.get(ExternalOrderLink, ids["link"])
            row.triage_state = {"did": name}
            if how != "ok":
                boom(how)
            return {"did": name, "link_id": kwargs["link_id"]}

        return teller(ev, name, run)

    def note(session, **kwargs):
        row = session.get(ExternalOrderLink, ids["link"])
        row.triage_state = {"failed": kwargs["reason"]}
        if record != "ok":
            boom("db" if record == "raise_db" else "out")

    fakes = {FUL + name: service(name) for name in (
        "confirm_place_order", "dispatch_order", "cancel_order", "request_return", "reject_return",
        "approve_cancel", "approve_return")}
    fakes[FUL + "record_task_failure"] = teller(ev, "record", note)
    fakes["foms.services.jobs.queue:enqueue_naver_refresh"] = refresh_queue(rng, ev)
    if rng.random() < 0.05:
        fakes["foms.services.integrations.naver_commerce.client:NaverCommerceClient"] = lambda: boom("out")
    kwargs = {}
    for name, values in (("actor_user_id", (1, None)), ("reason", ("PRODUCT_UNSATISFIED", "", None, 3)),
                         ("detail", ("상세", None)), ("approve", (True, False, 0, "y")),
                         ("product_order_ids", (None, [], ["P-1"], ("P-1", "P-2")))):
        if rng.random() < 0.6:
            kwargs[name] = rng.choice(values)
    fail = one(rng, {}, {}, {}, {}, {"commit": 1}, {"commit": 2}, {"rollback": 1}, {"open": 1})
    return (link, action), kwargs, fakes, fail


def add_notifications(session, rng_types):
    for index, kind in enumerate(rng_types):
        session.add(Notification(notification_type=kind, title=f"알림 {index}"))


def push_fake(rng, ev, fakes):
    answers = [one(rng, "yes", "no", "none", "raise") for _ in range(4)]

    def enqueue(number, db=None):
        answer = answers[number % 4]
        if answer == "raise":
            boom("out")
        return {"yes": {"enqueued": True}, "no": {"enqueued": False, "reason": "off"}, "none": None}[answer]

    fakes["foms.services.notifications.push_sender:enqueue_push_for_notification"] = teller(ev, "push", enqueue)


def made(rng):
    return [one(rng, "NAVER_ORDER_CLAIMED", "NAVER_APP_EXPIRY", "OTHER") for _ in range(rng.randrange(0, 5))]


def refresh(rng, ids, ev):
    link = one(rng, ids["link"], ids["link"], ids["link"], str(ids["link"]), "abc", None)
    how = one(rng, "ok", "ok", "ok", "out", "db")
    kinds = made(rng)

    def household(session, client, link_id):
        add_notifications(session, kinds)
        if how != "ok":
            session.flush()
            boom(how)
        return {"link": link_id, "made": len(kinds)}

    fakes = {"foms.services.integrations.naver_commerce.claim_watch:refresh_household": teller(ev, "household", household)}
    push_fake(rng, ev, fakes)
    fail = one(rng, {}, {}, {}, {}, {"query": 1}, {"query": 2}, {"commit": 1}, {"rollback": 1}, {"open": 1})
    args = (link,) if rng.random() < 0.5 else (link, one(rng, 1, None))
    return args, {}, fakes, fail


def backfill(rng, ids, ev):
    start = one(rng, "2026-09-01T00:00:00+09:00", "2026-09-01T00:00:00", "어제", None)
    end = one(rng, "2026-09-03T00:00:00+09:00", "2026-09-03T00:00:00+09:00", "", 5)
    how = one(rng, "ok", "ok", "out", "db")

    def run(session, start, end, dry_run):
        add_notifications(session, ["OTHER"])
        if how != "ok":
            session.flush()
            boom(how)
        session.commit()
        return {"from": start.isoformat(), "to": end.isoformat(), "dry": dry_run}

    args = (start, end) if rng.random() < 0.5 else (start, end, one(rng, True, False, 1, ""))
    fail = one(rng, {}, {}, {}, {"commit": 1}, {"rollback": 1}, {"open": 1})
    return args, {}, {"foms.services.integrations.naver_commerce.backfill:run_backfill": teller(ev, "backfill", run)}, fail


def order_sync(rng, ids, ev):
    how = one(rng, "ok", "ok", "ok", "out", "db")
    kinds = made(rng)

    def sweep(session, dry_run):
        add_notifications(session, kinds)
        if how != "ok":
            session.flush()
            boom(how)
        session.commit()
        return {"made": len(kinds), "dry": dry_run}

    fakes = {"foms.services.integrations.naver_commerce.ingest:run_sweep": teller(ev, "sweep", sweep)}
    push_fake(rng, ev, fakes)
    fail = one(rng, {}, {}, {}, {}, {"query": 1}, {"query": 2}, {"commit": 1}, {"rollback": 1}, {"open": 1})
    args = () if rng.random() < 0.5 else (one(rng, True, False),)
    return args, {}, fakes, fail


def settle(rng, ids, ev):
    how = one(rng, "ok", "ok", "ok", "out", "db")

    def run(session, client, **kwargs):
        add_notifications(session, ["OTHER"])
        if how != "ok":
            session.flush()
            boom(how)
        session.commit()
        return {"ok": True, "trigger": kwargs["trigger"]}

    kwargs = {}
    for name, values in (("actor_user_id", (1, None)), ("backfill_from", (None, "", "2026-09-01", "어제")),
                         ("dry_run", (True, False, 1))):
        if rng.random() < 0.6:
            kwargs[name] = rng.choice(values)
    fakes = {"foms.services.integrations.naver_commerce.settle_sync:run_settle_sync": teller(ev, "settle", run)}
    fail = one(rng, {}, {}, {}, {"rollback": 1}, {"open": 1})
    return (), kwargs, fakes, fail


def brain(rng, ids, ev):
    number = one(rng, 3, "4", "x", None)
    broken = one(rng, None, None, "out", "db")
    make = teller(ev, "brain", lambda i: boom(broken) if broken else f"done {i}")
    return (number,), {}, {"foms.services.brain.change_request_job:run_change_request_job": make}, {}


JOBS = {
    "create_thumbnail_for_attachment": thumbnail,
    "create_list_thumb_for_key": list_thumb,
    "create_part_thumb_for_key": part_thumb,
    "convert_heic_attachment": heic,
    "geocode_order_address": geocode,
    "process_channeltalk_inbound": channeltalk,
    "send_push_for_notification_task": push,
    "run_naver_fulfillment_task": fulfillment,
    "run_naver_refresh_task": refresh,
    "run_naver_backfill_task": backfill,
    "run_naver_order_sync_task": order_sync,
    "run_naver_settle_sync_task": settle,
    "run_brain_change_request_task": brain,
}


@pytest.fixture
def seeded(app) -> dict:
    order = Order(received_date="2026-09-01", customer_name="가", phone="-", address="옛 주소", product="장")
    db_session.add(order)
    db_session.flush()
    plain = OrderAttachment(order_id=order.id, filename="a.jpg", file_type="image", storage_key="k/a.jpg")
    thumbed = OrderAttachment(order_id=order.id, filename="b.jpg", file_type="image", storage_key="k/b.jpg",
                              thumbnail_key="t/old.jpg")
    link = ExternalOrderLink(channel="NAVER", external_id="P-1", external_order_no="N-1", sync_status="LINKED",
                             raw_snapshot={})
    old_note = Notification(notification_type="NAVER_ORDER_CLAIMED", title="전부터 있던 알림")
    db_session.add_all([plain, thumbed, link, old_note])
    db_session.commit()
    return {"order": order.id, "plain": plain.id, "thumbed": thumbed.id, "link": link.id}


class Sink(list):
    """가짜가 적는 곳. 지금 도는 쪽의 목록으로 바꿔 끼운다."""

    current: list

    def append(self, item) -> None:
        self.current.append(item)


def reset(seeded: dict) -> None:
    """앞 판에서 새 코드가 남긴 것을 걷어, 판마다 같은 자료에서 시작한다."""
    db_session.rollback()
    db_session.get(Order, seeded["order"]).address = "옛 주소"
    db_session.get(OrderAttachment, seeded["plain"]).thumbnail_key = None
    db_session.get(ExternalOrderLink, seeded["link"]).triage_state = None
    db_session.query(Notification).filter(Notification.title != "전부터 있던 알림").delete()
    db_session.commit()


@pytest.mark.parametrize("name", list(JOBS))
def test_old_and_new_do_the_same(app, seeded, name) -> None:
    rng = random.Random(f"w2-{name}")
    tally: collections.Counter = collections.Counter()
    for index in range(ROUNDS):
        reset(seeded)
        queue_on = rng.random() > 0.15
        sink = Sink()
        sink.current = []
        args, kwargs, fakes, fail = JOBS[name](rng, seeded, sink)

        twin = Twin(db_session, app)
        twin.queue_on = queue_on
        patches = []
        for key, fake in fakes.items():
            if key.startswith("attr:"):
                patches.extend(mock.patch.object(module, key[5:], fake) for module in (OLD, NEW))
            else:
                twin.swap(key, fake)

        sides = []
        wrapped = []
        for module in (OLD, NEW):
            events: list = []
            sides.append(events)
            run = observed(getattr(module, name), sink, fail)

            def call(*a, _run=run, _events=events, **k):
                sink.current = _events
                return _run(*a, **k)

            wrapped.append(call)
        for patch in patches:
            patch.start()
        try:
            old, new = twin.both((wrapped[0], wrapped[1]), *args, **kwargs)
        finally:
            for patch in reversed(patches):
                patch.stop()
        db_session.rollback()

        where = f"{name} #{index} {args} {kwargs} {fail} queue={queue_on}"
        apart = differences(old, new)
        assert not apart, where + "\n" + json.dumps(apart, ensure_ascii=False, indent=1)
        assert sides[0] == sides[1], f"{where}\n옛 {sides[0]}\n새 {sides[1]}"
        mine = sides[1]
        last = mine[-1]
        tally["compared"] += 1
        tally["returned" if last[0] == "return" else f"raise:{last[1]}"] += 1
        for kind, label in (("log", "logged"), ("call", "called_outside"), ("close", "closed_session")):
            if any(event[0] == kind for event in mine):
                tally[label] += 1
        if new.db:
            tally["changed_rows"] += 1
        if new.queue:
            tally["queued_or_pushed"] += 1
        for event in mine:
            if event[0] == "log":
                LOG_SEEN.setdefault(name, collections.Counter())[event[3][:40]] += 1
    print(f"\nW2TWIN {name} {dict(sorted(tally.items()))}")
    print(f"W2LOG {name} {dict(LOG_SEEN.get(name, {}))}")
    assert tally["returned"] > 0
