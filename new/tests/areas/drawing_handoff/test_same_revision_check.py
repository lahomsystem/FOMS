"""수정 반영 확인과 주문 바뀜 확인을 옛 주소와 새 주소에 똑같이 시켜 견준다."""

from __future__ import annotations

from typing import Any

import pytest
from sqlalchemy.exc import SQLAlchemyError

from db import db_session
from foms.services.orders.revision import RevisionError
from foms.services.sales_commission.links import REL_CREATOR
from models import OrderFreelancerLink, User
from tests.areas.drawing_confirm.revision_sides import asked
from tests.areas.drawing_handoff.handoff_sides import (
    NOW,
    SENDS,
    HandoffSides,
    change_order,
    document_of,
    order_row,
    order_with,
    rewrite,
    row,
    status,
    steps,
    untouched,
)
from tests.support.freelancer_designate import designate

ACTIONS = ["check", "ack"]
AT = "2026-11-21 00:00:00"
CHECK = {"request_at": AT, "checked": True}
SIZE = [{"path": "items.0.width", "label": "가로", "from": "1200", "to": "1500"}]
PAID = [{"path": "payments.deposit", "label": "계약금", "from": "0", "to": "1"}]


#: 저장한 뒤 도면 목록을 새로 읽게 한 자취. 주문을 쓰는 엔진이 저장하기 전에 비우는 것과는 다른 묶음이다.
LIST_AGAIN = ["invalidate_dashboard_families", ["drawing"], {}]


def _changed(**more: Any) -> dict[str, Any]:
    """주문이 바뀌었다는 이력."""
    return {"action": "ERP_ORDER_CHANGED", "by_user_id": 1, "at": "2026-11-22 00:00:00", "changes": SIZE, "acked": False, **more}


def _ready(**more: Any) -> int:
    """두 단추를 모두 누를 수 있는 주문."""
    return order_with("RETURNED", requests=[asked(), _changed()], **more)


@pytest.mark.parametrize("action", ACTIONS)
@pytest.mark.parametrize("person", ["nobody", "sales", "other", "chief", "drawer", "admin", "viewer"])
def test_who_may_press(both: HandoffSides, staff: Any, person: str, action: str) -> None:
    """도면팀과 관리자만 되고, 안 되는 사람은 아무것도 남기지 못한다."""
    oid = _ready()
    before, who = document_of(oid), None if person == "nobody" else getattr(staff, person).id
    seen = both.press(action, who, oid, CHECK)
    assert status(seen) == {"nobody": 302, "drawer": 200, "admin": 200}.get(person, 403)
    assert untouched(seen, oid, before) is (status(seen) != 200)


@pytest.mark.parametrize("action", ACTIONS)
def test_assignee_and_freelancer(both: HandoffSides, staff: Any, action: str) -> None:
    """도면팀이 아니어도 도면 담당이면 되고, 주문을 등록한 프리랜서는 안 된다."""
    designate(staff.other.id, "CLAUDE-TEST-프리랜서")
    oid = _ready(extra={"assignments": {"drawing_assignee_user_ids": [staff.sales.id]}})
    db_session.add(OrderFreelancerLink(order_id=oid, user_id=staff.other.id, relation=REL_CREATOR))
    db_session.commit()
    assert status(both.press(action, staff.other.id, oid, CHECK)) == 403
    assert status(both.press(action, staff.sales.id, oid, CHECK)) == 200


@pytest.mark.parametrize("action", ACTIONS)
@pytest.mark.parametrize("change", [{"status": "DELETED"}, {"deleted_at": NOW}, {"missing": True}])
def test_order_that_is_not_there(both: HandoffSides, staff: Any, action: str, change: dict[str, Any]) -> None:
    """없거나 지운 주문이면 404 다."""
    oid = _ready(**{name: value for name, value in change.items() if name != "missing"})
    before = document_of(oid)
    seen = both.press(action, staff.admin.id, oid + 50 if "missing" in change else oid, CHECK)
    assert status(seen) == 404 and untouched(seen, oid, before)


@pytest.mark.parametrize("action", ACTIONS)
def test_user_gone_after_login_check(both: HandoffSides, staff: Any, action: str) -> None:
    """주문을 잠근 뒤 사람을 찾지 못하면 401 이다."""
    both.everywhere("get_user_by_id", lambda _uid: None)
    seen = both.press(action, staff.admin.id, _ready(), CHECK)
    assert status(seen) == 401 and steps(seen, "lock_order_row")


@pytest.mark.parametrize("action", ACTIONS)
@pytest.mark.parametrize("stage", ["RECEIVED", "DRAWING", "CONFIRM", "PRODUCTION", "COMPLETED"])
@pytest.mark.parametrize("drawing", ["PENDING", "TRANSFERRED", "CONFIRMED", "RETURNED", None])
def test_stage_and_status(both: HandoffSides, staff: Any, action: str, stage: str, drawing: str | None) -> None:
    """단계와 도면 상태는 가리지 않는다."""
    oid = order_with(drawing, stage=stage, requests=[asked(), _changed()])
    assert status(both.press(action, staff.drawer.id, oid, CHECK)) == 200


@pytest.mark.parametrize("history", ["없음", None, [], [None, "글자", {}], [{"action": "TRANSFER", "at": AT}]])
def test_no_request(both: HandoffSides, staff: Any, history: Any) -> None:
    """이력이 없거나 수정 요청이 없으면 404 다. 주문 바뀜 확인은 바뀐 것이 없다고 답한다."""
    oid = _ready()

    def change(sd: dict[str, Any]) -> None:
        """이력을 바꿔 넣는다."""
        sd["drawing_transfer_history"] = history
        if history == "없음":
            del sd["drawing_transfer_history"]

    rewrite(oid, change)
    before = document_of(oid)
    seen = both.press("check", staff.drawer.id, oid, CHECK)
    assert status(seen) == 404 and untouched(seen, oid, before)
    seen = both.press("ack", staff.drawer.id, oid)
    assert seen["answer"][0][1] == {"success": True, "acked": False, "acked_by_name": "이영희", "acked_at": ""}
    assert untouched(seen, oid, before)


@pytest.mark.parametrize("action", ACTIONS)
@pytest.mark.parametrize("document", [None, {}, "글자", '{"drawing_transfer_history": [{"action": "REQUEST_REVISION"}]}'])
def test_bare_document(both: HandoffSides, staff: Any, action: str, document: Any) -> None:
    """문서가 비었거나 글자로 들어 있어도 같다."""
    oid = _ready()
    change_order(oid, structured_data=document)
    both.press(action, staff.drawer.id, oid, CHECK)


@pytest.mark.parametrize(("body", "expected"), [
    ({}, 400), ({"request_at": None}, 400), ({"request_at": " "}, 400), ({"by_user_id": float("inf")}, 400),
    ({"request_at": AT}, 200), ({"request_at": f" {AT} "}, 200),
    ({"request_at": "2026-11-21"}, 404), ({**CHECK, "by_user_id": None}, 200), ({**CHECK, "by_user_id": ""}, 200),
    ({**CHECK, "by_user_id": "글자"}, 200), ({**CHECK, "by_user_id": [1]}, 200), ({**CHECK, "by_user_id": 1}, 200),
    ({**CHECK, "by_user_id": "1"}, 200), ({**CHECK, "by_user_id": 2}, 404), ({**CHECK, "by_user_id": 0}, 404),
    ({**CHECK, "checked": 0}, 200), ({**CHECK, "checked": "false"}, 200), ({**CHECK, "checked": None}, 200)])
def test_body(both: HandoffSides, staff: Any, body: dict[str, Any], expected: int) -> None:
    """요청한 때와 요청한 사람으로 수정 요청을 찾는다. 사람 번호를 못 읽으면 때로만 찾는다."""
    oid = order_with("RETURNED", requests=[asked(1)])
    seen = both.press("check", staff.drawer.id, oid, body)
    assert status(seen) == expected
    if expected == 200:
        assert row(seen, oid)["drawing_transfer_history"][-1]["review_check"]["checked"] is bool(body.get("checked"))


@pytest.mark.parametrize("asked_at", [3, "3", "None", "X"])
@pytest.mark.parametrize("at", [3, None, "X"])
def test_odd_request_time(both: HandoffSides, staff: Any, at: Any, asked_at: Any) -> None:
    """요청한 때가 숫자여도 글자로 맞춰 찾고, 때가 빈 요청은 찾지 못한다."""
    seen = both.press("check", staff.drawer.id, order_with("RETURNED", requests=[asked(1, at=at)]), {**CHECK, "request_at": asked_at})
    assert status(seen) == (200 if at is not None and str(at) == str(asked_at) else 404)


@pytest.mark.parametrize("send", [
    {}, {"data": "글자", "content_type": "application/json"}, {"data": "글자"}, {"json": []}, {"json": ["a"]}, {"json": "글자"}])
@pytest.mark.parametrize("action", ACTIONS)
def test_odd_body(both: HandoffSides, staff: Any, action: str, send: dict[str, Any]) -> None:
    """비었거나 이상한 본문이 와도 답과 남는 것이 같다."""
    both.press(action, staff.drawer.id, _ready(), **send)


@pytest.mark.parametrize("requests", [
    [asked(1), asked(1, note="다시")], [asked(1), asked(2)], [asked(2), asked("1")], [asked("글자"), asked(None)],
    [asked(1), None, "글자", {"action": "TRANSFER", "at": AT, "by_user_id": 1}, {"action": None, "at": AT}],
    [asked(1, at=None, transferred_at=AT)], [asked(1, at="", transferred_at=f" {AT}")], [asked(1, at="2026-11-01", transferred_at=AT)],
    [asked(1, review_check={"checked": True, "checked_by_name": "홍길동"})], [asked(1), asked(1, at="2026-11-22 00:00:00")]])
@pytest.mark.parametrize("by", [None, 1])
def test_which_request(both: HandoffSides, staff: Any, requests: list[Any], by: int | None) -> None:
    """요청이 여럿이면 가장 나중 것에 적고, 나머지 이력은 그대로 둔다."""
    oid = order_with("RETURNED", requests=requests)
    both.press("check", staff.drawer.id, oid, {**CHECK, "by_user_id": by}, {**CHECK, "by_user_id": by, "checked": False})


def test_what_check_leaves(both: HandoffSides, staff: Any) -> None:
    """누가 언제 반영했는지와 기록 한 줄이 남고 판 번호가 오른다. 풀면 사람과 때를 비운다."""
    oid = _ready(mutation_version=4)
    seen = both.press("check", staff.drawer.id, oid, CHECK)
    assert row(seen, oid)["drawing_transfer_history"][-2]["review_check"] == {
        "checked": True, "checked_at": "2026-11-28 03:00:00", "checked_by_user_id": staff.drawer.id, "checked_by_name": "이영희"}
    assert order_row(seen, oid)["mutation_version"] == 5 and not steps(seen, *SENDS)
    assert seen["tables"]["security_logs"][0]["message"].endswith("반영 체크 완료")
    seen = both.press("check", staff.drawer.id, oid, {**CHECK, "checked": False})
    assert set(row(seen, oid)["drawing_transfer_history"][-2]["review_check"].values()) == {False, None}
    assert "해제되었습니다" in seen["answer"][0][1]["message"]


def test_what_ack_leaves(both: HandoffSides, staff: Any) -> None:
    """확인한 사람과 때가 이력과 답에 남고, 저장한 뒤 도면 목록을 새로 읽게 한다."""
    oid = _ready(mutation_version=4, extra={"drawing": {"order_change_pending": True}})
    seen = both.press("ack", staff.drawer.id, oid)
    document = row(seen, oid)
    assert document["drawing"]["order_change_pending"] is False
    assert document["drawing_transfer_history"][-1]["acked_by_name"] == "이영희"
    assert seen["answer"][0][1] == {"success": True, "acked": True, "acked_by_name": "이영희", "acked_at": "11-28 12:00"}
    assert order_row(seen, oid)["mutation_version"] == 5
    assert seen["tables"]["security_logs"][0]["action"] == "DRAWING_CHANGE_ACKNOWLEDGED"
    assert seen["trace"].index("commit") < seen["trace"].index(LIST_AGAIN)


@pytest.mark.parametrize("requests", [
    [_changed(acked=True)], [_changed(acked=True, acked_at="2026-11-23 01:00:00")], [_changed(changes=PAID)], [_changed(changes=None)],
    [_changed(acked=True, acked_at="2026-11-23 01:00:00"), _changed(acked=True, acked_at="2026-11-24 01:00:00")],
    [_changed(acked=True, acked_at="2026-11-23 01:00:00"), _changed()], [_changed(), _changed()],
    [_changed(acked=True, acked_at="글자")], [_changed(acked=True, acked_at="2026-11-23 01:00:00"), _changed(acked=True), None, "글자"],
    [{"action": "TRANSFER", "acked_at": "2026-11-23 01:00:00"}]])
@pytest.mark.parametrize("flag", [None, False, True])
def test_ack_history(both: HandoffSides, staff: Any, requests: list[Any], flag: bool | None) -> None:
    """이미 확인했거나 바뀐 것이 여럿이거나 표시만 남아 있어도 같다."""
    extra = {} if flag is None else {"drawing": {"order_change_pending": flag}}
    both.press("ack", staff.drawer.id, order_with("RETURNED", requests=requests, extra=extra))


@pytest.mark.parametrize("action", ACTIONS)
def test_send_the_same_thing_twice(both: HandoffSides, staff: Any, action: str) -> None:
    """같은 열쇠와 어긋난 판 번호를 달아도 보지 않는다. 주문 바뀜은 두 번째에 확인할 것이 없다."""
    oid = _ready(mutation_version=4)
    seen = both.press(action, staff.drawer.id, oid, CHECK, CHECK, headers={"Idempotency-Key": "same", "If-Match": '"999"'})
    assert [answer[0] for answer in seen["answer"]] == [200, 200]
    assert order_row(seen, oid)["mutation_version"] == (6 if action == "check" else 5)


@pytest.mark.parametrize("name", [None, ""])
@pytest.mark.parametrize("action", ACTIONS)
def test_person_without_name(both: HandoffSides, staff: Any, action: str, name: str | None) -> None:
    """이름이 빈 사람이 눌러도 같다."""
    both.everywhere("get_user_by_id", lambda uid: _nameless(uid, name))
    both.press(action, staff.drawer.id, _ready(), CHECK)


def _nameless(user_id: int, name: str | None) -> User:
    """이름만 바꿔 읽은 사람. 저장되지 않게 세션에서 떼어 둔다."""
    user = db_session.get(User, user_id)
    db_session.expunge(user)
    user.name = name
    return user


@pytest.mark.parametrize("action", ACTIONS)
@pytest.mark.parametrize("error", [RevisionError("판이 다르다"), SQLAlchemyError("저장하다 넘어짐"), ValueError("그 밖의 오류")])
def test_write_fails(both: HandoffSides, staff: Any, action: str, error: Exception) -> None:
    """판 번호가 어긋나거나 저장하다 넘어지면 되감고 500 이다."""
    for module in ("foms.areas.drawing_confirm.service.revision", "foms.areas.drawing_handoff.service.revision_check",
                   "foms.api.drawing.erp_orders_revision"):
        both.patch.setattr(f"{module}.execute_single_order_write", _crash(error))
    oid = _ready()
    before = document_of(oid)
    seen = both.press(action, staff.drawer.id, oid, CHECK)
    assert status(seen) == 500 and "rollback" in seen["trace"] and untouched(seen, oid, before)


def _crash(error: Exception) -> Any:
    """부르면 정한 예외를 내는 함수."""
    def crash(*args: Any, **kwargs: Any) -> Any:
        """정한 예외를 낸다."""
        raise error

    return crash


@pytest.mark.parametrize("action", ACTIONS)
def test_commit_fails(both: HandoffSides, staff: Any, action: str) -> None:
    """커밋하다 넘어지면 되감고 500 이다."""
    both.fail_commit = True
    oid = _ready()
    before = document_of(oid)
    seen = both.press(action, staff.drawer.id, oid, CHECK)
    assert status(seen) == 500 and "rollback" in seen["trace"] and row(seen, oid) == before
    assert LIST_AGAIN not in seen["trace"]


@pytest.mark.parametrize("action", ACTIONS)
@pytest.mark.parametrize("name", [
    "get_db", "lock_order_row", "get_user_by_id", "is_drawing_workbench_participant", "log_access", "format_datetime_kst",
    "ack_drawing_order_change", "order_change_ack_needed", "invalidate_dashboard_families"])
@pytest.mark.parametrize("error", [SQLAlchemyError("DB 오류"), ValueError("그 밖의 오류")])
def test_something_breaks(both: HandoffSides, staff: Any, action: str, name: str, error: Exception) -> None:
    """잠그다가 · 적다가 · 비우다가 넘어질 때 남는 것과 답이 같다."""
    both.broken(name, error)
    both.press(action, staff.drawer.id, _ready(), CHECK)
