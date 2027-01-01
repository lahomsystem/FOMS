"""도면 담당 지정을 옛 주소와 새 주소에 똑같이 시켜 견준다. 하나씩 · 한꺼번에 · 마법사가 스스로 지정하는 세 길이다."""

from __future__ import annotations

import copy
from types import SimpleNamespace
from typing import Any

import pytest
from sqlalchemy.exc import SQLAlchemyError

from db import db_session
from foms.services.sales_commission.links import REL_CREATOR
from models import OrderFreelancerLink, User
from tests.areas.drawing_handoff.handoff_sides import (
    NOW,
    HandoffSides,
    change_order,
    document_of,
    new_assignee,
    new_draftsman,
    old_assignee,
    old_draftsman,
    order_row,
    order_with,
    row,
    status,
    steps,
    untouched,
)
from tests.support.drawing_fix_transfer_seed import make_user
from tests.support.freelancer_designate import designate

WAYS = ["assign", "batch"]
ODD_DOCUMENTS: list[Any] = [
    None, {}, {"workflow": None}, {"workflow": "글자", "assignments": "글자", "shipment": "글자"},
    {"workflow": {"history": "글자"}, "assignments": {}, "shipment": {}}, {"workflow": {"history": [{"stage": "RECEIVED"}]}},
    {"drawing_assignees": [None, "글자", {}, {"name": "홍길동"}, {"id": 1, "name": "김철수"}]},
    {"assignments": {"drawing_assignee_user_ids": [3, 4], "sales_assignee_user_ids": [1]},
     "shipment": {"drawing_managers": ["홍길동"], "driver": "김철수"}}]


def _body(order_id: int, *user_ids: Any, **more: Any) -> dict[str, Any]:
    """두 길이 함께 읽는 본문. 하나씩 지정하는 길은 주문 번호를 보지 않는다."""
    return {"order_ids": [order_id], "user_ids": list(user_ids), **more}


def _events(seen: dict[str, Any]) -> list[dict[str, Any]]:
    """담당이 바뀌었다는 이벤트의 내용."""
    return [line["payload"] for line in seen["tables"]["order_events"] if line["event_type"] == "DRAWING_ASSIGNEE_SET"]


@pytest.mark.parametrize("way", WAYS)
@pytest.mark.parametrize("person", ["nobody", "sales", "other", "chief", "drawer", "admin", "viewer"])
def test_who_may_assign(both: HandoffSides, staff: Any, person: str, way: str) -> None:
    """관리자와 도면팀만 되고, 안 되는 사람은 아무것도 남기지 못한다."""
    oid = order_with()
    before, who = document_of(oid), None if person == "nobody" else getattr(staff, person).id
    seen = both.press(way, who, oid, _body(oid, staff.drawer.id))
    assert status(seen) == {"nobody": 302, "drawer": 200, "admin": 200}.get(person, 403)
    if status(seen) == 200:
        return
    assert untouched(seen, oid, before)
    assert person != "chief" or way == "batch" or "긴급 오버라이드" in seen["answer"][0][1]["message"]


@pytest.mark.parametrize("way", WAYS)
def test_assignee_outside_the_team(both: HandoffSides, staff: Any, way: str) -> None:
    """이미 담당인 사람은 도면팀이 아니어도 하나씩은 바꿀 수 있고, 한꺼번에는 못 바꾼다."""
    oid = order_with(extra={"assignments": {"drawing_assignee_user_ids": [staff.sales.id]}})
    seen = both.press(way, staff.sales.id, oid, _body(oid, staff.drawer.id))
    assert status(seen) == (200 if way == "assign" else 403)


@pytest.mark.parametrize("way", WAYS)
def test_freelancer_may_not_assign(both: HandoffSides, staff: Any, way: str) -> None:
    """프리랜서는 제가 등록한 주문이어도 담당을 정하지 못한다."""
    designate(staff.other.id, "CLAUDE-TEST-프리랜서")
    oid = order_with()
    db_session.add(OrderFreelancerLink(order_id=oid, user_id=staff.other.id, relation=REL_CREATOR))
    db_session.commit()
    assert status(both.press(way, staff.other.id, oid, _body(oid, staff.drawer.id))) == 403


@pytest.mark.parametrize("person", ["chief", "sales"])
@pytest.mark.parametrize("override", [
    {}, {"emergency_override": True}, {"override_reason": "급함"}, {"emergency_override": True, "override_reason": " "},
    {"emergency_override": True, "override_reason": None}, {"emergency_override": True, "override_reason": 3},
    {"emergency_override": "true", "override_reason": " 담당이 쉬는 날 "}, {"emergency_override": False, "override_reason": "급함"}])
def test_override(both: HandoffSides, staff: Any, person: str, override: dict[str, Any]) -> None:
    """책임자는 급한 까닭을 적으면 지정할 수 있고, 까닭이 이벤트에 남는다."""
    oid = order_with()
    seen = both.press("assign", getattr(staff, person).id, oid, _body(oid, staff.drawer.id, **override))
    may = person == "chief" and bool(override.get("emergency_override")) and bool(str(override.get("override_reason") or "").strip())
    assert status(seen) == (200 if may else 403)
    assert not may or _events(seen)[0]["override_reason"] == str(override["override_reason"]).strip()


def test_reason_without_override(both: HandoffSides, staff: Any) -> None:
    """권한이 있는 사람이 까닭만 적으면 까닭은 남기지 않는다."""
    oid = order_with()
    seen = both.press("assign", staff.admin.id, oid, _body(oid, staff.drawer.id, override_reason="급함"))
    assert _events(seen)[0]["is_override"] is False and _events(seen)[0]["override_reason"] is None


@pytest.mark.parametrize("way", WAYS)
@pytest.mark.parametrize("change", [{"status": "DELETED"}, {"deleted_at": NOW}, {"missing": True}])
def test_order_that_is_not_there(both: HandoffSides, staff: Any, way: str, change: dict[str, Any]) -> None:
    """없는 주문은 거절한다. 지운 주문은 옛 코드도 가리지 않고 지정했다."""
    oid = order_with(**{name: value for name, value in change.items() if name != "missing"})
    asked_for = oid + 50 if "missing" in change else oid
    seen = both.press(way, staff.admin.id, asked_for, _body(asked_for, staff.drawer.id))
    assert status(seen) == (200 if "missing" not in change else 404 if way == "assign" else 400)


@pytest.mark.parametrize("way", WAYS)
def test_user_gone_after_login_check(both: HandoffSides, staff: Any, way: str) -> None:
    """누른 사람을 찾지 못하면 401 이다."""
    both.everywhere("get_user_by_id", lambda _uid: None)
    oid = order_with()
    before = document_of(oid)
    seen = both.press(way, staff.admin.id, oid, _body(oid, staff.drawer.id))
    assert status(seen) == 401 and untouched(seen, oid, before)


@pytest.mark.parametrize("way", WAYS)
@pytest.mark.parametrize("pick", ["none", "two", "twice", "outsider", "outsiders", "gone", "off", "text", "spaced"])
def test_who_may_be_picked(both: HandoffSides, staff: Any, way: str, pick: str) -> None:
    """도면팀에서 지금 쓰는 계정만 고를 수 있다."""
    drawer, second = staff.drawer.id, make_user("홍길동", team="DRAWING").id
    if pick == "off":
        db_session.get(User, second).is_active = False
    if pick == "spaced":
        db_session.get(User, second).team = " DRAWING "
    db_session.commit()
    picked = {"none": [], "two": [second, drawer], "twice": [drawer, drawer], "outsider": [drawer, staff.sales.id],
              "outsiders": [staff.sales.id, staff.admin.id], "gone": [drawer, 999], "off": [drawer, second], "text": [str(drawer)],
              "spaced": [second]}[pick]
    oid = order_with()
    before = document_of(oid)
    seen = both.press(way, staff.admin.id, oid, _body(oid, *picked))
    done = status(seen) == 200
    assert done is (pick in ("two", "text", "spaced")) and (done or untouched(seen, oid, before))


@pytest.mark.parametrize("way", WAYS)
@pytest.mark.parametrize("send", [
    {}, {"data": "글자", "content_type": "application/json"}, {"data": "글자"}, {"json": []}, {"json": ["a"]}, {"json": "글자"},
    {"json": {}}, {"json": {"order_ids": [1], "user_ids": None}}, {"json": {"order_ids": None, "user_ids": [1]}},
    {"json": {"order_ids": "글자", "user_ids": "글자"}}, {"json": {"order_ids": [1], "user_ids": 3}},
    {"json": {"order_ids": 1, "user_ids": [4]}}, {"json": {"order_ids": [1], "user_ids": [{"id": 1}]}}])
def test_odd_body(both: HandoffSides, staff: Any, way: str, send: dict[str, Any]) -> None:
    """비었거나 이상한 본문이 와도 답과 남는 것이 같다."""
    both.press(way, staff.admin.id, order_with(), **send)


@pytest.mark.parametrize("way", WAYS)
@pytest.mark.parametrize("document", ODD_DOCUMENTS)
def test_document(both: HandoffSides, staff: Any, way: str, document: Any) -> None:
    """앞선 담당 · 이력 · 출고 칸이 비었거나 이상해도 적는 모양과 칸의 차례가 같다."""
    oid = order_with()
    change_order(oid, structured_data=document)
    seen = both.press(way, staff.admin.id, oid, _body(oid, staff.drawer.id))
    assert status(seen) == 200
    assert row(seen, oid)["assignments"]["drawing_assignee_user_ids"] == [staff.drawer.id]
    assert row(seen, oid)["workflow"]["history"][-1]["updated_at"] == "2026-11-28T12:00:00.654321"


@pytest.mark.parametrize("way", WAYS)
def test_text_document(both: HandoffSides, staff: Any, way: str) -> None:
    """문서가 글자로 들어 있는 옛 주문도 같다."""
    for text in ('{"workflow": {"stage": "CONFIRM"}}', "글자", "[]"):
        oid = order_with()
        change_order(oid, structured_data=text)
        both.press(way, staff.admin.id, oid, _body(oid, staff.drawer.id))


def test_what_one_leaves(both: HandoffSides, staff: Any) -> None:
    """하나씩 지정하면 앞선 담당까지 이벤트에 남고, 저장한 뒤 목록을 새로 읽게 한다. 알림은 없다."""
    oid = order_with(stage="DRAWING", mutation_version=4, extra={
        "drawing_assignees": [{"id": 9, "name": "김철수"}], "assignments": {"drawing_assignee_user_ids": [9]}})
    seen = both.press("assign", staff.admin.id, oid, _body(oid, staff.drawer.id))
    event, document = _events(seen)[0], row(seen, oid)
    assert (event["before"], event["after"], event["before_ids"]) == ("김철수", "이영희", [9])
    assert (event["change_method"], document["shipment"]["drawing_managers"]) == ("API", ["이영희"])
    assert document["workflow"]["history"][-1]["stage"] == "DRAWING"
    assert seen["tables"]["security_logs"][0]["action"] == "DRAFTSMAN_ASSIGNED"
    assert not seen["tables"]["notifications"]
    names = [step if isinstance(step, str) else step[0] for step in seen["trace"]]
    # 다른 사람이 같은 주문을 저장하는 중이면 끝나기를 기다렸다가 새로 읽고 적는다
    assert names.index("lock_order_row") < names.index("commit") < names.index("invalidate_dashboard_families")
    assert names.count("commit") == 1


def test_what_many_leave(both: HandoffSides, staff: Any) -> None:
    """한꺼번에 지정하면 주문마다 이벤트와 기록이 남고, 저장은 한 번만 한다."""
    oids = [order_with(), order_with(stage="DRAWING"), order_with()]
    second = make_user("홍길동", team="DRAWING")
    seen = both.press("batch", staff.drawer.id, None, {"order_ids": oids, "user_ids": [second.id, staff.drawer.id]})
    answer = seen["answer"][0][1]
    assert (answer["success_count"], answer["failed_count"], answer["failed_orders"]) == (3, 0, [])
    assert len(_events(seen)) == len(seen["tables"]["security_logs"]) == 3
    assert "(일괄)" in seen["tables"]["security_logs"][0]["message"] and _events(seen)[0]["after_ids"] == [second.id, staff.drawer.id]
    assert seen["trace"].count("commit") == 1


@pytest.mark.parametrize("bad", [[], [0], [0, 50], [50]])
def test_missing_among_many(both: HandoffSides, staff: Any, bad: list[int]) -> None:
    """하나라도 없는 주문이 섞이면 모두 거절한다. 같은 번호를 두 번 보내도 그렇다."""
    oid = order_with()
    before = document_of(oid)
    seen = both.press("batch", staff.admin.id, None, {"order_ids": [oid, *(oid + n for n in bad)], "user_ids": [staff.drawer.id]})
    assert status(seen) == (400 if bad else 200) and (not bad or untouched(seen, oid, before))


@pytest.mark.parametrize("name", ["_ensure_dict", "apply_drawing_assignees", "_audit_draftsman_assign"])
@pytest.mark.parametrize("broken", [{1}, {0, 2}, {0, 1, 2}])
def test_some_of_many_fail(both: HandoffSides, staff: Any, name: str, broken: set[int]) -> None:
    """몇 건이 막혀도 나머지는 저장하고, 막힌 주문의 까닭을 답에 싣는다. 새 코드는 까닭을 기록에도 남긴다."""
    oids = [order_with() for _ in range(3)]
    calls: list[int] = []
    for module in (old_draftsman, new_draftsman.assign_batch.__globals__):
        space = module if isinstance(module, dict) else vars(module)
        key = name if name in space else name.lstrip("_")
        real = space[key]

        def sometimes(*args: Any, _real: Any = real, **kwargs: Any) -> Any:
            """정한 차례에만 넘어진다."""
            calls.append(1)
            if (len(calls) - 1) % 3 in broken:
                raise ValueError("이 주문만 막힘")
            return _real(*args, **kwargs)

        both.patch.setitem(space, key, sometimes)
    seen = both.press("batch", staff.admin.id, None, {"order_ids": oids, "user_ids": [staff.drawer.id]})
    answer = seen["answer"][0][1]
    assert (answer["success_count"], answer["failed_count"]) == (3 - len(broken), len(broken))
    assert answer["failed_orders"] == [f"#{oids[n]}: 도면 담당자를 지정하지 못했습니다." for n in sorted(broken)]
    assert f"(실패: {len(broken)}건)" in answer["message"]
    assert [step[2] for step in steps(seen, "log")] == ["handled exception endpoint=/ batch-assign-draftsman"] * len(broken)


@pytest.mark.parametrize("way", WAYS)
def test_send_the_same_thing_twice(both: HandoffSides, staff: Any, way: str) -> None:
    """같은 열쇠와 어긋난 판 번호를 달아도 보지 않고 두 번 다 적는다. 판 번호는 옛것처럼 올린다."""
    oid = order_with(mutation_version=4)
    body = _body(oid, staff.drawer.id)
    seen = both.press(way, staff.admin.id, oid, body, body, headers={"Idempotency-Key": "same", "If-Match": '"999"'})
    assert [answer[0] for answer in seen["answer"]] == [200, 200] and len(_events(seen)) == 2
    assert order_row(seen, oid)["mutation_version"] >= 4


@pytest.mark.parametrize("way", WAYS)
def test_commit_fails(both: HandoffSides, staff: Any, way: str) -> None:
    """커밋하다 넘어지면 500 이고 남는 것이 없다. 까닭은 기록에만 남긴다."""
    both.fail_commit = True
    oid = order_with()
    before = document_of(oid)
    seen = both.press(way, staff.admin.id, oid, _body(oid, staff.drawer.id))
    assert status(seen) == 500 and row(seen, oid) == before and not steps(seen, "invalidate_dashboard_families")
    assert len(steps(seen, "log")) == 1


@pytest.mark.parametrize("way", WAYS)
@pytest.mark.parametrize("name", [
    "get_db", "get_user_by_id", "can_modify_domain", "_ensure_dict", "apply_drawing_assignees", "_audit_draftsman_assign",
    "log_access", "invalidate_dashboard_families"])
@pytest.mark.parametrize("error", [SQLAlchemyError("DB 오류"), ValueError("그 밖의 오류")])
def test_something_breaks(both: HandoffSides, staff: Any, way: str, name: str, error: Exception) -> None:
    """찾다가 · 적다가 · 비우다가 넘어질 때 남는 것과 답이 같다."""
    both.broken(name, error)
    oid = order_with()
    both.press(way, staff.chief.id if name == "can_modify_domain" else staff.drawer.id, oid, _body(oid, staff.drawer.id))


@pytest.mark.parametrize("data", [{}, {"user_ids": []}, {"user_ids": ["drawer"]}, {"user_ids": ["sales"]}, None])
@pytest.mark.parametrize("person", ["admin", "sales", None])
def test_from_payload(both: HandoffSides, staff: Any, data: Any, person: str | None) -> None:
    """승인을 기다렸다 하는 실행기가 로그인 없이 바로 불러도 같다."""
    oid, who = order_with(), getattr(staff, person).id if person else None
    names = (data or {}).get("user_ids", [])
    body = data and {**data, "user_ids": [getattr(staff, name).id for name in names]}
    both.rules("assign_draftsman_from_payload", old_draftsman, new_draftsman,
               lambda: oid, lambda: copy.deepcopy(body), lambda: who)


@pytest.mark.parametrize("person", ["nobody", "drawer", "off", "admin", "sales", "spaced", "teamless"])
@pytest.mark.parametrize("document", [
    *ODD_DOCUMENTS[1:], {"assignments": {"drawing_assignee_user_ids": []}}, {"assignments": {"drawing_assignee_user_ids": ["글자"]}},
    {"drawing_assignees": [{"id": 7, "name": "홍길동"}]}, {"drawing_assignees": [{"name": "홍길동"}, {"name": "김철수"}]}])
def test_wizard_saver(both: HandoffSides, staff: Any, person: str, document: dict[str, Any]) -> None:
    """담당이 없는 주문을 도면팀이 마법사로 저장하면 그 사람이 담당이 된다. 담당이 있거나 도면팀이 아니면 그대로다."""
    oid = order_with()
    user = getattr(staff, person, staff.drawer)
    changed = {"off": {"is_active": False}, "spaced": {"team": " DRAWING "}, "teamless": {"team": None}}.get(person, {})
    for name, value in changed.items():
        setattr(db_session.get(User, user.id), name, value)
    db_session.commit()
    if isinstance(document.get("assignments"), str):
        document = {**document, "assignments": None}  # 글자가 든 칸은 담당을 읽는 쪽이 먼저 넘어진다
    seen = both.rules("maybe_auto_assign_wizard_saver", old_assignee, new_assignee, lambda: db_session, lambda: oid,
                      lambda: copy.deepcopy(document), lambda: None if person == "nobody" else db_session.get(User, user.id))
    answer, [after, *_] = seen["answer"]
    if person not in ("drawer", "spaced"):
        assert answer is None and after == document and not _events(seen)
    elif answer:
        assert answer == {"user_id": user.id, "name": "이영희"} and _events(seen)[0]["change_method"] == "WIZARD_AUTO"
        assert after["assignments"]["drawing_assignee_user_ids"] == [user.id]


def test_wizard_saver_without_name(both: HandoffSides) -> None:
    """이름이나 팀 칸이 없는 사람이 와도 같다."""
    oid = order_with()
    people = [SimpleNamespace(), SimpleNamespace(is_active=True), SimpleNamespace(team="DRAWING", id=3, name="이영희"),
              SimpleNamespace(is_active=True, team="DRAWING", id="3", name="")]
    for person in people:
        both.rules("maybe_auto_assign_wizard_saver", old_assignee, new_assignee, lambda: db_session, lambda: str(oid), dict,
                   lambda person=person: person)
