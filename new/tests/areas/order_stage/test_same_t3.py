"""완료 주소와 시공 끝 되돌리기의 새 코드가 옛 코드와 같은 답 · 같은 기록을 내는지 나란히 돌려 본다."""

from __future__ import annotations

import inspect
import itertools
import re
from collections.abc import Callable
from typing import Any

import pytest
from flask import g, jsonify, session

from db import db_session
from foms.api.cs import complete as old_cs
from foms.api.orders import item_construction_done as old_undo
from foms.areas.order_stage.routes import complete as new_routes
from foms.areas.order_stage.service import item_done_undo as new_undo
from foms.services.orders.item_construction_done import DONE_KEY
from models import Order, OrderEvent, OrderMutationReceipt, SecurityLog, User

ORDER_IDS = itertools.count(880_001)
#: 날짜 · 판 번호의 숫자와 겹치지 않는 사람 번호.
USERS = itertools.count(770_001)
UID_A, UID_B = "11111111-aaaa-4aaa-8aaa-111111111111", "22222222-bbbb-4bbb-8bbb-222222222222"
#: 돌릴 때마다 달라지는 값(영수증 번호 · 시각).
_MOVING = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}|\d{4}-\d\d-\d\d[T ]\d\d:\d\d:\d\d[^\"',}]*")


def _user(role: str, team: str | None) -> User:
    n = next(USERS)
    user = User(id=n, username=f"same-t3-{n}", password="x", name="작업자", role=role, team=team, is_active=True)
    db_session.add(user)
    db_session.commit()
    return user


def _order(stage: str, *, sd: dict | None = None, regional: bool = False, deleted: bool = False) -> int:
    data = {"workflow": {"stage": stage},
            "items": [{"uid": UID_A, "product_name": "화장대", "construction_date": "2026-11-05"},
                      {"uid": UID_B, "product_name": "책장", "construction_date": "2026-11-05"}],
            **(sd or {})}
    order = Order(id=next(ORDER_IDS), received_date="2026-01-01", customer_name="손님", phone="010-0000-0000",
                  address="서울", product="장", status="DELETED" if deleted else stage, erp_stage_code=stage,
                  is_erp_order=True, is_regional=regional, structured_data=data)
    db_session.add(order)
    db_session.commit()
    return order.id


def _done() -> dict:
    mark = {"date": "2026-11-05", "at": "2026-11-05T17:40:00+09:00", "by_name": "시공팀", "source": "visit",
            "attempt_id": None}
    return {DONE_KEY: {UID_A: dict(mark), UID_B: dict(mark)}}


def _records(order_id: int, user_id: int) -> list[Any]:
    """주문 · 사건 · 감사 · 영수증에 남은 것."""
    db_session.expire_all()
    order = db_session.get(Order, order_id)
    rows: list[Any] = []
    if order is not None:
        rows.append((order.status, order.erp_stage_code, order.structured_data, order.mutation_version,
                     getattr(order, "completion_date", None)))
    for e in db_session.query(OrderEvent).filter_by(order_id=order_id).order_by(OrderEvent.id):
        rows.append((e.event_type, e.payload, e.created_by_user_id))
    for log in db_session.query(SecurityLog).filter_by(user_id=user_id).order_by(SecurityLog.id):
        rows.append((log.action, log.message, log.detail, log.target_type, log.target_id))
    for r in db_session.query(OrderMutationReceipt).filter_by(actor_user_id=user_id).order_by(OrderMutationReceipt.id):
        rows.append((r.policy_id, r.idempotency_key, r.response_status))
    return rows


def _plain(value: Any, order_id: int, user_id: int, username: str) -> str:
    shown = _MOVING.sub("<때>", repr(value)).replace(str(order_id), "<주문>").replace(username, "<아이디>")
    return shown.replace(str(user_id), "<사람>")


def _reply(app: Any, view: Callable, args: tuple, user_id: int, *, times: int, **asked: Any) -> list[Any]:
    """요청 하나를 ``times`` 번 보내 답을 모은다."""
    replies = []
    for _ in range(times):
        with app.test_request_context("/x", method="POST", **asked):
            session["user_id"] = user_id
            g.current_user = db_session.get(User, user_id)
            response = app.make_response(view(*args))
            headers = {k: v for k, v in response.headers.items() if k not in ("Content-Length", "Date")}
            replies.append((response.status_code, response.get_json(), list(response.get_json()), headers))
        db_session.remove()
    return replies


def _both(app: Any, old: Callable, new: Callable, *, order: Callable[[], int] | None, uid: str | None = None,
          who: tuple = ("ADMIN", None), times: int = 1, **asked: Any) -> list[Any]:
    """같은 자료를 두 벌 만들어 옛것과 새것에 보내고 답과 남은 것을 견준다. 옛 답을 돌려준다."""
    seen = []
    for view in (old, new):
        user = _user(*who)
        user_id, username = user.id, user.username
        order_id = order() if order else 879_999
        args = (order_id,) if uid is None else (order_id, uid)
        replies = _reply(app, view, args, user_id, times=times, **asked)
        seen.append((replies, _plain((replies, _records(order_id, user_id)), order_id, user_id, username)))
    assert seen[0][1] == seen[1][1]
    return seen[0][0]


OLD_CS, NEW_CS = inspect.unwrap(old_cs.api_cs_complete), inspect.unwrap(new_routes.api_cs_complete)
NEW_UNDO = inspect.unwrap(new_routes.api_order_item_construction_done_undo)
CS_QUEST = {"quests": [{"stage": "CS", "status": "OPEN", "team_approvals": {"CS": False}}]}
PUNCH = {"admin_override": True, "reason": "확인함"}
HELD = {"flags": {"hold": True}, "workflow": {"stage": "CS", "hold": {"state": "HELD", "active": True}}}

CS_CASES = {
    "주문 없음": (None, {}, 404),
    "지운 주문": (lambda: _order("CS", deleted=True), {}, 404),
    "판 번호 모양": (lambda: _order("CS"), {"headers": {"If-Match": "abc"}}, 400),
    "판 번호 어긋남": (lambda: _order("CS"), {"headers": {"If-Match": '"99"'}}, 409),
    "관리자 아님": (lambda: _order("CS"), {"json": PUNCH, "who": ("STAFF", "CS")}, 403),
    "뚫기 사유 없음": (lambda: _order("CS"), {"json": {"admin_override": True}}, 422),
    "단계 아님": (lambda: _order("PRODUCTION"), {"json": {}}, 409),
    "승인 남음": (lambda: _order("CS", sd=CS_QUEST), {"json": {}}, 409),
    "보류": (lambda: _order("CS", sd=HELD), {"json": {}}, None),
    "완료": (lambda: _order("CS"), {"json": {}, "headers": {"Idempotency-Key": "cs-1"}, "times": 2}, 200),
    "지방 완료": (lambda: _order("PRODUCTION", regional=True), {"json": {}}, None),
    "뚫고 완료": (lambda: _order("PRODUCTION", sd=CS_QUEST), {"json": PUNCH}, None),
}


@pytest.mark.parametrize("name", CS_CASES)
def test_cs_complete(app: Any, name: str) -> None:
    order, asked, status = CS_CASES[name]
    replies = _both(app, OLD_CS, NEW_CS, order=order, **asked)
    if status is not None:
        assert replies[0][0] == status, replies


def test_cs_complete_unexpected_error(app: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(*args: Any, **kwargs: Any) -> None:
        raise RuntimeError("고장")

    monkeypatch.setattr(old_cs, "complete_order_as_cs", broken)
    monkeypatch.setattr(new_routes, "complete_order_as_cs", broken)
    assert _both(app, OLD_CS, NEW_CS, order=lambda: _order("CS"), json={})[0][0] == 500


def _made(stage: str = "CONSTRUCTION", marks: bool = True) -> Callable[[], int]:
    return lambda: _order(stage, sd=_done() if marks else None)


WHY = {"reason": "  잘못 눌렀어요  "}
UNDO_CASES = {
    "권한 없음": (_made(), {"json": WHY, "who": ("STAFF", "SALES")}, 403),
    "본문이 글자": (_made(), {"json": "x"}, 400),
    "이유 없음": (_made(), {"json": {"reason": "  "}}, 400),
    "긴 이유": (_made(), {"json": {"reason": "가" * 300}}, 200),
    "판 번호 모양": (_made(), {"json": WHY, "headers": {"If-Match": "abc"}}, 400),
    "판 번호 어긋남": (_made(), {"json": WHY, "headers": {"If-Match": '"99"'}}, None),
    "판 번호 맞음": (_made(), {"json": WHY, "headers": {"If-Match": '"1"'}}, None),
    "주문 없음": (None, {"json": WHY}, 404),
    "단계 아님": (_made("CS"), {"json": WHY}, 409),
    "표시 없음": (_made(marks=False), {"json": WHY}, 404),
    "되돌림": (_made(), {"json": WHY, "who": ("STAFF", "CS")}, 200),
    "같은 열쇠 두 번": (_made(), {"json": WHY, "headers": {"Idempotency-Key": " u-1 "}, "times": 2}, 200),
}


@pytest.mark.parametrize("name", UNDO_CASES)
def test_undo(app: Any, name: str) -> None:
    order, asked, status = UNDO_CASES[name]
    replies = _both(app, old_undo.item_construction_done_undo_response, NEW_UNDO, order=order, uid=f" {UID_A} ", **asked)
    if status is not None:
        assert replies[0][0] == status, replies


def test_undo_switched_off(app: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FOMS_ITEM_CONSTRUCTION_DONE_ENABLED", "0")
    replies = _both(app, old_undo.item_construction_done_undo_response, NEW_UNDO, order=_made(), uid=UID_A, json=WHY)
    assert replies[0][0] == 404


def test_undo_unexpected_error(app: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(*args: Any) -> None:
        raise RuntimeError("고장")

    monkeypatch.setattr(old_undo, "remove_done_mark", broken)
    monkeypatch.setattr(new_undo, "remove_done_mark", broken)
    replies = _both(app, old_undo.item_construction_done_undo_response, NEW_UNDO, order=_made(), uid=UID_A, json=WHY)
    assert replies[0][0] == 500


def test_cs_complete_refusal_status(app: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """규칙이 정한 상태 번호(409 말고도)를 그대로 답한다."""
    payload = {"success": False, "message": "주문을 찾을 수 없습니다."}
    monkeypatch.setattr(old_cs, "complete_order_as_cs", lambda *a, **k: (jsonify(payload), 404))
    monkeypatch.setattr(new_routes, "complete_order_as_cs", lambda *a, **k: (payload, 404))
    assert _both(app, OLD_CS, NEW_CS, order=lambda: _order("CS"), json={})[0][0] == 404
