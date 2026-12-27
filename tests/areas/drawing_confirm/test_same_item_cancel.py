"""확정된 제품 취소를 옛 주소와 새 주소에 똑같이 시켜 견준다."""

from __future__ import annotations

from typing import Any

import pytest
from sqlalchemy.exc import SQLAlchemyError

from db import db_session
from models import OrderEvent
from tests.areas.drawing_confirm.order_write_sides import (
    FIRST,
    SECOND,
    SENDS,
    THIRD,
    WriteSides,
    change_document,
    confirmed_order,
    status,
    untouched,
)
from tests.areas.drawing_confirm.revision_sides import row, steps
from tests.areas.drawing_fix.both_sides import NOW, change_order
from tests.support.drawing_fix_transfer_seed import key, make_user, put_mark, sd_of

ASKED = {"reason": "customer_change"}


@pytest.fixture
def both(app: Any, monkeypatch: Any) -> WriteSides:
    """제품 취소의 옛 쪽과 새 쪽을 견주는 도구."""
    return WriteSides(app, monkeypatch)


def _names(seen: dict[str, Any]) -> list[str]:
    """한 일의 이름만 차례대로."""
    return [step if isinstance(step, str) else step[0] for step in seen["trace"]]


@pytest.mark.parametrize("person", ["nobody", "sales", "other", "chief", "drawer", "admin", "viewer", "worker"])
def test_who_may_cancel(both: WriteSides, staff: Any, person: str) -> None:
    """되고 안 되는 사람이 같고, 안 되는 사람은 아무것도 남기지 못한다."""
    oid = confirmed_order()
    before = sd_of(oid)
    staff.worker = make_user("김철수", team="PRODUCTION")
    who = None if person == "nobody" else getattr(staff, person).id
    seen = both.cancel(who, oid, SECOND, ASKED)
    expected = {"nobody": 401, "viewer": 403, "worker": 403}.get(person, 200)
    assert status(seen) == expected
    assert untouched(seen, before, oid) is (expected != 200)


@pytest.mark.parametrize("stage", ["DRAWING", "CONFIRM", "PRODUCTION", "CONSTRUCTION", "CS", "COMPLETED"])
def test_what_is_saved(both: WriteSides, staff: Any, stage: str) -> None:
    """취소 표시 · 빠진 도면 · 이벤트 · 기록 · 알림이 단계마다 같다."""
    oid = confirmed_order(stage)
    seen = both.cancel(staff.sales.id, oid, SECOND, {**ASKED, "note": " 이사를 미룸 "})
    saved = row(seen, oid)
    assert status(seen) == 200 and "commit" in seen["trace"]
    assert saved["items"][1]["cancel"] == {"at": NOW.isoformat(), "by_user_id": staff.sales.id, "reason": "customer_change",
                                           "note": "이사를 미룸", "source": "after_confirm"}
    assert [f["key"] for f in saved["drawing_current_files"]] == [key(oid, "s0"), key(oid, "s2")]
    assert [f["key"] for f in saved["drawing_excluded_files"]] == [key(oid, "s1")]
    log = seen["tables"]["security_logs"][0]
    assert log["user_id"] == staff.sales.id and "가짜화장대 · 고객 변심" in log["message"]
    assert bool(steps(seen, "emit_production_drawing_changed")) is (stage in ("PRODUCTION", "CONSTRUCTION"))
    assert bool(seen["tables"]["notifications"]) is (stage in ("CONFIRM", "PRODUCTION", "CONSTRUCTION"))


def test_order_of_work(both: WriteSides, staff: Any) -> None:
    """저장하고 나서야 알림 · 신호 · 화면 비우기가 이 차례로 나간다."""
    oid = confirmed_order()
    seen = both.cancel(staff.sales.id, oid, SECOND, ASKED)
    names = [n for n in _names(seen) if n in (*SENDS, "commit", "note")]
    first = [n for i, n in enumerate(names) if n not in names[:i]]
    assert not steps(seen, "log") and first[0] == "note" and first[1] == "commit" and first[-2:] == [
        "emit_production_drawing_changed", "invalidate_order_dashboard_families"]


@pytest.mark.parametrize("body", [
    {}, {"reason": ""}, {"reason": "변심"}, {"reason": "other"}, {"reason": "other", "note": "  "},
    {"reason": "other", "note": "크기가 안 맞음"}, {"reason": " customer_change ", "note": "가" * 250}, {"reason": 7, "note": 3},
    {"reason": "customer_change", "note": None}, {"reason": None, "note": ["목록"]}])
def test_reason_and_note(both: WriteSides, staff: Any, body: dict[str, Any]) -> None:
    """사유와 메모를 받는 규칙이 같다."""
    seen = both.cancel(staff.sales.id, confirmed_order(), SECOND, body)
    good = str(body.get("reason") or "").strip() == "customer_change" or body.get("note") == "크기가 안 맞음"
    assert status(seen) == (200 if good else 400)


@pytest.mark.parametrize("keys", [
    None, [], ["s1"], ["s0"], ["s0", "s2"], ["s0", "s1", "s2"], ["s0", ""], ["none"], [None], "s0", {"s0": 1}, 0, False])
def test_drawings_to_drop(both: WriteSides, staff: Any, keys: Any) -> None:
    """함께 뺄 도면을 고르지 않은 때와 고른 때, 잘못 보낸 때가 모두 같다."""
    oid = confirmed_order()
    sent = [key(oid, k) if k else k for k in keys] if isinstance(keys, list) else keys
    seen = both.cancel(staff.sales.id, oid, SECOND, {**ASKED, "exclude_drawing_keys": sent})
    if keys == ["s0", "s2"]:
        assert status(seen) == 400
    if keys in (None, ["s1"]):
        assert status(seen) == 200 and len(row(seen, oid)["drawing_current_files"]) == 2


@pytest.mark.parametrize("body", [[1], "글", 3, [], None])
def test_strange_body(both: WriteSides, staff: Any, body: Any) -> None:
    """본문이 사전이 아닐 때 답하거나 넘어지는 모습이 같다."""
    oid = confirmed_order()
    both.cancel(staff.sales.id, oid, SECOND, body)
    both.cancel(staff.sales.id, oid, SECOND, data="{깨진 글", content_type="application/json")
    both.cancel(staff.sales.id, oid, SECOND)


@pytest.mark.parametrize("uid", ["없는 번호", " ", "idx:0", "idx:1", "idx:9", FIRST, THIRD])
@pytest.mark.parametrize("numbered", [True, False])
def test_which_item(both: WriteSides, staff: Any, uid: str, numbered: bool) -> None:
    """번호가 없는 제품은 자리로 찾고, 취소할 때 새 번호를 매긴다."""
    oid = confirmed_order()
    if not numbered:
        change_document(oid, lambda sd: [item.pop("uid") for item in sd["items"]])
    seen = both.cancel(staff.sales.id, oid, uid, ASKED)
    found = uid in (FIRST, THIRD) if numbered else uid in ("idx:0", "idx:1")
    assert status(seen) == (200 if found else 400)


def test_already_cancelled_and_last_one(both: WriteSides, staff: Any) -> None:
    """이미 취소한 제품은 다시 취소하지 못하고, 제품을 모두 취소할 수도 없다."""
    oid = confirmed_order()
    seen = both.cancel(staff.sales.id, oid, SECOND, ASKED, ASKED)
    assert [answer[0] for answer in seen["answer"]] == [200, 400] and len(seen["tables"]["order_events"]) == 1
    change_document(oid, lambda sd: [sd["items"].pop(0), sd["items"].pop(0)])
    assert status(both.cancel(staff.sales.id, oid, THIRD, ASKED)) == 400


@pytest.mark.parametrize("drawing", ["WAITING", "TRANSFERRED", "RETURNED", "", None])
def test_before_confirm(both: WriteSides, staff: Any, drawing: str | None) -> None:
    """도면을 확정하기 전에는 거절한다."""
    oid = confirmed_order(extra={"drawing_status": drawing})
    before = sd_of(oid)
    seen = both.cancel(staff.sales.id, oid, SECOND, ASKED)
    assert status(seen) == 400 and seen["answer"][0][1]["code"] == "NOT_CONFIRMED" and untouched(seen, before, oid)


@pytest.mark.parametrize("document", [None, [], {}, "글"])
def test_strange_document(both: WriteSides, staff: Any, document: Any) -> None:
    """문서가 비었거나 사전이 아니어도 답이 같다."""
    oid = confirmed_order()
    change_order(oid, structured_data=document)
    assert status(both.cancel(staff.sales.id, oid, SECOND, ASKED)) == 400


@pytest.mark.parametrize("missing", [True, False])
def test_order_that_is_not_there(both: WriteSides, staff: Any, missing: bool) -> None:
    """없는 주문은 404 다. 지운 주문도 옛 주소와 같은 답을 한다."""
    oid = confirmed_order(**({} if missing else {"status": "DELETED", "deleted_at": NOW}))
    before = sd_of(oid)
    seen = both.cancel(staff.sales.id, oid + 50 if missing else oid, SECOND, ASKED)
    assert status(seen) == (404 if missing else 200)
    assert untouched(seen, before, oid) is missing


@pytest.mark.parametrize("version", ["0", "1", '"1"', ' "0" ', "99", "abc", "", "-1", "1.5", "²"])
def test_page_version(both: WriteSides, staff: Any, version: str) -> None:
    """화면이 보던 판 번호가 다르면 409 이고, 숫자가 아니면 견주지 않는다."""
    oid = confirmed_order()
    before = sd_of(oid)
    seen = both.cancel(staff.sales.id, oid, SECOND, ASKED, headers={"If-Match": version})
    if version == "99":
        assert status(seen) == 409 and untouched(seen, before, oid)


def test_same_key_again(both: WriteSides, staff: Any) -> None:
    """같은 열쇠로 다시 오면 한 번만 저장하고, 내용이 다르면 거절한다."""
    oid = confirmed_order()
    head = {"headers": {"Idempotency-Key": " test-key-1 "}}
    seen = both.cancel(staff.sales.id, oid, SECOND, ASKED, ASKED, {**ASKED, "note": "다른 글"},
                       {**ASKED, "exclude_drawing_keys": []}, {"reason": "other", "note": "x"}, **head)
    assert [answer[0] for answer in seen["answer"]] == [200, 200, 409, 409, 409]
    assert seen["answer"][1][1] == {"success": True, "data": {}, "error": None}
    assert len(seen["tables"]["order_events"]) == 1 and len(seen["tables"]["security_logs"]) == 1


@pytest.mark.parametrize("state", ["NEED", "DONE", "NONE", "BASIC"])
def test_work_is_stopped(both: WriteSides, staff: Any, state: str) -> None:
    """빠진 도면을 작업하던 사람만 멈추고, 그 사람에게 현장 알람이 간다."""
    oid = confirmed_order()
    for sheet in ("s0", "s1"):
        put_mark(oid, key(oid, sheet), "cut", state, name="김철수", sheet_id=sheet, picked=state != "NONE")
    seen = both.cancel(staff.sales.id, oid, SECOND, ASKED)
    stopped = steps(seen, "note")[0][2]["stopped"]
    assert len(stopped) == (1 if state == "NEED" else 0)
    changed = [m for m in seen["tables"]["production_part_marks"] if m["holders"]]
    assert all(m["drawing_key"] == key(oid, "s1") for m in changed)


@pytest.mark.parametrize("workers", [
    None, {"construction_workers": ["홍길동", "김철수"]},
    {"construction_workers": ["홍길동", "김철수"], "item_workers": {FIRST: ["홍길동"], SECOND: ["김철수"]}}])
def test_installers_follow(both: WriteSides, staff: Any, workers: dict[str, Any] | None) -> None:
    """제품마다 시공자를 나눈 주문만 취소한 제품의 시공자가 합친 목록에서 빠진다."""
    oid = confirmed_order("CONSTRUCTION", extra={"shipment": workers} if workers else None)
    seen = both.cancel(staff.sales.id, oid, SECOND, ASKED)
    if workers:
        kept = ["홍길동"] if "item_workers" in workers else ["홍길동", "김철수"]
        assert row(seen, oid)["shipment"]["construction_workers"] == kept


@pytest.mark.parametrize("item", [{"name": " 옛이름장 "}, {"product_name": "", "name": ""}, {"product_name": 7}])
def test_item_name_in_notice(both: WriteSides, staff: Any, item: dict[str, Any]) -> None:
    """이름 칸이 다르거나 비어도 기록과 알림에 적는 이름이 같다."""
    oid = confirmed_order()
    change_document(oid, lambda sd: sd["items"].__setitem__(1, {"uid": SECOND, **item}))
    seen = both.cancel(staff.sales.id, oid, SECOND, ASKED)
    want = str(item.get("product_name") or item.get("name") or "품목").strip()
    assert f"{want} · 고객 변심" in seen["tables"]["security_logs"][0]["message"]


def test_strange_items_are_skipped(both: WriteSides, staff: Any) -> None:
    """제품 목록에 이상한 줄이 섞여도 같다."""
    oid = confirmed_order()
    change_document(oid, lambda sd: sd["items"].extend([None, "글", {"cancel": "글"}, {"cancel": {"at": None}}]))
    assert status(both.cancel(staff.sales.id, oid, SECOND, ASKED)) == 200


def test_two_in_a_row(both: WriteSides, staff: Any) -> None:
    """잇달아 둘을 취소하면 알림을 합치지 않고 따로 보낸다."""
    oid = confirmed_order()
    seen = both.cancel(staff.sales.id, oid, SECOND, ASKED)
    once = len(seen["tables"]["notifications"])
    again = both.cancel(staff.sales.id, oid, FIRST, ASKED)
    assert once and len(again["tables"]["notifications"]) == 2 * once


def test_no_linked_drawing(both: WriteSides, staff: Any) -> None:
    """이어진 도면이 없는 제품이면 도면은 그대로고 생산 화면 신호도 없다."""
    oid = confirmed_order()
    change_document(oid, lambda sd: [sheet.pop("product_index") for sheet in sd["drawing_wizard"]["sheets"]])
    seen = both.cancel(staff.sales.id, oid, SECOND, ASKED)
    assert status(seen) == 200 and not steps(seen, "emit_production_drawing_changed")
    assert steps(seen, "invalidate_order_dashboard_families")


def test_nameless_user(both: WriteSides) -> None:
    """이름이 빈 사람은 로그인 이름으로 적는다."""
    who = make_user("", team="SALES")
    seen = both.cancel(who.id, confirmed_order(), SECOND, ASKED)
    assert {line["created_by_name"] for line in seen["tables"]["notifications"]} == {who.username}


@pytest.mark.parametrize("value", ["1", "0", None])
def test_inline_edit_switch(both: WriteSides, staff: Any, monkeypatch: Any, value: str | None) -> None:
    """화면에서 바로 고치기를 켜든 끄든 같다."""
    if value is None:
        monkeypatch.delenv("FOMS_INLINE_EDIT_ENABLED", raising=False)
    else:
        monkeypatch.setenv("FOMS_INLINE_EDIT_ENABLED", value)
    assert status(both.cancel(staff.sales.id, confirmed_order(), SECOND, ASKED)) == 200


def test_commit_fails(both: WriteSides, staff: Any) -> None:
    """커밋하다 넘어지면 되감고 500 이다."""
    oid = confirmed_order()
    before = sd_of(oid)
    both.fail_commit = True
    seen = both.cancel(staff.sales.id, oid, SECOND, ASKED)
    assert status(seen) == 500 and "rollback" in seen["trace"] and untouched(seen, before, oid)


@pytest.mark.parametrize("name", [
    "execute_order_mutation", "plan_after_confirm_cancel", "apply_partial_confirm", "normalize_item_workers",
    "sync_steps_in_drawing_write", "stop_excluded_sheets", "cancel_event_payload", "order_audit_context",
    "describe_order_action", "log_access", "apply_production_change_alert", "finalize_production_change_alert",
    "emit_production_drawing_changed", "invalidate_order_dashboard_families", "invalidate_badge_cache_for_user_ids",
    "enqueue_push_for_notification", "emit_erp_notification_to_users"])
@pytest.mark.parametrize("error", [SQLAlchemyError("DB 오류"), ValueError("그 밖의 오류")])
def test_something_breaks(both: WriteSides, staff: Any, name: str, error: Exception) -> None:
    """저장하다가 · 알리다가 · 비우다가 넘어질 때 남는 것과 답이 같다."""
    both.broken(name, error)
    oid = confirmed_order()
    before = sd_of(oid)
    put_mark(oid, key(oid, "s1"), "cut", "NEED", sheet_id="s1")
    seen = both.cancel(staff.sales.id, oid, SECOND, ASKED)
    if name in ("sync_steps_in_drawing_write", "stop_excluded_sheets", "log_access", "execute_order_mutation"):
        assert status(seen) == 500 and untouched(seen, before, oid)
    if name in ("apply_production_change_alert", "finalize_production_change_alert", "enqueue_push_for_notification"):
        assert status(seen) == 200 and "cancel" in row(seen, oid)["items"][1] and steps(seen, "log")


def test_event_of_someone_else_stays(both: WriteSides, staff: Any) -> None:
    """이미 있던 이벤트 줄은 건드리지 않는다."""
    oid = confirmed_order()
    db_session.add(OrderEvent(order_id=oid, event_type="CLAUDE_TEST", payload={"a": 1}, created_by_user_id=staff.other.id))
    db_session.commit()
    seen = both.cancel(staff.sales.id, oid, SECOND, ASKED)
    assert [line["event_type"] for line in seen["tables"]["order_events"]][:2] == ["CLAUDE_TEST", "ITEM_CANCELLED_AFTER_CONFIRM"]


def test_order_without_document(both: WriteSides, staff: Any) -> None:
    """주문 문서가 비어 있거나 글자뿐이면 옛것과 같은 답으로 거절하고 아무것도 남기지 않는다."""
    for empty in (None, "글"):
        oid = confirmed_order()
        change_order(oid, structured_data=empty)
        seen = both.cancel(staff.sales.id, oid, SECOND, ASKED)
        assert status(seen) == 400 and "commit" not in seen["trace"]
