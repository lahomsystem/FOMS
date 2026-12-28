"""도면 전달 취소를 옛 주소와 새 주소에 똑같이 시켜 견준다."""

from __future__ import annotations

from typing import Any

import pytest
from sqlalchemy.exc import SQLAlchemyError

from db import db_session
from foms.services.sales_commission.links import REL_CREATOR, REL_ORDERER
from models import Order, OrderFreelancerLink
from tests.areas.drawing_confirm.revision_sides import asked
from tests.areas.drawing_handoff.handoff_sides import (
    NOW,
    ONLY_NEW_LOGS,
    SENDS,
    HandoffSides,
    add_attachment,
    change_order,
    document_of,
    drawing_file,
    key,
    order_row,
    rewrite,
    row,
    sent_order,
    status,
    steps,
    untouched,
)
from tests.support.drawing_fix_transfer_seed import make_user, put_mark
from tests.support.freelancer_designate import designate

CONFIRMED = {"action": "CONFIRM_RECEIPT", "by_user_id": None, "at": "2026-11-19 00:00:00", "files": []}
ODD = [None, "글자", {}, {"action": ["TRANSFER"]}, {"action": None}, {"action": "모름"}]


def _removed(name: str, order_id: int = 0, **more: Any) -> dict[str, Any]:
    """도면 한 장을 뺐다는 이력."""
    return {"action": "REMOVE", "key": key(order_id, name), "at": "2026-11-21 00:00:00", **more}


def _reserved(seen: dict[str, Any]) -> list[str]:
    """지우기로 예약한 파일의 끝 이름."""
    return [step[1]["payload"]["object_key"].rsplit("/", 1)[-1] for step in steps(seen, "reserve")]


def _files(seen: dict[str, Any], order_id: int) -> list[str]:
    """취소하고 남은 도면의 이름."""
    return [file["sheet_id"] for file in row(seen, order_id)["drawing_current_files"]]


@pytest.mark.parametrize("person", ["nobody", "sales", "other", "chief", "drawer", "admin", "viewer"])
def test_who_may_cancel(both: HandoffSides, staff: Any, person: str) -> None:
    """관리자만 되고, 담당이 아닌 사람은 도면팀이어도 아무것도 남기지 못한다."""
    oid = sent_order()
    before, who = document_of(oid), None if person == "nobody" else getattr(staff, person).id
    seen = both.press("cancel", who, oid)
    assert status(seen) == {"nobody": 302, "admin": 200}.get(person, 403)
    assert untouched(seen, oid, before) is (person != "admin")


def test_assignee_may_cancel(both: HandoffSides, staff: Any) -> None:
    """이 주문의 도면 담당은 취소할 수 있다."""
    oid = sent_order()
    rewrite(oid, lambda sd: sd["assignments"].update(drawing_assignee_user_ids=[staff.drawer.id]))
    assert status(both.press("cancel", staff.drawer.id, oid)) == 200


def test_freelancer_may_not_cancel(both: HandoffSides, staff: Any) -> None:
    """프리랜서는 제 주문이어도 담당이 아니면 취소하지 못하고, 보낸 사람이면 취소한다."""
    designate(staff.other.id, "CLAUDE-TEST-프리랜서")
    for sender, expected in ((staff.drawer.id, 403), (staff.other.id, 200)):
        oid = sent_order(by=sender)
        db_session.add(OrderFreelancerLink(order_id=oid, user_id=staff.other.id, relation=REL_CREATOR))
        db_session.commit()
        assert status(both.press("cancel", staff.other.id, oid)) == expected


@pytest.mark.parametrize("last", ["mine", "text", "theirs"])
def test_last_sender_may_cancel(both: HandoffSides, staff: Any, last: str) -> None:
    """마지막으로 보낸 사람만 취소할 수 있다. 그 앞에 보낸 사람은 못 한다."""
    who = staff.drawer.id
    by = {"mine": who, "text": str(who), "theirs": staff.other.id}[last]
    first = {"action": "TRANSFER", "by_user_id": staff.other.id if last != "theirs" else who, "files": []}
    oid = sent_order(by=by, earlier=[first], later=ODD)
    assert status(both.press("cancel", who, oid)) == (403 if last == "theirs" else 200)
    assert not both.new_logs


@pytest.mark.parametrize("by", [None, "글자", [], {}, ""])
def test_unreadable_sender(both: HandoffSides, staff: Any, by: Any) -> None:
    """보낸 사람 번호를 못 읽으면 거절한다. 새 코드는 까닭을 기록에 남긴다."""
    oid = sent_order(by=by)
    before = document_of(oid)
    seen = both.press("cancel", staff.drawer.id, oid)
    assert status(seen) == 403 and untouched(seen, oid, before)
    assert both.new_logs == [ONLY_NEW_LOGS[0]]


@pytest.mark.parametrize("change", [{"status": "DELETED"}, {"deleted_at": NOW}, {"missing": True}])
def test_order_that_is_not_there(both: HandoffSides, staff: Any, change: dict[str, Any]) -> None:
    """없는 주문은 404 다. 지운 주문은 옛 코드도 가리지 않고 취소했다."""
    oid = sent_order()
    if "missing" in change:
        assert status(both.press("cancel", staff.admin.id, oid + 50)) == 404
        return
    change_order(oid, **change)
    assert status(both.press("cancel", staff.admin.id, oid)) == 200


def test_user_gone_after_login_check(both: HandoffSides, staff: Any) -> None:
    """주문을 잠근 뒤 사람을 찾지 못하면 401 이다."""
    both.everywhere("get_user_by_id", lambda _uid: None)
    oid = sent_order()
    before = document_of(oid)
    seen = both.press("cancel", staff.admin.id, oid)
    assert status(seen) == 401 and steps(seen, "lock_order_row") and untouched(seen, oid, before)


@pytest.mark.parametrize("final", [None, {"final_upload": True}, {"final_upload": True, "hotfix": True}])
@pytest.mark.parametrize("drawing", ["PENDING", "TRANSFERRED", "CONFIRMED", "RETURNED", "", None])
def test_drawing_status(both: HandoffSides, staff: Any, drawing: str | None, final: Any) -> None:
    """보내고 확정을 기다릴 때와, 확정한 뒤 올린 최종 도면만 취소할 수 있다."""
    oid = sent_order(drawing=drawing, earlier=[CONFIRMED], more=final)
    before = document_of(oid)
    seen = both.press("cancel", staff.admin.id, oid)
    may = drawing == "TRANSFERRED" or (drawing == "CONFIRMED" and final == {"final_upload": True})
    assert status(seen) == (200 if may else 400)
    assert may or untouched(seen, oid, before)


@pytest.mark.parametrize("stage", ["RECEIVED", "MEASURE", "DRAWING", "CONFIRM", "PRODUCTION", "CONSTRUCTION", "CS", "COMPLETED"])
def test_stage(both: HandoffSides, staff: Any, stage: str) -> None:
    """생산 · 시공 단계일 때만 열려 있는 생산 화면의 도면을 바꾼다."""
    seen = both.press("cancel", staff.admin.id, sent_order(stage))
    assert status(seen) == 200
    assert bool(steps(seen, "emit_production_drawing_changed")) is (stage in ("PRODUCTION", "CONSTRUCTION"))


def test_final_drawing_with_odd_rows_after_it(both: HandoffSides, staff: Any) -> None:
    """최종 도면을 올린 뒤에 이상한 줄이 붙어 있어도 최종 도면으로 보고 취소한다."""
    oid = sent_order(drawing="CONFIRMED", earlier=[CONFIRMED], later=[None, "글자"], more={"final_upload": True})
    assert status(both.press("cancel", staff.admin.id, oid)) == 200


@pytest.mark.parametrize("current", [None, []])
@pytest.mark.parametrize("before", [True, False])
def test_no_current_drawing(both: HandoffSides, staff: Any, before: bool, current: Any) -> None:
    """지금 도면 자리가 비어 있어도 취소하고, 보내기 전 도면을 적어 둔 것이 있으면 그것으로 돌아간다."""
    oid = sent_order(before=before)
    rewrite(oid, lambda sd: sd.update(drawing_current_files=current))
    seen = both.press("cancel", staff.admin.id, oid)
    assert status(seen) == 200 and _files(seen, oid) == (["s0", "s1"] if before else [])


def test_what_is_left(both: HandoffSides, staff: Any) -> None:
    """도면 칸 · 판 번호 · 이벤트 · 기록 · 예약 · 알림이 남고, 바깥으로는 저장한 뒤에만 나간다."""
    oid = sent_order("PRODUCTION")
    version = db_session.get(Order, oid).mutation_version
    seen = both.press("cancel", staff.admin.id, oid)
    document, tables = row(seen, oid), seen["tables"]
    assert document["drawing_status"] == "PENDING" and document["drawing_transferred"] is False
    assert document["last_drawing_transfer"] is None and document["drawing_transfer_history"] == []
    assert _files(seen, oid) == ["s0", "s1"] and _reserved(seen) == ["s2.png", "s2.png"]
    assert [line["storage_key"] for line in tables["order_attachments"]] == [key(oid, "s0")]
    assert order_row(seen, oid)["mutation_version"] == (version or 0) + 1
    assert tables["order_events"][0]["payload"]["restore_status"] == "PENDING"
    assert len(tables["security_logs"]) == len(tables["notifications"]) == 1
    assert "신규 업로드 파일 1개 회수" in seen["answer"][0][1]["message"]
    assert steps(seen, "reserve")[0][1]["available_at"].startswith("2026-12-05T03:00:00")
    names = [step if isinstance(step, str) else step[0] for step in seen["trace"]]
    assert names.count("commit") == 1
    assert names.index("commit") < min(names.index(name) for name in SENDS if name in names)


def test_send_the_same_thing_twice(both: HandoffSides, staff: Any) -> None:
    """같은 열쇠와 어긋난 판 번호를 달아도 보지 않는다. 두 번째는 보낸 것이 없어 거절된다."""
    oid = sent_order()
    seen = both.press("cancel", staff.admin.id, oid, {}, {}, headers={"Idempotency-Key": "same", "If-Match": '"999"'})
    assert [answer[0] for answer in seen["answer"]] == [200, 400]


@pytest.mark.parametrize("version", [0, 7])
def test_version(both: HandoffSides, staff: Any, version: int) -> None:
    """거둬들일 파일이 없어도 판 번호는 하나 오른다."""
    oid = sent_order(more={"files": []}, mutation_version=version)
    seen = both.press("cancel", staff.admin.id, oid)
    assert order_row(seen, oid)["mutation_version"] == version + 1
    assert not _reserved(seen) and not seen["tables"]["order_events"]


@pytest.mark.parametrize("final", [False, True])
@pytest.mark.parametrize(("earlier", "expected"), [
    ([], "PENDING"), ([asked()], "RETURNED"), ([CONFIRMED], "CONFIRMED"), ([{"action": "TRANSFER", "files": []}], "TRANSFERRED"),
    ([{"action": "TRANSFER", "files": []}, asked()], "RETURNED"), ([asked(), {"action": "TRANSFER", "files": []}], "TRANSFERRED"),
    ([asked(), CONFIRMED], "CONFIRMED"), ([{"action": "TRANSFER", "files": []}, CONFIRMED, *ODD], "CONFIRMED"),
    ([{"action": "TRANSFER", "note": "처음"}, {"action": "TRANSFER", "note": "다음"}, *ODD], "TRANSFERRED"),
    (ODD, "PENDING")])
def test_goes_back_to_the_state_before(both: HandoffSides, staff: Any, earlier: list[Any], expected: str, final: bool) -> None:
    """남은 이력의 마지막 일에 맞춰 도면 상태가 돌아간다. 최종 도면을 취소하면 확정 상태 그대로다."""
    more = {"drawing": "CONFIRMED", "more": {"final_upload": True}} if final else {}
    oid = sent_order(earlier=earlier, **more)
    seen = both.press("cancel", staff.admin.id, oid)
    document = row(seen, oid)
    assert document["drawing_status"] == ("CONFIRMED" if final else expected)
    left = [entry for entry in earlier if isinstance(entry, dict) and entry.get("action") == "TRANSFER"]
    assert document["last_drawing_transfer"] == (left[-1] if left and (final or expected == "TRANSFERRED") else None)
    assert bool(seen["tables"]["notifications"]) is not final


@pytest.mark.parametrize("before", [True, False])
@pytest.mark.parametrize("mode", ["APPEND", "append", "REPLACE", "replace", "", None])
def test_mode(both: HandoffSides, staff: Any, mode: str | None, before: bool) -> None:
    """보내기 전 도면을 적어 둔 것이 있으면 그대로, 없으면 더해 보낸 것만 뺀다."""
    oid = sent_order(mode=mode, before=before)
    seen = both.press("cancel", staff.admin.id, oid)
    assert _files(seen, oid) == ([] if not before and mode and mode.upper() == "REPLACE" else ["s0", "s1"])


@pytest.mark.parametrize("files", [
    None, [], ["글자", None], [{}], [{"key": None}, {"key": " "}], [{"key": " a "}], [{"key": 3}], "글자"])
@pytest.mark.parametrize("before", ["적지 않음", None, [], [{"key": "a"}, None], "글자"])
def test_odd_files(both: HandoffSides, staff: Any, files: Any, before: Any) -> None:
    """이름표가 비었거나 이상한 파일이 섞여 있어도 같다."""
    more = {"files": files, **({} if before == "적지 않음" else {"previous_current_files": before})}
    oid = sent_order(before=False, more=more)
    rewrite(oid, lambda sd: sd["drawing_current_files"].extend([None, "글자", {}, {"key": None}, {"key": " a "}]))
    both.press("cancel", staff.admin.id, oid)


@pytest.mark.parametrize("history", ["없음", None, [], ODD, [asked()], [asked(), CONFIRMED]])
@pytest.mark.parametrize("person", ["admin", "drawer"])
def test_history_without_transfer(both: HandoffSides, staff: Any, person: str, history: Any) -> None:
    """보낸 이력이 없거나 이력 자리가 비어 있어도 답과 남는 것이 같다."""
    oid = sent_order()

    def change(sd: dict[str, Any]) -> None:
        """이력을 바꿔 넣는다."""
        sd["drawing_transfer_history"] = history
        if history == "없음":
            del sd["drawing_transfer_history"]

    rewrite(oid, change)
    seen = both.press("cancel", getattr(staff, person).id, oid)
    assert status(seen) == (403 if person == "drawer" else 500 if history is None else 200)
    assert not both.new_logs


@pytest.mark.parametrize("document", [None, {}, {"drawing_status": "TRANSFERRED"}, {"drawing_status": "TRANSFERRED", "parties": None}])
def test_bare_document(both: HandoffSides, staff: Any, document: dict[str, Any]) -> None:
    """문서가 거의 비어 있어도 같다."""
    oid = sent_order()
    change_order(oid, structured_data=document)
    assert status(both.press("cancel", staff.admin.id, oid)) == (200 if document else 400)


@pytest.mark.parametrize(("gone", "earlier", "expected"), [
    (["s0"], [asked()], 200), (["s0", "s1"], [asked()], 409), (["s0", "s1"], [CONFIRMED], 409),
    (["s0", "s1"], [{"action": "TRANSFER", "files": []}], 409), (["s0", "s1"], [], 200)])
def test_removed_drawing_stays_removed(both: HandoffSides, staff: Any, gone: list[str], earlier: list[Any], expected: int) -> None:
    """보낸 뒤에 뺀 도면은 되살리지 않고, 남는 도면이 없으면 거절한다. 처음 보낸 것이면 비워도 된다."""
    oid = sent_order(earlier=earlier)
    rewrite(oid, lambda sd: sd["drawing_transfer_history"].extend(_removed(name, oid) for name in gone))
    before = document_of(oid)
    seen = both.press("cancel", staff.admin.id, oid)
    assert status(seen) == expected
    if expected == 409:
        assert untouched(seen, oid, before) and "rollback" in seen["trace"]
    else:
        assert _files(seen, oid) == [name for name in ("s0", "s1") if name not in gone]


def test_nothing_before(both: HandoffSides, staff: Any) -> None:
    """보내기 전에도 도면이 없었으면 비운 채로 돌아간다."""
    oid = sent_order(earlier=[asked()], more={"previous_current_files": []})
    seen = both.press("cancel", staff.admin.id, oid)
    assert status(seen) == 200 and _files(seen, oid) == []


@pytest.mark.parametrize("user", ["before", "history", "pending", "versions", "other_row", "other_order", "thumb"])
def test_file_still_in_use(both: HandoffSides, staff: Any, user: str) -> None:
    """새로 올린 파일을 아직 쓰는 곳이 있으면 파일을 남기고, 도면과 이력이 쓰면 첨부 줄도 남긴다."""
    oid = sent_order(earlier=[{"action": "TRANSFER", "files": [{"key": "x"}]}])
    new = drawing_file(oid, "s2")
    changes = {
        "before": lambda sd: sd["drawing_transfer_history"][-1]["previous_current_files"].append(new),
        "history": lambda sd: sd["drawing_transfer_history"][0]["files"].append(new),
        "pending": lambda sd: sd["drawing_wizard"].update(pending={"s2": new}),
        "versions": lambda sd: sd["drawing_wizard"].update(versions=[new]),
    }
    if user in changes:
        rewrite(oid, changes[user])
    elif user == "thumb":
        add_attachment(oid, "s9", thumb=f"orders/{oid}/drawing/thumb/s2.png")
    else:
        add_attachment(sent_order(attach=False) if user == "other_order" else oid, "s2", of=oid)
    seen = both.press("cancel", staff.admin.id, oid)
    kept = [line["storage_key"] for line in seen["tables"]["order_attachments"] if line["order_id"] == oid]
    assert (key(oid, "s2") in kept) is (user in ("before", "history"))


def test_foreign_file(both: HandoffSides, staff: Any) -> None:
    """다른 주문의 파일은 이력에 적혀 있어도 지우지 않는다."""
    other = sent_order()
    oid = sent_order(more={"files": [drawing_file(other, "s2")]})
    seen = both.press("cancel", staff.admin.id, oid)
    assert _reserved(seen) == [] and "0개 회수" in seen["answer"][0][1]["message"]


def test_file_outside_the_drawing_folders(both: HandoffSides, staff: Any) -> None:
    """도면 폴더 밖에 있는 이 주문의 파일은 새로 보낸 것이라도 지우지 않는다."""
    oid = sent_order()
    outside = {"key": f"orders/{oid}/measurement/s8.png", "filename": "s8.png"}
    rewrite(oid, lambda sd: sd["drawing_transfer_history"][-1]["files"].append(outside))
    assert _reserved(both.press("cancel", staff.admin.id, oid)) == ["s2.png", "s2.png"]


def test_many_files(both: HandoffSides, staff: Any) -> None:
    """여러 장을 거둬들이면 이름 차례로 예약한다."""
    oid = sent_order(attach=False)
    names = ["s9", "s2", "s5"]
    rewrite(oid, lambda sd: sd["drawing_transfer_history"][-1].update(files=[drawing_file(oid, name) for name in names]))
    for name in names[:2]:
        add_attachment(oid, name)
    seen = both.press("cancel", staff.admin.id, oid)
    assert _reserved(seen) == ["s2.png", "s5.png", "s9.png"] and "3개 회수" in seen["answer"][0][1]["message"]


def test_production_steps_follow(both: HandoffSides, staff: Any) -> None:
    """생산 단계에서는 돌아간 도면에 맞춰 공정 칸도 바뀐다."""
    oid = sent_order("PRODUCTION")
    for name in ("s0", "s1"):
        put_mark(oid, key(oid, name), "cut", "DONE", name="김철수", sheet_id=name)
    seen = both.press("cancel", staff.admin.id, oid)
    event = next(line for line in seen["tables"]["order_events"] if line["event_type"] == "PRODUCTION_STEP_CHECKED")
    assert (event["payload"]["trigger"], event["created_by_user_id"]) == ("drawing_transfer_cancel", staff.admin.id)
    assert row(seen, oid)["production"]["steps"][0]["done"] is True


@pytest.mark.parametrize("manager", ["홍길동", "홍길동, 김철수", "없는 사람", "양산 홍길동", "", None])
@pytest.mark.parametrize("customer", ["CLAUDE-TEST-고객", " ", None])
def test_who_hears(both: HandoffSides, staff: Any, manager: str | None, customer: str | None) -> None:
    """담당 이름과 고객 이름마다 받는 사람과 알림 글이 같다."""
    oid = sent_order()
    parties = {"customer": {"name": customer} if customer is not None else None, "manager": {"name": manager}}
    rewrite(oid, lambda sd: sd.update(parties=parties))
    seen = both.press("cancel", staff.admin.id, oid)
    notice = seen["tables"]["notifications"][0]
    assert ("(CLAUDE-TEST-고객)" in notice["message"]) is bool((customer or "").strip())
    assert steps(seen, "emit_erp_notification_to_users")[0][1][1]["message"] == notice["message"]


def test_partner_order_goes_to_cs(both: HandoffSides, staff: Any) -> None:
    """협력사 주문은 CS 팀에 알린다."""
    make_user("이영희", team="CS")
    oid = sent_order()
    rewrite(oid, lambda sd: sd.update(source="PARTNER"))
    assert both.press("cancel", staff.admin.id, oid)["tables"]["notifications"][0]["target_team"] == "CS"


@pytest.mark.parametrize("relation", [REL_ORDERER, REL_CREATOR])
def test_linked_freelancer_hears(both: HandoffSides, staff: Any, relation: str) -> None:
    """주문에 이어진 프리랜서도 같은 알림을 받는다."""
    designate(staff.other.id, "CLAUDE-TEST-프리랜서")
    oid = sent_order()
    rewrite(oid, lambda sd: sd["parties"].update(
        manager={"name": "없는 사람"}, **({"orderer": {"name": "CLAUDE-TEST-프리랜서"}} if relation == REL_ORDERER else {})))
    if relation == REL_CREATOR:
        db_session.add(OrderFreelancerLink(order_id=oid, user_id=staff.other.id, relation=relation))
    db_session.commit()
    seen = both.press("cancel", staff.admin.id, oid)
    assert staff.other.id in steps(seen, "emit_erp_notification_to_users")[0][1][0]


def test_commit_fails(both: HandoffSides, staff: Any) -> None:
    """커밋하다 넘어지면 되감고 500 이며 바깥으로 아무것도 보내지 않는다."""
    both.fail_commit = True
    oid = sent_order("PRODUCTION")
    before = document_of(oid)
    seen = both.press("cancel", staff.admin.id, oid)
    assert status(seen) == 500 and "rollback" in seen["trace"]
    assert row(seen, oid) == before and not steps(seen, *SENDS)


@pytest.mark.parametrize("name", [
    "lock_order_row", "get_user_by_id", "sync_steps_in_drawing_write", "split_deletable_keys", "log_access", "enqueue_side_effect",
    "order_manager_label", "drawing_notice_target", "fan_out_new_notification", "is_drawing_hotfix_stage",
    "emit_production_drawing_changed", "invalidate_dashboard_families", "invalidate_after_drawing_transfer",
    "enqueue_push_for_notification", "resolve_notification_recipient_user_ids", "invalidate_badge_cache_for_user_ids",
    "emit_erp_notification_to_users"])
@pytest.mark.parametrize("error", [SQLAlchemyError("DB 오류"), ValueError("그 밖의 오류")])
def test_something_breaks(both: HandoffSides, staff: Any, name: str, error: Exception) -> None:
    """잠그다가 · 저장하다가 · 알리다가 넘어질 때 남는 것과 답이 같다."""
    both.broken(name, error)
    both.press("cancel", staff.admin.id, sent_order("PRODUCTION"))


def test_cancel_survives_broken_notice(both: HandoffSides, staff: Any) -> None:
    """알림 줄을 못 만들어도 취소는 저장하고, 폰 알림은 보내지 않는다."""
    both.broken("fan_out_new_notification", ValueError("받을 사람을 못 찾음"))
    oid = sent_order()
    seen = both.press("cancel", staff.admin.id, oid)
    assert status(seen) == 200 and row(seen, oid)["drawing_status"] == "PENDING"
    assert steps(seen, "log") and not steps(seen, *SENDS)


def test_no_db(both: HandoffSides, staff: Any) -> None:
    """DB 를 열지 못하면 되감을 것 없이 500 이다."""
    both.broken("get_db", ValueError("DB 를 못 엶"))
    seen = both.press("cancel", staff.admin.id, sent_order())
    assert status(seen) == 500 and "rollback" not in seen["trace"]
