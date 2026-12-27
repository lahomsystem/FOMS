"""도면 한 장 빼기를 옛 주소와 새 주소에 똑같이 시켜 견준다."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest
from sqlalchemy.exc import SQLAlchemyError

import foms.services.channel_client as channel_client
import foms.services.orders.order_mutation_policy as order_policy
from db import db_session
from models import DrawingWizardPending, OrderAttachment, OrderFreelancerLink
from tests.areas.drawing_confirm.order_write_sides import WriteSides, change_document, status, untouched
from tests.areas.drawing_confirm.revision_sides import CUSTOMER, order_with, row, steps
from tests.areas.drawing_fix.both_sides import NOW, change_order
from tests.support.drawing_fix_transfer_seed import key, make_user, sd_of
from tests.support.short_ids import short

REASON = "서랍장을 빼기로 함"


@pytest.fixture
def both(app: Any, monkeypatch: Any) -> WriteSides:
    """도면 빼기의 옛 쪽과 새 쪽을 견주는 도구."""
    return WriteSides(app, monkeypatch)


def _order(drawing: str | None = "TRANSFERRED", *, sheets: int = 3, **more: Any) -> int:
    """도면을 영업에 넘긴 주문."""
    return order_with(drawing, sheets=sheets, stage="DRAWING", **more)


def _ask(order_id: int, name: str = "s1", reason: Any = REASON) -> dict[str, Any]:
    """도면 하나를 빼 달라는 본문."""
    return {"key": key(order_id, name), "reason": reason}


def _attach(order_id: int, storage_key: str) -> int:
    """주문에 붙은 도면 첨부 한 줄."""
    line = OrderAttachment(order_id=order_id, filename="가짜도면.png", file_type="image", category="drawing",
                           storage_key=storage_key)
    db_session.add(line)
    db_session.commit()
    return line.id


def _pending(order_id: int, storage_key: Any) -> None:
    """둘째 시트의 대기 그림을 넣는다."""
    entry = {"key": storage_key, "filename": "s1.png", "at": "2026-11-25 10:00", "sheet_name": "시트1"}
    change_document(order_id, lambda sd: sd["drawing_wizard"].update(pending={"s1": entry, "s2": {"key": key(order_id, "s2-v2")}}))


@pytest.mark.parametrize("person", ["nobody", "sales", "other", "chief", "drawer", "admin", "viewer", "worker"])
def test_who_may_remove(both: WriteSides, staff: Any, person: str) -> None:
    """되고 안 되는 사람이 같고, 안 되는 사람은 아무것도 남기지 못한다."""
    oid = _order()
    before = sd_of(oid)
    staff.worker = make_user("김철수", team="PRODUCTION")
    who = None if person == "nobody" else getattr(staff, person).id
    seen = both.remove(who, oid, _ask(oid))
    expected = {"nobody": 401, "viewer": 403, "worker": 403}.get(person, 200)
    assert status(seen) == expected and untouched(seen, before, oid) is (expected != 200)


@pytest.mark.parametrize("mine", [True, False])
def test_freelancer(both: WriteSides, staff: Any, monkeypatch: Any, mine: bool) -> None:
    """프리랜서 영업은 자기 주문의 도면만 뺀다."""
    monkeypatch.setattr(order_policy, "_is_active_freelancer", lambda user, role: True)
    oid = _order()
    if mine:
        db_session.add(OrderFreelancerLink(order_id=oid, user_id=staff.other.id, relation="CREATOR"))
        db_session.commit()
    before = sd_of(oid)
    seen = both.remove(staff.other.id, oid, _ask(oid))
    assert status(seen) == (200 if mine else 403)
    assert mine or (seen["answer"][0][1]["code"] == "DRAWING_REMOVE_NOT_MY_ORDER" and untouched(seen, before, oid))


@pytest.mark.parametrize("drawing", ["TRANSFERRED", "RETURNED"])
@pytest.mark.parametrize("person", ["drawer", "sales"])
def test_what_is_saved(both: WriteSides, staff: Any, drawing: str, person: str) -> None:
    """뺀 도면 · 이력 · 시트 · 이벤트 · 기록 · 알림이 같다."""
    who, oid = getattr(staff, person), _order(drawing)
    seen = both.remove(who.id, oid, _ask(oid, reason=f"  {REASON} "))
    saved, kept = row(seen, oid), [key(oid, "s0"), key(oid, "s2")]
    assert seen["answer"][0][1]["data"]["remaining_keys"] == kept == [f["key"] for f in saved["drawing_current_files"]]
    assert saved["drawing_excluded_files"][0]["excluded_at"] == NOW.isoformat()
    line = saved["drawing_transfer_history"][-1]
    assert (line["action"], line["by_user_id"], line["at"], line["reason"]) == ("REMOVE", who.id, NOW.isoformat(), REASON)
    assert len(line["previous_current_files"]) == 3 and saved["drawing_status"] == drawing
    assert [s["id"] for s in saved["drawing_wizard"]["sheets"]] == ["s0", "s2"]
    assert (saved["drawing_wizard"]["updated_at"], saved["drawing_wizard"]["updated_by"]) == ("2026-11-28 03:00:00", who.id)
    assert seen["tables"]["order_events"][0]["created_by_user_id"] == who.id
    assert REASON in seen["tables"]["security_logs"][0]["message"] and CUSTOMER in seen["tables"]["notifications"][0]["message"]


def test_order_of_work(both: WriteSides, staff: Any) -> None:
    """저장하고 나서야 폰 알림 · 배지 · 실시간 알림 · 채널톡 · 화면 비우기가 이 차례로 나간다."""
    oid = _order()
    names = ("commit", "enqueue_push_for_notification", "invalidate_badge_cache_for_user_ids", "emit_erp_notification_to_users",
             "send_drawing_room_message", "invalidate_order_dashboard_families")
    seen = both.remove(staff.drawer.id, oid, _ask(oid))
    done = [step if isinstance(step, str) else step[0] for step in steps(seen, *names)]
    assert [n for i, n in enumerate(done) if n not in done[:i]] == list(names) and not steps(seen, "log")


@pytest.mark.parametrize("assignees", ["none", "self", "two", "strange"])
def test_who_is_told(both: WriteSides, staff: Any, assignees: str) -> None:
    """도면 담당이 있으면 담당에게(뺀 사람은 빼고), 없으면 도면팀에 알린다."""
    mate = make_user("홍길동", team="DRAWING")
    ids = {"none": [], "self": [staff.drawer.id], "two": [staff.drawer.id, mate.id, mate.id], "strange": ["글", None]}[assignees]
    oid = _order(extra={"assignments": {"drawing_assignee_user_ids": ids}})
    seen = both.remove(staff.drawer.id, oid, _ask(oid))
    first = seen["tables"]["notifications"][0]
    assert (first["target_user_id"], first["target_team"]) == ((mate.id, None) if assignees == "two" else (None, "DRAWING"))


@pytest.mark.parametrize("drawing", ["CONFIRMED", "WAITING", "PENDING", "", None])
def test_wrong_time(both: WriteSides, staff: Any, drawing: str | None) -> None:
    """확정했거나 아직 넘기지 않은 도면은 뺄 수 없다."""
    oid = _order(drawing)
    before = sd_of(oid)
    seen = both.remove(staff.drawer.id, oid, _ask(oid))
    assert status(seen) == 409 and untouched(seen, before, oid)


@pytest.mark.parametrize("name, reason, expected", [
    ("s1", "", 400), ("s1", "   ", 400), ("s1", None, 400), ("s1", 7, 200), ("s1", ["목록"], 200), ("s1", "가" * 900, 200),
    ("none", REASON, 404), ("", REASON, 400), ("", "", 400), ("none", "", 400)], ids=short)
def test_key_and_reason(both: WriteSides, staff: Any, name: str, reason: Any, expected: int) -> None:
    """어느 도면인지와 사유를 받는 규칙이 같다."""
    oid = _order()
    before = sd_of(oid)
    asked = _ask(oid, name, reason) if name else {"key": "  ", "reason": reason}
    seen = both.remove(staff.drawer.id, oid, asked)
    assert status(seen) == expected and untouched(seen, before, oid) is (expected != 200)


@pytest.mark.parametrize("body", [{}, {"key": None}, {"key": 3, "reason": "x"}, {"key": ["s1"], "reason": "x"}, [1], "글", 3, [], None])
def test_strange_body(both: WriteSides, staff: Any, body: Any) -> None:
    """본문이 이상할 때 답하거나 넘어지는 모습이 같다."""
    oid = _order()
    both.remove(staff.drawer.id, oid, body)
    both.remove(staff.drawer.id, oid, data="{깨진 글", content_type="application/json")
    both.remove(staff.drawer.id, oid)


def test_twice_and_last_one(both: WriteSides, staff: Any) -> None:
    """이미 뺀 도면은 없다고 하고, 마지막 한 장은 빼지 못한다."""
    oid = _order(sheets=2)
    seen = both.remove(staff.drawer.id, oid, _ask(oid), _ask(oid), _ask(oid, "s0"))
    assert [(a[0], a[1].get("code")) for a in seen["answer"]] == [
        (200, None), (404, "DRAWING_REMOVE_NOT_FOUND"), (409, "DRAWING_REMOVE_LAST_ONE")]
    assert len(seen["tables"]["order_events"]) == 1


@pytest.mark.parametrize("missing", [True, False])
def test_order_that_is_not_there(both: WriteSides, staff: Any, missing: bool) -> None:
    """없는 주문은 404 다. 지운 주문은 옛 주소가 하던 대로 답한다."""
    oid = _order(**({} if missing else {"status": "DELETED", "deleted_at": NOW}))
    before = sd_of(oid)
    seen = both.remove(staff.drawer.id, oid + 50 if missing else oid, _ask(oid))
    assert status(seen) == (404 if missing else 200)
    assert untouched(seen, before, oid) is missing


@pytest.mark.parametrize("version", ["0", "1", '"1"', ' "0" ', "99", "abc", "", "-1", "²"])
def test_page_version(both: WriteSides, staff: Any, version: str) -> None:
    """화면이 보던 판 번호가 다르면 409 이고, 숫자가 아니면 견주지 않는다."""
    oid = _order()
    before = sd_of(oid)
    seen = both.remove(staff.drawer.id, oid, _ask(oid), headers={"If-Match": version})
    if version == "99":
        assert status(seen) == 409 and untouched(seen, before, oid)


def test_same_key_again(both: WriteSides, staff: Any) -> None:
    """같은 열쇠로 다시 오면 한 번만 저장하고 알림도 다시 보내지 않는다. 내용이 다르면 거절한다."""
    oid = _order()
    head = {"headers": {"Idempotency-Key": " test-key-1 "}}
    once = both.remove(staff.drawer.id, oid, _ask(oid), **head)
    seen = both.remove(staff.drawer.id, oid, _ask(oid), _ask(oid, reason="다른 사유"), _ask(oid, "s0"), **head)
    assert status(once) == 200 and [a[0] for a in seen["answer"]] == [200, 409, 409]
    assert not steps(seen, "enqueue_push_for_notification") and len(seen["tables"]["order_events"]) == 1
    assert steps(seen, "send_drawing_room_message")[0][1][-1] == ""


@pytest.mark.parametrize("document", [None, [], {}, "글"])
def test_strange_document(both: WriteSides, staff: Any, document: Any) -> None:
    """문서가 비었거나 사전이 아니어도 답이 같다."""
    oid = _order()
    change_order(oid, structured_data=document)
    assert status(both.remove(staff.drawer.id, oid, _ask(oid))) == 409


@pytest.mark.parametrize("part, value", [
    ("drawing_wizard", None), ("drawing_wizard", []), ("drawing_wizard", {"sheets": "글", "pending": []}),
    ("drawing_wizard", {"sheets": [None, "s1", {"id": None}, {"id": "s1"}, {"id": "s1", "name": "또"}], "pending": {"s1": "글"}}),
    ("drawing_wizard", {"sheets": [{"id": "s9"}], "pending": {"s9": {"key": "x"}}}),
    ("drawing_excluded_files", None), ("drawing_excluded_files", [{"key": "예전"}]), ("drawing_excluded_files", {"a": 1}),
    ("drawing_transfer_history", None), ("drawing_transfer_history", {"a": 1}), ("drawing_transfer_history", 5),
    ("drawing_excluded_files", 5), ("parties", None)])
def test_strange_parts(both: WriteSides, staff: Any, part: str, value: Any) -> None:
    """문서의 한 칸이 비었거나 꼴이 달라도 저장하거나 넘어지는 모습이 같다."""
    oid = _order()
    change_document(oid, lambda sd: sd.update({part: value}))
    assert status(both.remove(staff.drawer.id, oid, _ask(oid))) == (500 if value == 5 else 200)


@pytest.mark.parametrize("line", [{"filename": " "}, {"filename": None}, {"sheet_id": None}, {"sheet_id": " s1 "}, {"sheet_id": 3}])
def test_strange_file_line(both: WriteSides, staff: Any, line: dict[str, Any]) -> None:
    """도면 줄에 이름이나 시트 번호가 없어도 같다."""
    oid = _order()
    change_document(oid, lambda sd: [sd["drawing_current_files"][1].update(line), sd["drawing_current_files"].extend([None, {}])])
    assert status(both.remove(staff.drawer.id, oid, _ask(oid))) == 200


@pytest.mark.parametrize("name", ["s1-v2", "s1", "", None, "바깥"])
@pytest.mark.parametrize("known", [None, "READY", "DELETE_PENDING", "DELETED"])
def test_pending_picture(both: WriteSides, staff: Any, name: str | None, known: str | None) -> None:
    """대기 그림은 삭제를 예약하되, 이력이 아직 가리키거나 이미 예약한 파일은 예약하지 않는다."""
    oid = _order()
    path = "orders/1/바깥.png" if name == "바깥" else key(oid, name) if name else name
    _pending(oid, path)
    if known and name == "s1-v2":
        db_session.add(DrawingWizardPending(order_id=oid, object_key=path, state=known, expires_at=NOW))
        db_session.commit()
    seen = both.remove(staff.drawer.id, oid, _ask(oid))
    booked = seen["tables"]["domain_side_effect_outbox"]
    assert [b["payload"]["object_key"] for b in booked] == ([path] if name == "s1-v2" and known in (None, "READY") else [])
    assert list(row(seen, oid)["drawing_wizard"]["pending"]) == ["s2"]


@pytest.mark.parametrize("kind", ["free", "used", "blank", "other", "gone", True, -1, "7", 0])
def test_attached_drawing(both: WriteSides, staff: Any, kind: Any) -> None:
    """시트에 붙은 첨부는 이 주문 것이고 이력이 가리키지 않을 때만 지우고 삭제를 예약한다."""
    oid, stranger = _order(), _order()
    owner = stranger if kind == "other" else oid
    path = {"used": key(oid, "s1"), "blank": ""}.get(kind, f"orders/{oid}/drawing/a.png")
    number = _attach(owner, path)
    mark = {"gone": number + 90}.get(kind, number) if isinstance(kind, str) and kind != "7" else kind
    change_document(oid, lambda sd: sd["drawing_wizard"]["sheets"][1].update(attachment_id=mark))
    seen = both.remove(staff.drawer.id, oid, _ask(oid))
    left = [line["id"] for line in seen["tables"]["order_attachments"]]
    assert left == ([] if kind in ("free", "blank") else [number])
    assert len(seen["tables"]["domain_side_effect_outbox"]) == (1 if kind == "free" else 0)


def test_two_sheets_with_one_number(both: WriteSides, staff: Any) -> None:
    """번호가 같은 시트가 둘이면 시트는 둘 다 지우고, 첨부는 뒤 시트 것만 지운다."""
    oid = _order()
    front, back = (_attach(oid, f"orders/{oid}/drawing/{name}.png") for name in ("앞", "뒤"))

    def twice(sd: dict[str, Any]) -> None:
        sheets = sd["drawing_wizard"]["sheets"]
        sheets[1]["attachment_id"] = front
        sheets.append({**sheets[1], "attachment_id": back})

    change_document(oid, twice)
    seen = both.remove(staff.drawer.id, oid, _ask(oid))
    assert [line["id"] for line in seen["tables"]["order_attachments"]] == [front]
    assert len(row(seen, oid)["drawing_wizard"]["sheets"]) == 2


@pytest.mark.parametrize("ready, room, mine", [
    (True, "11", ["22", " 11 ", None, "22"]), (True, "", ["22"]), (True, None, None), (False, "11", ["22"])])
def test_room_message(both: WriteSides, staff: Any, monkeypatch: Any, ready: bool, room: str | None, mine: Any) -> None:
    """운영에서만 도면방과 담당자 방에 같은 글을 보낸다."""
    both.everywhere("is_production", lambda: ready)
    both.everywhere("get_routing_group_id", lambda *_args: room)
    both.everywhere("resolve_manager_room", lambda *_args: SimpleNamespace(group_ids=mine))
    monkeypatch.setattr(channel_client, "is_configured", lambda: True)
    oid = _order()
    seen = both.remove(staff.drawer.id, oid, _ask(oid))
    sent = steps(seen, "send_group_message")
    assert [s[1][0] for s in sent] == ([g for g in (room, "22" if mine else None) if g] if ready else [])
    assert all(REASON in s[1][1] and CUSTOMER in s[1][1] and "이영희" in s[1][1] for s in sent)


@pytest.mark.parametrize("columns", [{"customer_name": "", "manager_name": None}, {"customer_name": " 홍길동 "}])
def test_names_in_message(both: WriteSides, columns: dict[str, Any]) -> None:
    """고객 이름이나 누른 사람 이름이 비어도 글이 같다."""
    oid, who = _order(), make_user("", team="DRAWING")
    change_order(oid, **columns)
    seen = both.remove(who.id, oid, _ask(oid))
    assert who.username in steps(seen, "send_drawing_room_message")[0][1][-1]


@pytest.mark.parametrize("value", ["1", "0", None])
def test_inline_edit_switch(both: WriteSides, staff: Any, monkeypatch: Any, value: str | None) -> None:
    """화면에서 바로 고치기를 켜든 끄든 같다."""
    if value is None:
        monkeypatch.delenv("FOMS_INLINE_EDIT_ENABLED", raising=False)
    else:
        monkeypatch.setenv("FOMS_INLINE_EDIT_ENABLED", value)
    oid = _order()
    assert status(both.remove(staff.drawer.id, oid, _ask(oid))) == 200


def test_commit_fails(both: WriteSides, staff: Any) -> None:
    """커밋하다 넘어지면 되감고 500 이다."""
    oid = _order()
    _pending(oid, key(oid, "s1-v2"))
    before = sd_of(oid)
    both.fail_commit = True
    seen = both.remove(staff.drawer.id, oid, _ask(oid))
    assert status(seen) == 500 and "rollback" in seen["trace"] and untouched(seen, before, oid)


@pytest.mark.parametrize("name", [
    "execute_order_mutation", "user_can_read_order", "history_referenced_keys", "apply_remove_one", "order_audit_context",
    "_enqueue_pending_export_delete", "describe_order_action", "log_access", "apply_drawing_file_removed_alert", "build_message",
    "finalize_drawing_file_removed_alert", "enqueue_push_for_notification", "invalidate_badge_cache_for_user_ids",
    "emit_erp_notification_to_users", "send_drawing_room_message", "is_production", "invalidate_order_dashboard_families"])
@pytest.mark.parametrize("error", [SQLAlchemyError("DB 오류"), ValueError("그 밖의 오류")])
def test_something_breaks(both: WriteSides, staff: Any, name: str, error: Exception) -> None:
    """저장하다가 · 알리다가 · 비우다가 넘어질 때 남는 것과 답이 같다."""
    both.broken(name, error)
    oid = _order()
    _pending(oid, key(oid, "s1-v2"))
    before = sd_of(oid)
    seen = both.remove(staff.drawer.id, oid, _ask(oid))
    if name in ("execute_order_mutation", "history_referenced_keys", "_enqueue_pending_export_delete", "log_access"):
        assert status(seen) == 500 and untouched(seen, before, oid)
    if name in ("apply_drawing_file_removed_alert", "finalize_drawing_file_removed_alert", "send_drawing_room_message",
                "enqueue_push_for_notification", "is_production"):
        assert status(seen) == 200 and len(row(seen, oid)["drawing_current_files"]) == 2 and steps(seen, "log")
        assert steps(seen, "invalidate_order_dashboard_families")
