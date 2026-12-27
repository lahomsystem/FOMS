"""시공 처리 요청을 옛 코드와 새 코드에 똑같이 보내, 답 · DB 에 남은 줄 · 저장과 알림의 차례를 나란히 돌려준다.

두 번째로 보내기 전에 모든 표를 처음 모습으로 되돌린다. 그래서 두 코드는 똑같은 자료에서 시작한다.
"""
from __future__ import annotations

import datetime as dt
import json
import re
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any, NamedTuple, Optional

from sqlalchemy import event

from db import db_session
from foms.core.clock import get_today_kst
from models import Order, User
from tests.support.company_admin_compare import read_rows, restore_rows
from tests.support.construction_work_paths import patch_target
from tests.support.session_login import login_user
from tests.support.users import make_user

AREA = "construction_work"

#: 가짜로 바꿔 부른 차례를 적는 알림.
_NOTICES = ("complete_notify_partner", "complete_notify_done", "visit_notify_partner", "visit_notify_done",
            "undo_notify_partner", "undo_notify_done", "as_room_send")
#: 지금 시각으로 보는 폭. 두 요청은 몇 초 안에 끝난다.
_NOW = dt.timedelta(minutes=10)
_TIME = re.compile(r"\d{4}-\d\d-\d\d([T ])\d\d:\d\d:\d\d(\.\d+)?(Z|[+-]\d\d:\d\d)?")
_UUID = re.compile(r"\b[0-9a-f]{8}-?[0-9a-f]{4}-?[0-9a-f]{4}-?[0-9a-f]{4}-?[0-9a-f]{12}\b")


class Ask(NamedTuple):
    """시공 처리 주소로 보낼 요청 하나. `path` 는 `/api/orders/<번호>/construction/` 뒤에 붙는다."""

    path: str
    #: 보낼 본문. 함수면 그때의 주문 문서를 넣어 부른 값을 보낸다(앞 요청이 만든 번호를 쓸 때).
    body: Any = {}
    key: Optional[str] = None
    method: str = "POST"


class Told(NamedTuple):
    """요청을 다 보낸 뒤 남은 것."""

    replies: list[tuple[int, Any]]
    rows: dict[str, Any]
    steps: list[Any]


class Both(NamedTuple):
    """같은 요청을 받은 두 코드의 결과."""

    old: Told
    new: Told


def ask_about_order(app: Any, monkeypatch: Any, asks: list[Ask], *, stage: str = "CONSTRUCTION",
                    doc: Optional[dict[str, Any]] = None, user: Optional[User] = None, deleted: bool = False,
                    order_id: int = 0, order: Optional[Order] = None, **more: Any) -> Both:
    """주문을 하나 만들어 두 코드에 묻고, 남은 것이 똑같은지 확인한 뒤 돌려준다.

    Args:
        user: 누르는 사람. 비우면 시공팀 직원이다.
        order_id: 만든 주문 말고 다른 번호로 물을 때 쓴다.
        order: 미리 만든 주문. 첨부처럼 딸린 자료를 먼저 심을 때 쓴다. `stage` · `doc` · `deleted` 는 보지 않는다.
    """
    order = order or make_order("DELETED" if deleted else stage, stage, doc or {})
    both = ask_both(app, monkeypatch, user or installer(), order_id or order.id, asks, **more)
    apart = _apart([both.old.replies, both.old.steps, both.old.rows], [both.new.replies, both.new.steps, both.new.rows])
    assert not apart, apart[:5]
    return both


def installer() -> User:
    """시공팀 직원."""
    return make_user("installer", role="STAFF", team="CONSTRUCTION")


def split_items(first: str, second: str) -> dict[str, Any]:
    """제품 둘을 오늘과 닷새 뒤로 나눠 시공하는 주문의 제품 칸."""
    return {"items": [{"uid": first, "product_name": "화장대", "construction_date": today()},
                      {"uid": second, "product_name": "신발장", "construction_date": today(5)}]}


def make_order(status: str, stage: str, doc: dict[str, Any]) -> Order:
    """오늘 시공하는 주문. `doc` 은 주문 문서에 얹는다."""
    order = Order(received_date="2026-11-01", customer_name="홍길동", phone="010-0000-0000", address="서울시 가짜로 1",
                  product="붙박이장", status=status, manager_name="김철수", is_erp_order=True, erp_stage_code=stage,
                  structured_data={"workflow": {"stage": stage}, "schedule": {"construction": {"date": today()}},
                                   "shipment": {"construction_workers": ["이영희"]}, **doc})
    db_session.add(order)
    db_session.commit()
    return order


def ask_both(app: Any, monkeypatch: Any, user: User, order_id: int, asks: list[Ask],
             arrange: Callable[[Any], None] = lambda patch: None, fail_commit: int = 0) -> Both:
    """옛 코드에 차례로 요청하고, 표를 되돌린 뒤 새 코드에 같은 요청을 한다.

    Args:
        arrange: 코드를 고른 뒤 바꿔치기할 것이 있으면 여기서 한다.
        fail_commit: 몇 번째 저장(commit)에서 오류를 낼지. 0 이면 내지 않는다.
    """
    user_id = user.id
    before = read_rows()
    results = []
    for name in ("old", "new"):
        restore_rows(before)
        for limiter in app.extensions.get("limiter", set()):
            limiter.reset()
        with monkeypatch.context() as patch:
            _choose_code(patch, name)
            arrange(patch)
            results.append(_ask(app, patch, user_id, order_id, asks, fail_commit, json.dumps(before, default=str)))
    restore_rows(before)
    return Both(*results)


def _choose_code(patch: Any, name: str) -> None:
    if name == "new":
        patch.setenv("FOMS_NEW_AREAS", AREA)
        patch.delenv("FOMS_NEW_AREAS_PARTIAL", raising=False)
    else:
        patch.delenv("FOMS_NEW_AREAS", raising=False)


def _ask(app: Any, patch: Any, user_id: int, order_id: int, asks: list[Ask], fail_commit: int, before: str) -> Told:
    steps: list[Any] = []
    for notice in _NOTICES:
        patch.setattr(*patch_target(notice), _note(steps, notice))
    client = app.test_client()
    login_user(client, db_session.get(User, user_id))
    db_session.remove()
    replies = []
    with _watch_saves(steps, fail_commit):
        for ask in asks:
            steps.append(ask.path)
            headers = {"Idempotency-Key": ask.key} if ask.key else {}
            reply = client.open(f"/api/orders/{order_id}/construction/{ask.path}", method=ask.method,
                                json=_body(ask, order_id), headers=headers)
            replies.append((reply.status_code, reply.get_json(silent=True) or reply.get_data(as_text=True)))
    return Told(*_steady([replies, read_rows(), steps], before))


def _body(ask: Ask, order_id: int) -> Any:
    if not callable(ask.body):
        return ask.body
    doc = db_session.get(Order, order_id).structured_data
    db_session.remove()
    return ask.body(doc)


def _note(steps: list[Any], notice: str) -> Callable[..., dict[str, bool]]:
    """부른 이름과 받은 값을 적고 아무 데도 보내지 않는 가짜 알림."""

    def fake(*args: Any, **named: Any) -> dict[str, bool]:
        seen = [f"주문 {one.id} {one.erp_stage_code}" if isinstance(one, Order) else one
                for one in args if one is not db_session and not hasattr(one, "commit")]
        steps.append([notice, seen, named])
        return {"success": True}

    return fake


@contextmanager
def _watch_saves(steps: list[Any], fail_commit: int) -> Iterator[None]:
    """저장과 되돌림을 차례대로 적는다. `fail_commit` 번째 저장은 오류로 만든다.

    거래 안의 저장점(savepoint)을 닫는 것은 저장으로 세지 않는다.
    """
    tries: list[int] = []

    def before_commit(session: Any) -> None:
        if session.in_nested_transaction():
            return
        tries.append(1)
        if len(tries) == fail_commit:
            steps.append("저장 오류")
            raise RuntimeError("저장하지 못했습니다")

    def after_commit(_session: Any) -> None:
        if len(tries) > steps.count("저장") + steps.count("저장 오류"):
            steps.append("저장")

    def after_rollback(_session: Any) -> None:
        steps.append("되돌림")

    watched = (("before_commit", before_commit), ("after_commit", after_commit), ("after_rollback", after_rollback))
    for name, listener in watched:
        event.listen(db_session.session_factory, name, listener)
    try:
        yield
    finally:
        for name, listener in watched:
            event.remove(db_session.session_factory, name, listener)


def _apart(old: Any, new: Any, where: str = "") -> list[str]:
    """두 값에서 서로 다른 자리와 그 값."""
    if isinstance(old, dict) and isinstance(new, dict) and old.keys() == new.keys():
        return [line for key in old for line in _apart(old[key], new[key], f"{where}/{key}")]
    if isinstance(old, list) and isinstance(new, list) and len(old) == len(new):
        return [line for spot, pair in enumerate(zip(old, new)) for line in _apart(*pair, f"{where}/{spot}")]
    return [] if old == new else [f"{where}: 옛 {old!r} · 새 {new!r}"]


def _steady(value: Any, before: str) -> Any:
    """부를 때마다 달라지는 값(지금 시각 · 새로 만든 번호)을 견줄 수 있는 글로 바꾼다."""
    now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
    made: dict[str, str] = {}

    def time(match: re.Match[str]) -> str:
        naive = dt.datetime.fromisoformat(match[0].replace("Z", "+00:00")).replace(tzinfo=None)
        for hours, name in ((0, "세계 시각"), (9, "한국 시각"), (24, "하루 뒤 세계 시각")):
            if abs(naive - now - dt.timedelta(hours=hours)) < _NOW:
                return f"지금({name}{match[1]}{'초 아래까지' if match[2] else ''}{match[3] or ''})"
        return match[0]

    def number(match: re.Match[str]) -> str:
        return match[0] if match[0] in before else made.setdefault(match[0], f"새 번호 {len(made) + 1}")

    text = json.dumps(value, ensure_ascii=False, default=_plain)
    return json.loads(_UUID.sub(number, _TIME.sub(time, text)))


def _plain(value: Any) -> str:
    return value.isoformat() if isinstance(value, dt.date) else str(value)


def today(days_later: int = 0) -> str:
    """오늘(한국 날짜). `days_later` 를 주면 그만큼 뒤의 날짜."""
    return (get_today_kst() + dt.timedelta(days=days_later)).isoformat()
