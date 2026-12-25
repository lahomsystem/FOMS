"""고객컨펌 완료를 옛 주소와 새 주소에 똑같이 시켜 견준다."""

from __future__ import annotations

from typing import Any

import pytest
from sqlalchemy.exc import SQLAlchemyError

import foms.areas.drawing_confirm.service.receipt_command as new_command
import foms.services.orders.drawing_receipt_command as old_command
from db import db_session
from foms.services.orders.admin_override import record_admin_override_event
from foms.services.orders.order_transition_service import StageConflictError, TransitionError
from foms.services.orders.revision import RevisionConflictError, RevisionError
from models import Order, User
from tests.areas.drawing_confirm.receipt_sides import (
    FIRST,
    LOCAL_CLOCK,
    NOW,
    SECOND,
    ReceiptSides,
    items,
    names,
    order_row,
    partner,
    sent_order,
)
from tests.areas.drawing_confirm.revision_sides import CUSTOMER, row, steps
from tests.support.drawing_fix_transfer_seed import key, make_user

PUSHES = ("enqueue_push_for_notification", "emit_erp_notification_to_users", "invalidate_badge_cache_for_user_ids")
FORCED = {"admin_override": True, "override_reason": "고객과 전화로 확인함"}


@pytest.fixture
def both(app: Any, monkeypatch: Any) -> ReceiptSides:
    """고객컨펌 완료의 옛 쪽과 새 쪽을 견주는 도구."""
    return ReceiptSides(app, monkeypatch)


def _status(seen: dict[str, Any]) -> int:
    return seen["answer"][-1][0]


def _untouched(seen: dict[str, Any], order_id: int, drawing: str = "TRANSFERRED") -> bool:
    """도면 상태가 그대로고 알림 · 이벤트 · 발송이 하나도 없다."""
    tables = seen["tables"]
    return (row(seen, order_id)["drawing_status"] == drawing and not tables["notifications"]
            and not tables["order_events"] and not steps(seen, *PUSHES))


@pytest.mark.parametrize("person", ["nobody", "sales", "other", "chief", "drawer", "admin", "viewer"])
def test_who_may_press(both: ReceiptSides, staff: Any, person: str) -> None:
    """되고 안 되는 사람이 같고, 안 되는 사람은 아무것도 남기지 못한다."""
    oid = sent_order()
    who = None if person == "nobody" else getattr(staff, person).id
    seen = both.confirm(who, oid, {})
    expected = {"nobody": 302, "sales": 200, "drawer": 200, "admin": 200}.get(person, 403)
    assert _status(seen) == expected
    assert ("commit" in seen["trace"]) is (expected == 200)
    assert _untouched(seen, oid) is (expected != 200)


@pytest.mark.parametrize("team", ["SALES", "CS"])
@pytest.mark.parametrize("body", [
    {}, {"emergency_override": True}, {"emergency_override": True, "override_reason": "  "}, {"emergency_override": "네"},
    {"emergency_override": True, "override_reason": " 담당자가 쉬는 날 "}, {"override_reason": "까닭만"}, FORCED])
def test_manager_steps_in(both: ReceiptSides, team: str, body: dict[str, Any]) -> None:
    """책임자가 급히 대신 누를 때 되는 조건 · 거절하는 글 · 기록에 남는 까닭이 같다."""
    who = make_user("김철수", team=team, role="MANAGER").id
    oid = sent_order(extra={"assignments": {"sales_assignee_user_ids": [who + 100]}})
    seen = both.confirm(who, oid, body)
    if body.get("emergency_override") is True and body.get("override_reason", "").strip():
        assert _status(seen) == 200
        event = next(line for line in seen["tables"]["order_events"] if line["event_type"] == "DRAWING_STATUS_CHANGED")
        assert event["payload"]["is_override"] is True and event["payload"]["override_reason"] == "담당자가 쉬는 날"


@pytest.mark.parametrize("missing", [True, False])
def test_order_that_is_not_there(both: ReceiptSides, staff: Any, missing: bool) -> None:
    """없는 주문은 404 다. 지운 주문도 옛 주소와 같은 답을 한다."""
    oid = sent_order(**({} if missing else {"status": "DELETED", "deleted_at": NOW}))
    seen = both.confirm(staff.admin.id, oid + 50 if missing else oid, {})
    if missing:
        assert _status(seen) == 404 and _untouched(seen, oid)


def test_user_gone_after_login_check(both: ReceiptSides, staff: Any) -> None:
    """문을 지난 뒤 사람을 찾지 못하면 401 이다."""
    calls: list[int] = []

    def once(uid: int) -> User | None:
        """한 요청에 두 번 부르는 가운데 앞의 한 번만 사람을 준다."""
        calls.append(uid)
        return db_session.get(User, uid) if len(calls) % 2 else None

    both.everywhere("get_user_by_id", once)
    oid = sent_order()
    seen = both.confirm(staff.admin.id, oid, {})
    assert _status(seen) == 401 and steps(seen, "lock_order_row") and _untouched(seen, oid)


@pytest.mark.parametrize("person", ["sales", "admin"])
@pytest.mark.parametrize("status", ["WAITING", "TRANSFERRED", "CONFIRMED", "RETURNED", "", None])
def test_drawing_status(both: ReceiptSides, staff: Any, person: str, status: str | None) -> None:
    """보낸 도면만 확인할 수 있다. 이미 확인했으면 400 이다."""
    seen = both.confirm(getattr(staff, person).id, sent_order(drawing=status), {})
    assert _status(seen) == (200 if status == "TRANSFERRED" else 400)


@pytest.mark.parametrize("status", ["WAITING", "CONFIRMED", "RETURNED", "", None, "TRANSFERRED"])
def test_admin_skips_status_check(both: ReceiptSides, staff: Any, status: str | None) -> None:
    """관리자가 까닭을 적으면 도면 상태를 건너뛰고, 실제로 건너뛴 때만 그 기록을 남긴다."""
    seen = both.confirm(staff.admin.id, sent_order(drawing=status), FORCED)
    kinds = [line["event_type"] for line in seen["tables"]["order_events"]]
    assert _status(seen) == 200
    assert ("ADMIN_OVERRIDE_USED" in kinds) is (status != "TRANSFERRED")


@pytest.mark.parametrize(("person", "body", "expected"), [
    ("sales", FORCED, 403), ("drawer", FORCED, 403), ("admin", {"admin_override": True}, 422),
    ("admin", {"admin_override": True, "override_reason": " "}, 422), ("admin", {"admin_override": {"a": 1}}, 400),
    ("sales", {"admin_override": "true"}, 400)])
def test_admin_skip_refused(both: ReceiptSides, staff: Any, person: str, body: dict[str, Any], expected: int) -> None:
    """관리자가 아니거나 까닭이 없으면 거절하고 거절한 기록만 남긴다."""
    oid = sent_order(drawing="WAITING")
    seen = both.confirm(getattr(staff, person).id, oid, body)
    assert _status(seen) == expected and _untouched(seen, oid, "WAITING")
    assert bool(seen["tables"]["security_logs"]) is (body["admin_override"] != "true")


@pytest.mark.parametrize("stage", ["RECEIVED", "MEASURE", "DRAWING", "CONFIRM", "PRODUCTION", "CONSTRUCTION", "COMPLETED"])
def test_stage(both: ReceiptSides, staff: Any, stage: str) -> None:
    """도면 단계만 고객컨펌으로 옮기고 나머지는 그대로 둔다. 도면팀에는 고객컨펌 단계일 때만 알린다."""
    oid = sent_order(stage)
    seen = both.confirm(staff.sales.id, oid, {})
    after = "CONFIRM" if stage == "DRAWING" else stage
    answer = seen["answer"][0][1]
    assert (answer["new_stage"], answer["stage_moved"]) == (after, stage == "DRAWING")
    assert order_row(seen, oid)["erp_stage_code"] == after
    assert bool(seen["tables"]["notifications"]) is (after == "CONFIRM")


@pytest.mark.parametrize("stage", ["DRAWING", "PRODUCTION"])
@pytest.mark.parametrize("workflow", [None, {}, {"stage_updated_at": "2026-11-01T00:00:00", "history": [{"stage": "RECEIVED"}]}])
def test_stage_history(both: ReceiptSides, staff: Any, stage: str, workflow: dict[str, Any] | None) -> None:
    """단계 이력은 앞의 줄을 남긴 채 한 줄만 더하고, 옮기지 않았으면 오래전 시각을 쓰지 않는다."""
    whole = workflow and {"stage": stage, **workflow}
    oid = sent_order(stage, extra={"workflow": whole})
    seen = both.confirm(staff.sales.id, oid, {})
    if workflow:
        assert row(seen, oid)["workflow"]["history"][-1]["updated_at"] == NOW.isoformat()


def test_what_is_left(both: ReceiptSides, staff: Any) -> None:
    """문서 · 알림 줄 · 기록 줄 · 판 번호가 남고, 알림은 저장한 뒤에만 나간다."""
    oid = sent_order()
    version = db_session.get(Order, oid).mutation_version
    seen = both.confirm(staff.sales.id, oid, {})
    document, last = row(seen, oid), row(seen, oid)["drawing_transfer_history"][-1]
    assert document["drawing_status"] == "CONFIRMED" and document["drawing_confirmed_by"] == "홍길동"
    assert document["drawing_confirmed_at"] == LOCAL_CLOCK.now().isoformat()
    assert (last["action"], last["at"], last["files_count"]) == ("CONFIRM_RECEIPT", "2026-11-28 03:00:00", 2)
    notice = seen["tables"]["notifications"][0]
    assert notice["target_team"] == "DRAWING" and CUSTOMER in notice["message"] and "(홍길동)" in notice["message"]
    assert order_row(seen, oid)["mutation_version"] == version + 1
    done = names(seen)
    assert done.count("commit") == 1
    assert done.index("commit") < min(done.index(name) for name in (*PUSHES, "invalidate_order_dashboard_families"))


@pytest.mark.parametrize("stage", ["DRAWING", "CONFIRM"])
def test_drawing_people_get_the_notice(both: ReceiptSides, staff: Any, stage: str) -> None:
    """도면 담당자가 있으면 한 사람씩 받고, 누른 사람은 빠진다. 아무도 안 남으면 도면팀이 받는다."""
    mate = make_user("김철수", team="DRAWING")
    chosen = {"assignments": {"drawing_assignee_user_ids": [staff.drawer.id, mate.id, mate.id]}}
    for who, expected in ((staff.sales, [staff.drawer.id, mate.id]), (staff.drawer, [mate.id])):
        seen = both.confirm(who.id, sent_order(stage, extra=chosen), {})
        fresh = [line for line in seen["tables"]["notifications"] if line["created_by_user_id"] == who.id]
        assert [line["target_user_id"] for line in fresh] == expected
    alone = {"assignments": {"drawing_assignee_user_ids": [staff.drawer.id]}}
    seen = both.confirm(staff.drawer.id, sent_order(stage, extra=alone), {})
    assert seen["tables"]["notifications"][-1]["target_team"] == "DRAWING"


@pytest.mark.parametrize("name", [None, "", " "])
def test_order_without_customer_name(both: ReceiptSides, staff: Any, name: str | None) -> None:
    """고객 이름 칸이 비면 문서에서 찾고, 문서에도 없으면 이름 없이 알린다."""
    both.confirm(staff.sales.id, sent_order(customer_name=name or ""), {})
    both.confirm(staff.sales.id, sent_order(customer_name=name or "", extra={"parties": {"manager": {"name": "홍길동"}}}), {})


def test_presser_without_name(both: ReceiptSides, staff: Any) -> None:
    """누른 사람의 이름이 비었으면 알림 줄의 만든 사람 이름을 비워 둔다."""
    db_session.get(User, staff.admin.id).name = ""
    db_session.commit()
    seen = both.confirm(staff.admin.id, sent_order(), {})
    assert _status(seen) == 200 and seen["tables"]["notifications"][0]["created_by_name"] is None


@pytest.mark.parametrize("stage", ["DRAWING", "CONFIRM", "PRODUCTION"])
def test_partner_order(both: ReceiptSides, staff: Any, stage: str) -> None:
    """협력사 주문이면 협력사 직원에게도 알린다. 생산에 넘어갔으면 알리지 않는다."""
    org, mate = partner()
    seen = both.confirm(staff.sales.id, sent_order(stage, partner_org_id=org), {})
    told = [line for line in seen["tables"]["notifications"] if line["target_user_id"] == mate]
    assert len(told) == (0 if stage == "PRODUCTION" else 1)


@pytest.mark.parametrize("stage", ["DRAWING", "PRODUCTION"])
@pytest.mark.parametrize("body", [
    {"customer_ok": True, "customer_ok_via": "kakao", "customer_ok_note": " 좋다고 하심 "}, {"customer_ok": False},
    {"customer_ok": True, "customer_ok_via": "모름"}, {"customer_ok_note": 3}])
def test_customer_ok(both: ReceiptSides, staff: Any, stage: str, body: dict[str, Any]) -> None:
    """고객이 확인해 준 내용은 이번 확정 줄에만 붙는다."""
    oid = sent_order(stage)
    history = row(both.confirm(staff.sales.id, oid, body), oid)["drawing_transfer_history"]
    assert "customer_ok" in history[-1] and all("customer_ok" not in line for line in history[:-1])


def _pick(*uids: str, reason: str = "customer_change", **more: Any) -> dict[str, Any]:
    """그 제품들을 취소하는 본문."""
    return {"cancel_items": [{"uid": uid, "reason": reason, **more} for uid in uids]}


@pytest.mark.parametrize("stage", ["DRAWING", "PRODUCTION"])
@pytest.mark.parametrize("body", [
    {"final_drawing_keys": ["s1"]}, {"final_drawing_keys": ["s1", "s0"]}, _pick(SECOND), _pick("idx:2"),
    {**_pick(SECOND, "idx:2", reason="other", note="다시 재기로 함"), "final_drawing_keys": ["s0"]}])
def test_part_of_the_order(both: ReceiptSides, staff: Any, stage: str, body: dict[str, Any]) -> None:
    """고른 도면만 남기고 고른 제품만 취소한다. 제품을 취소한 때만 취소 이벤트를 남긴다."""
    workers = {"construction_workers": ["김철수"], "item_workers": {FIRST: ["김철수"], SECOND: ["이영희"]}}
    oid = sent_order(stage, extra={"items": items(FIRST, SECOND, None), "shipment": workers})
    sent = {**body}
    if "final_drawing_keys" in body:
        sent["final_drawing_keys"] = [key(oid, name) for name in body["final_drawing_keys"]]
    seen = both.confirm(staff.sales.id, oid, sent)
    kinds = [line["event_type"] for line in seen["tables"]["order_events"]]
    assert _status(seen) == 200
    assert ("ITEM_CANCELLED_AT_CONFIRM" in kinds) is ("cancel_items" in body)
    cancelled = [line for line in row(seen, oid)["items"] if line.get("cancel")]
    assert len(cancelled) == len(body.get("cancel_items", []))


@pytest.mark.parametrize(("body", "code"), [
    ({"final_drawing_keys": []}, "NO_FINAL_DRAWING"), ({"final_drawing_keys": ["없는 도면"]}, "UNKNOWN_DRAWING"),
    ({"final_drawing_keys": "a"}, "INVALID_FINAL_DRAWINGS"), ({"cancel_items": "a"}, "INVALID_CANCEL_ITEMS"),
    (_pick("없음"), "UNKNOWN_ITEM"), (_pick(FIRST, SECOND), "NO_ITEMS_LEFT"),
    (_pick(FIRST, reason="모름"), "INVALID_CANCEL_REASON"), (_pick(FIRST, reason="other"), "CANCEL_NOTE_REQUIRED")])
def test_part_refused(both: ReceiptSides, staff: Any, body: dict[str, Any], code: str) -> None:
    """잘못 고르면 까닭 이름과 함께 400 이고 아무것도 바뀌지 않는다."""
    oid = sent_order(extra={"items": items(FIRST, SECOND)})
    seen = both.confirm(staff.sales.id, oid, body)
    assert _status(seen) == 400 and seen["answer"][0][1]["code"] == code and _untouched(seen, oid)


@pytest.mark.parametrize("extra", [
    {"drawing_current_files": None}, {"drawing_current_files": []}, {"drawing_current_files": 3},
    {"drawing_current_files": [None, "글자", {"filename": "a.png"}, {"key": " b "}]}, {"workflow": "글자"},
    {"drawing_transfer_history": []}, {"shipment": {"item_workers": {}}}])
def test_odd_document(both: ReceiptSides, staff: Any, extra: dict[str, Any]) -> None:
    """주문 문서가 비었거나 이상해도 답과 남는 것이 같다."""
    for body in ({}, {"final_drawing_keys": ["b"]}):
        both.confirm(staff.admin.id, sent_order(extra=extra), body)


@pytest.mark.parametrize("send", [
    {}, {"data": "글자", "content_type": "application/json"}, {"json": []}, {"json": ["a"]}, {"json": "글자"}, {"json": 3},
    {"json": {"override_reason": 3}}, {"json": {"override_reason": None, "emergency_override": None}}])
def test_odd_body(both: ReceiptSides, staff: Any, send: dict[str, Any]) -> None:
    """비었거나 이상한 본문이 와도 답과 남는 것이 같다."""
    both.confirm(staff.sales.id, sent_order(), **send)


def test_body_that_breaks_before_the_order(both: ReceiptSides, staff: Any) -> None:
    """본문이 목록이면 주문을 읽기도 전에 500 이다."""
    seen = both.confirm(staff.sales.id, sent_order(), ["a"])
    assert _status(seen) == 500 and not steps(seen, "lock_order_row", "rollback")


@pytest.mark.parametrize("stage", ["DRAWING", "PRODUCTION"])
def test_same_key_again(both: ReceiptSides, staff: Any, stage: str) -> None:
    """같은 열쇠로 다시 보내면 두 번째는 이미 확인한 도면이라 400 이고 기록이 늘지 않는다."""
    oid = sent_order(stage)
    body = {"idempotency_key": "again-1"}
    seen = both.confirm(staff.sales.id, oid, body, body, headers={"Idempotency-Key": "again-1"})
    assert [answer[0] for answer in seen["answer"]] == [200, 400]
    kinds = [line["event_type"] for line in seen["tables"]["order_events"]]
    assert kinds.count("DRAWING_STATUS_CHANGED") == 1
    assert len(seen["tables"]["order_mutation_receipts"]) == 1


@pytest.mark.parametrize("version", ["1", "99", "글자"])
def test_page_opened_long_ago(both: ReceiptSides, staff: Any, version: str) -> None:
    """화면이 아는 판 번호가 달라도 옛 주소와 같은 답을 한다."""
    both.confirm(staff.sales.id, sent_order(), {"expected_version": version}, headers={"If-Match": version})


@pytest.mark.parametrize("error", [
    RevisionConflictError({1: 7}), RevisionError("판이 다르다"), TransitionError("옮길 수 없다"),
    StageConflictError("MAIN", "DRAWING", "CONFIRM")])
def test_stage_move_refused(both: ReceiptSides, staff: Any, error: Exception) -> None:
    """단계를 옮기다 판 번호나 단계가 어긋나면 되감고 까닭 이름과 함께 거절한다."""
    both.broken("transition_order", error)
    oid = sent_order()
    seen = both.confirm(staff.sales.id, oid, {})
    answer = seen["answer"][0]
    assert answer[0] == error.status_code and answer[1]["code"]
    assert "rollback" in seen["trace"] and _untouched(seen, oid)


@pytest.mark.parametrize("error", [RevisionError("판이 다르다"), SQLAlchemyError("저장하다 넘어짐"), ValueError("그 밖의 오류")])
def test_write_fails(both: ReceiptSides, staff: Any, error: Exception) -> None:
    """단계를 옮기지 않고 저장하다 넘어지면 되감고 500 이다."""
    both.broken("execute_single_order_write", error)
    oid = sent_order("PRODUCTION")
    seen = both.confirm(staff.sales.id, oid, {})
    assert _status(seen) == 500 and "rollback" in seen["trace"] and _untouched(seen, oid)


def test_commit_fails(both: ReceiptSides, staff: Any) -> None:
    """커밋하다 넘어지면 되감고 500 이다."""
    both.fail_commit = True
    oid = sent_order()
    seen = both.confirm(staff.sales.id, oid, {})
    assert _status(seen) == 500 and "rollback" in seen["trace"] and _untouched(seen, oid)


@pytest.mark.parametrize("name", [
    "lock_order_row", "can_confirm_drawing_receipt", "record_drawing_receipt", "record_admin_override_event",
    "sync_erp_flat_columns", "normalize_item_workers", "finalize_drawing_files_on_confirm", "transition_order",
    "apply_drawing_customer_confirmed_alert", "finalize_drawing_customer_confirmed_alert", "fan_out_new_notification",
    "enqueue_push_for_notification", "resolve_recipients_for_notification", "invalidate_badge_cache_for_user_ids",
    "emit_erp_notification_to_users", "notify_partner_drawing_ready", "invalidate_order_dashboard_families"])
@pytest.mark.parametrize("error", [SQLAlchemyError("DB 오류"), ValueError("그 밖의 오류")])
def test_something_breaks(both: ReceiptSides, staff: Any, name: str, error: Exception) -> None:
    """저장하다가 · 알리다가 · 비우다가 넘어질 때 남는 것과 답이 같다."""
    both.broken(name, error)
    chosen = {"assignments": {"drawing_assignee_user_ids": [staff.drawer.id, make_user("김철수", team="DRAWING").id]},
              "items": items(FIRST, SECOND)}
    oid = sent_order(drawing="RETURNED", extra=chosen)
    both.confirm(staff.admin.id, oid, {**FORCED, **_pick(SECOND)})


@pytest.mark.parametrize("name", ["apply_drawing_customer_confirmed_alert", "fan_out_new_notification"])
def test_receipt_survives_broken_notice(both: ReceiptSides, staff: Any, name: str) -> None:
    """알림 줄을 못 만들어도 확정은 저장하고, 반쯤 만든 줄은 남기지 않는다."""
    both.broken(name, ValueError("받을 사람을 못 찾음"))
    oid = sent_order()
    seen = both.confirm(staff.sales.id, oid, {})
    assert _status(seen) == 200 and row(seen, oid)["drawing_status"] == "CONFIRMED"
    assert not seen["tables"]["notifications"] and not steps(seen, *PUSHES)
    assert steps(seen, "log")


def test_partner_uses_the_same_record(both: ReceiptSides, staff: Any) -> None:
    """협력사 화면에서 부를 때처럼 이름과 화면 이름을 달리 넘겨도 남는 것이 같다."""
    oid = sent_order("CONFIRM")

    def run(command: Any) -> Any:
        """한쪽의 기록 함수를 바로 부른다."""
        with both.app.test_request_context("/"):
            order = db_session.get(Order, oid)
            after = command.record_drawing_receipt(
                db_session, order, actor_user_id=staff.sales.id, actor_name="이영희 (협력사)", old_drawing_status=None,
                old_stage="CONFIRM", stage_moved=False, body=None, source_screen="partner_portal")
            db_session.commit()
            return after

    seen = both.compare(lambda: run(old_command), lambda: run(new_command))
    assert seen["answer"] == "CONFIRM"
    assert seen["tables"]["order_events"][-1]["payload"]["source_screen"] == "partner_portal"


def test_override_event_is_shared() -> None:
    """검사를 건너뛴 기록은 두 쪽이 같은 함수로 남긴다."""
    import foms.api.drawing.erp_orders_draftsman as old_routes
    import foms.areas.drawing_confirm.service.receipt as new_receipt

    assert old_routes.record_admin_override_event is new_receipt.record_admin_override_event is record_admin_override_event
