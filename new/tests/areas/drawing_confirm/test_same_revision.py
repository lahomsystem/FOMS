"""도면 수정 요청 · 고치기 · 취소를 옛 주소와 새 주소에 똑같이 시켜 견준다."""

from __future__ import annotations

import inspect
from typing import Any

import pytest
from sqlalchemy.exc import SQLAlchemyError

import foms.api.drawing.erp_orders_revision as old_routes
import foms.areas.drawing_confirm.routes.revision as new_routes
from db import db_session
from foms.services.orders.revision import RevisionError
from models import Order
from tests.areas.drawing_confirm.revision_sides import CUSTOMER, VIEWS, RevisionSides, asked, order_with, row, steps
from tests.areas.drawing_fix.both_sides import NOW
from tests.support.drawing_fix_transfer_seed import key, make_user

ACTIONS = ["request", "edit", "cancel"]
EDITED = {"note": "서랍을 넓혀 주세요"}
PUSHES = ("enqueue_push_for_notification", "emit_erp_notification_to_users", "invalidate_badge_cache_for_user_ids")


def _ready(action: str, **more: Any) -> int:
    """그 단추를 누를 수 있는 주문."""
    if action == "request":
        return order_with(**more)
    return order_with("RETURNED", requests=[asked()], **more)


def _body(action: str, order_id: int) -> dict[str, Any]:
    """그 단추가 보내는 본문."""
    return {"request": {"note": "상판을 줄여 주세요", "target_drawing_keys": [key(order_id, "s1")]},
            "edit": EDITED, "cancel": {"reason": "고객이 그대로 하기로 함"}}[action]


def _file(order_id: int, name: str = "a.png") -> dict[str, Any]:
    """이 주문에 올린 참고 파일."""
    return {"key": f"orders/{order_id}/drawing_gateway/{name}", "filename": name}


def _status(seen: dict[str, Any]) -> int:
    return seen["answer"][-1][0]


@pytest.mark.parametrize("action", ACTIONS)
@pytest.mark.parametrize("person", ["nobody", "sales", "other", "chief", "drawer", "admin", "viewer"])
def test_who_may_press(both: RevisionSides, staff: Any, person: str, action: str) -> None:
    """되고 안 되는 사람이 같고, 안 되는 사람은 아무것도 남기지 못한다."""
    oid = _ready(action)
    who = None if person == "nobody" else getattr(staff, person).id
    seen = both.press(action, who, oid, _body(action, oid))
    expected = {"nobody": 302, "sales": 200, "admin": 200}.get(person, 403)
    assert _status(seen) == expected
    done = expected == 200
    assert ("commit" in seen["trace"]) is done
    assert bool(seen["tables"]["notifications"]) is bool(seen["tables"]["security_logs"]) is done
    assert bool(steps(seen, *PUSHES)) is done


@pytest.mark.parametrize(("person", "expected"), [("other", 200), ("drawer", 403)])
def test_requester_may_edit(both: RevisionSides, staff: Any, person: str, expected: int) -> None:
    """담당이 아니어도 요청한 사람은 고칠 수 있다. 취소는 못 하고, 도면팀은 고치기도 못 한다."""
    who = getattr(staff, person).id
    oid = order_with("RETURNED", requests=[asked(who)])
    assert _status(both.press("cancel", who, oid, {})) == 403
    assert _status(both.press("edit", who, oid, EDITED)) == expected


@pytest.mark.parametrize("action", ["edit", "cancel"])
def test_drawing_team_named_as_manager(both: RevisionSides, action: str) -> None:
    """주문 담당자로 적혀 있어도 도면팀이면 남이 낸 요청을 고치거나 취소하지 못한다.

    고치기는 문 앞의 권한 검사가 먼저 막으므로, 그 검사를 벗긴 view 로 안쪽 규칙까지 본다.
    """
    who = make_user("홍길동", team="DRAWING").id
    oid = _ready(action)
    old, new = (inspect.unwrap(getattr(routes, VIEWS[action])) for routes in (old_routes, new_routes))
    seen = both.views(old, new, who, [{"json": _body(action, oid)}], oid)
    assert _status(seen) == 403
    assert "commit" not in seen["trace"]


@pytest.mark.parametrize("action", ACTIONS)
@pytest.mark.parametrize("change", [{"status": "DELETED"}, {"deleted_at": NOW}, {"missing": True}])
def test_order_that_is_not_there(both: RevisionSides, staff: Any, action: str, change: dict[str, Any]) -> None:
    """없거나 지운 주문이면 404 다."""
    oid = _ready(action, **{name: value for name, value in change.items() if name != "missing"})
    seen = both.press(action, staff.admin.id, oid + 50 if "missing" in change else oid, _body(action, oid))
    assert _status(seen) == 404
    assert "commit" not in seen["trace"]


@pytest.mark.parametrize("action", ACTIONS)
def test_user_gone_after_login_check(both: RevisionSides, staff: Any, action: str) -> None:
    """주문을 잠근 뒤 사람을 찾지 못하면 401 이다."""
    both.everywhere("get_user_by_id", lambda _uid: None)
    seen = both.press(action, staff.admin.id, _ready(action), _body(action, 1))
    assert _status(seen) == 401
    assert steps(seen, "lock_order_row")


@pytest.mark.parametrize("action", ACTIONS)
@pytest.mark.parametrize("status", ["WAITING", "TRANSFERRED", "CONFIRMED", "RETURNED", None])
def test_drawing_status(both: RevisionSides, staff: Any, action: str, status: str | None) -> None:
    """도면 상태마다 되고 안 되는 것이 같다."""
    oid = order_with(status, requests=[] if action == "request" else [asked()])
    seen = both.press(action, staff.sales.id, oid, _body(action, oid))
    may = {"request": ("TRANSFERRED", "CONFIRMED")}.get(action, ("RETURNED",))
    assert (_status(seen) == 200) is (status in may)


@pytest.mark.parametrize("action", ACTIONS)
@pytest.mark.parametrize("stage", ["DRAWING", "CONFIRM", "PRODUCTION", "CONSTRUCTION", "COMPLETED"])
def test_stage(both: RevisionSides, staff: Any, action: str, stage: str) -> None:
    """생산에 넘어간 주문의 수정 요청만 생산 쪽에도 알린다."""
    oid = _ready(action, stage=stage)
    seen = both.press(action, staff.sales.id, oid, _body(action, oid))
    kinds = [line["notification_type"] for line in seen["tables"]["notifications"]]
    assert _status(seen) == 200
    assert (len(kinds) > 1) is (action == "request" and stage not in ("DRAWING", "COMPLETED"))


@pytest.mark.parametrize("action", ACTIONS)
def test_what_is_left(both: RevisionSides, staff: Any, action: str) -> None:
    """저장한 문서 · 알림 줄 · 기록 줄 · 판 번호가 남고, 폰 알림은 저장한 뒤에만 나간다."""
    oid = _ready(action, extra={"blueprint": {"customer_confirmed": True, "by": "홍길동"}})
    version = db_session.get(Order, oid).mutation_version
    seen = both.press(action, staff.sales.id, oid, _body(action, oid))
    document, last = row(seen, oid), row(seen, oid)["drawing_transfer_history"][-1]
    assert document["drawing_status"] == {"cancel": "CONFIRMED"}.get(action, "RETURNED")
    assert last["action"] == {"cancel": "REVISION_CANCELLED"}.get(action, "REQUEST_REVISION")
    assert document["blueprint"]["customer_confirmed"] is (action != "request")
    notice = seen["tables"]["notifications"][0]
    assert notice["target_team"] == "DRAWING" and CUSTOMER in notice["message"]
    assert len(seen["tables"]["security_logs"]) == 1
    assert next(line for line in seen["tables"]["orders"] if line["id"] == oid)["mutation_version"] == version + 1
    names = [step if isinstance(step, str) else step[0] for step in seen["trace"]]
    assert names.count("commit") == 1
    assert names.index("commit") < min(names.index(name) for name in PUSHES)


def test_request_then_edit_then_cancel(both: RevisionSides, staff: Any) -> None:
    """요청하고 고치고 취소하면 고객 확인까지 처음으로 돌아온다. 두 번째 취소는 거절된다."""
    oid = order_with("TRANSFERRED", extra={"blueprint": {"customer_confirmed": True}})
    both.press("request", staff.sales.id, oid, _body("request", oid))
    both.press("edit", staff.sales.id, oid, EDITED, EDITED, {"note": "다시 고침"})
    seen = both.press("cancel", staff.sales.id, oid, {"reason": " 취소 "}, {})
    assert [answer[0] for answer in seen["answer"]] == [200, 400]
    assert row(seen, oid)["blueprint"]["customer_confirmed"] is True


@pytest.mark.parametrize("sheets", [0, 1, 2])
@pytest.mark.parametrize("target", [
    {}, {"target_drawing_keys": []}, {"target_drawing_keys": ["s0"]}, {"target_drawing_keys": ["s1", "s0"]},
    {"target_drawing_key": "s0"}, {"target_drawing_key": "s0", "target_drawing_keys": ["s1", "s0"]},
    {"target_drawing_key": "s1", "target_drawing_keys": ["s0"]}, {"target_drawing_keys": ["s0", "s0"]},
    {"target_drawing_keys": ["없는 도면"]}])
def test_chosen_drawings(both: RevisionSides, staff: Any, sheets: int, target: dict[str, Any]) -> None:
    """도면을 고르는 법마다 같다."""
    oid = order_with(sheets=sheets)

    def full(name: str) -> str:
        return key(oid, name)

    body = {name: full(value) if isinstance(value, str) else [full(one) for one in value] for name, value in target.items()}
    both.press("request", staff.sales.id, oid, {"note": "메모", **body})
    returned = order_with("RETURNED", sheets=sheets, requests=[asked()])
    keys = [key(returned, one) for one in target.get("target_drawing_keys", [])]
    both.press("edit", staff.sales.id, returned, {"target_file_keys": keys}, {"note": "새 메모", "target_drawing_keys": keys})


@pytest.mark.parametrize("drawing", [None, {}, {"key": ""}, {"key": " a "}])
def test_drawing_without_key(both: RevisionSides, staff: Any, drawing: Any) -> None:
    """key 가 비었거나 이상한 도면이 섞여 있어도 같다."""
    for files in ([drawing], [drawing, {"key": "b"}]):
        oid = order_with(extra={"drawing_current_files": files})
        both.press("request", staff.sales.id, oid, {})
        both.press("request", staff.sales.id, oid, {"target_drawing_keys": ["a"]})
        returned = order_with("RETURNED", requests=[asked()], extra={"drawing_current_files": files})
        both.press("edit", staff.sales.id, returned, {"note": "새 메모", "target_file_keys": []}, {"target_file_keys": ["a"]})


@pytest.mark.parametrize("source", [
    {}, {"source": "customer"}, {"source": "customer", "received_via": "kakao"}, {"source": "sales", "received_via": "phone"},
    {"source": " customer ", "received_via": " "}, {"source": ""}, {"source": "모름"}, {"source": 3},
    {"source": "customer", "received_via": "모름"}, {"received_via": "kakao"}])
def test_source(both: RevisionSides, staff: Any, source: dict[str, Any]) -> None:
    """요청 출처와 받은 경로마다 남는 칸과 알림 글이 같다."""
    oid = order_with(sheets=1)
    both.press("request", staff.sales.id, oid, {"note": "메모", **source})
    for before in ({}, {"source": "customer", "received_via": "phone"}, {"source": "sales"}):
        returned = order_with("RETURNED", requests=[asked(**before)])
        both.press("edit", staff.sales.id, returned, {"note": "새 메모", **source}, source)


def test_files(both: RevisionSides, staff: Any) -> None:
    """참고 파일은 이 주문의 것만 받고, 하나라도 이상하면 통째로 거절한다."""
    for action in ("request", "edit"):
        for make in (lambda oid: [_file(oid)], lambda oid: [_file(oid), _file(oid, "b.pdf")], lambda oid: [],
                     lambda oid: [_file(oid + 1)], lambda oid: [_file(oid), {"key": "a"}], lambda oid: "글자",
                     lambda oid: [None], lambda oid: [_file(oid, f"{n}.png") for n in range(40)]):
            oid = _ready(action, sheets=1)
            both.press(action, staff.sales.id, oid, {"note": "메모", "files": make(oid)})


@pytest.mark.parametrize("action", ACTIONS)
@pytest.mark.parametrize("send", [
    {}, {"data": "글자", "content_type": "application/json"}, {"json": []}, {"json": ["a"]}, {"json": "글자"}, {"json": {}},
    {"json": {"note": None, "reason": None}}, {"json": {"note": " ", "reason": " "}}, {"json": {"note": 3, "reason": 3}},
    {"json": {"reason": "가" * 250, "note": "가" * 250}}, {"json": {"target_file_keys": "a", "target_drawing_keys": "a"}},
    {"json": {"target_file_keys": [1], "target_drawing_keys": [1]}}])
def test_odd_body(both: RevisionSides, staff: Any, action: str, send: dict[str, Any]) -> None:
    """비었거나 이상한 본문이 와도 답과 남는 것이 같다."""
    both.press(action, staff.sales.id, _ready(action, sheets=1), **send)


@pytest.mark.parametrize("body", [{"target_drawing_key": 3}, {"target_drawing_key": "a", "target_drawing_keys": 3}])
def test_request_that_breaks_before_the_order(both: RevisionSides, staff: Any, body: dict[str, Any]) -> None:
    """주문을 읽기 전에 넘어지면 되감을 DB 가 없어 view 밖으로 오류가 나간다. 새 주소도 그대로다."""
    seen = both.press("request", staff.sales.id, order_with(), body)
    assert seen["answer"][:2] == ["멈춤", "UnboundLocalError"]


@pytest.mark.parametrize("history", [
    None, [], [None, "글자"], [asked(review_check={"checked": True})], [asked(), asked(note="두 번째")],
    [asked(), {"action": "TRANSFER"}], [{"action": "TRANSFER"}, asked()], [asked(edits=[{"note": "처음"}])],
    [asked(files=[{"key": "a"}], target_drawing_keys=["b"], source="customer")]])
def test_history(both: RevisionSides, staff: Any, history: Any) -> None:
    """이력이 비었거나 이미 확인한 요청이거나 요청이 여럿이어도 같다."""
    for action in ("edit", "cancel"):
        oid = order_with("RETURNED", extra={"drawing_transfer_history": []}, requests=history or [])
        both.press(action, staff.sales.id, oid, _body(action, oid))
        both.press(action, staff.drawer.id, oid, _body(action, oid))


def test_checked_request_cannot_be_edited(both: RevisionSides, staff: Any) -> None:
    """도면팀이 확인한 요청은 고칠 수 없다."""
    oid = order_with("RETURNED", requests=[asked(review_check={"checked": True})])
    seen = both.press("edit", staff.sales.id, oid, EDITED)
    assert (_status(seen), seen["answer"][0][1]["error"]) == (409, "REVISION_ALREADY_CHECKED")


@pytest.mark.parametrize("action", ACTIONS)
@pytest.mark.parametrize("error", [RevisionError("판이 다르다"), SQLAlchemyError("저장하다 넘어짐"), ValueError("그 밖의 오류")])
def test_write_fails(both: RevisionSides, staff: Any, action: str, error: Exception) -> None:
    """판 번호가 어긋나거나 저장하다 넘어지면 되감고 아무 데도 알리지 않는다."""
    both.broken("execute_single_order_write", error)
    oid = _ready(action)
    seen = both.press(action, staff.sales.id, oid, _body(action, oid))
    assert not steps(seen, *PUSHES) and not seen["tables"]["notifications"]
    assert row(seen, oid)["drawing_status"] == ("CONFIRMED" if action == "request" else "RETURNED")


@pytest.mark.parametrize("action", ACTIONS)
def test_commit_fails(both: RevisionSides, staff: Any, action: str) -> None:
    """커밋하다 넘어지면 되감고 500 이다."""
    both.fail_commit = True
    oid = _ready(action)
    seen = both.press(action, staff.sales.id, oid, _body(action, oid))
    assert _status(seen) == 500
    assert "rollback" in seen["trace"] and not steps(seen, *PUSHES)


@pytest.mark.parametrize("action", ACTIONS)
@pytest.mark.parametrize("name", [
    "fan_out_new_notification", "enqueue_push_for_notification", "resolve_notification_recipient_user_ids",
    "invalidate_badge_cache_for_user_ids", "emit_erp_notification_to_users", "invalidate_dashboard_families",
    "invalidate_after_drawing_revision", "apply_production_change_alert", "finalize_production_change_alert", "lock_order_row"])
@pytest.mark.parametrize("error", [SQLAlchemyError("DB 오류"), ValueError("그 밖의 오류")])
def test_something_breaks(both: RevisionSides, staff: Any, action: str, name: str, error: Exception) -> None:
    """알리다가 · 비우다가 · 잠그다가 넘어질 때 저장된 것과 답이 같다."""
    both.broken(name, error)
    oid = _ready(action)
    both.press(action, staff.sales.id, oid, _body(action, oid))


def test_cancel_survives_broken_notice(both: RevisionSides, staff: Any) -> None:
    """알림 줄을 못 만들어도 취소는 저장하고, 폰 알림은 보내지 않는다."""
    both.broken("fan_out_new_notification", ValueError("받을 사람을 못 찾음"))
    oid = _ready("cancel")
    seen = both.press("cancel", staff.sales.id, oid, {})
    assert _status(seen) == 200 and "commit" in seen["trace"]
    assert not steps(seen, *PUSHES)
