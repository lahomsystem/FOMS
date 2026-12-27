"""승인 한 번을 나눈 새 코드가 옛 코드와 같은 답 · 같은 줄 · 같은 SQL 차례를 내는지 나란히 돌려 본다."""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

import pytest
from flask import Flask, g, session
from sqlalchemy.orm import Session

from db import db_session
from foms.api import quest as old
from foms.areas.order_quest.routes import api as new_api
from foms.areas.order_quest.service import approve_steps as new_steps
from models import Notification, User
from tests.areas.order_quest.conftest import Desk, plain
from tests.support.confirm_seed import confirmed_drawing_sd
from tests.support.new_names import find
from tests.support.quest_seed import confirm_quest_completed, confirm_quest_open

Both = Callable[[Callable[[Desk], Any]], tuple[Any, dict[str, list[str]]]]
OVERRIDE = {"admin_override": True, "admin_override_reason": "급한 납기", "override_reason": "급한 납기"}
SIGNED = {"approved": True, "approved_by": 1, "approved_by_name": "앞사람", "approved_at": "2026-01-01T00:00:00"}


def team_quest(stage: str, *teams: str, signed: tuple[str, ...] = (), **changed: Any) -> dict[str, Any]:
    return {"stage": stage, "title": stage, "status": "OPEN", "approval_mode": "team", "required_approvals": list(teams),
            "team_approvals": {team: dict(SIGNED) for team in signed}, **changed}


def without_final(**changed: Any) -> dict[str, Any]:
    """확정은 됐는데 최종 도면을 아직 안 올린 도면 자료."""
    doc = confirmed_drawing_sd(**changed)
    doc["drawing_transfer_history"] = [line for line in doc["drawing_transfer_history"] if not line.get("final_upload")]
    return doc


def test_missing_order_and_user(both: Both) -> None:
    def story(desk: Desk) -> Any:
        return [desk.press(1, desk.user("a")), desk.press(desk.order("RECEIVED"), None)]

    (no_order, no_user), _ = both(story)
    assert no_order == ({"success": False, "message": "주문을 찾을 수 없습니다."}, 404)
    assert no_user == ({"success": False, "message": "사용자를 찾을 수 없습니다."}, 401)


@pytest.mark.parametrize("rollback_fails", [False, True])
def test_crash_is_answered_with_500(both: Both, caplog: pytest.LogCaptureFixture, rollback_fails: bool) -> None:
    def story(desk: Desk) -> Any:
        actor, order = desk.user("a"), desk.order("RECEIVED")
        caplog.clear()
        with pytest.MonkeyPatch.context() as patch, caplog.at_level(logging.ERROR):
            if rollback_fails:
                patch.setattr(Session, "rollback", lambda _db: 1 / 0)
            answer = desk.press(order, actor, {"team": 5})
        return answer, [record.getMessage() for record in caplog.records]

    ((body, status), logged), _ = both(story)
    assert status == 500 and body == {"success": False, "message": "'int' object has no attribute 'strip'"}
    assert ["quest rollback" in line for line in logged] == ([True, False] if rollback_fails else [False])


def test_order_that_cannot_be_approved(both: Both) -> None:
    def story(desk: Desk) -> Any:
        actor = desk.user("a", role="ADMIN")
        draft = desk.order("RECEIVED", team_quest("RECEIVED", "CS"), columns={"status": "DRAFT"})
        return [desk.press(draft, actor), desk.press(desk.order(None), actor), desk.press(desk.order("없는단계"), actor)]

    (draft, no_stage, no_template), rows = both(story)
    assert draft[1] == 409 and no_stage == ({"success": False, "message": "현재 단계가 없습니다."}, 400)
    assert no_template == ({"success": False, "message": "Quest 템플릿을 찾을 수 없습니다."}, 400)
    assert "security_logs" not in rows and "order_events" not in rows


def test_admin_override_refused(both: Both) -> None:
    def story(desk: Desk) -> Any:
        staff, admin = desk.user("a"), desk.user("b", role="ADMIN")
        order = desk.order("DRAWING", team_quest("DRAWING", "DRAWING"))
        return [desk.press(order, staff, OVERRIDE), desk.press(order, admin, {"admin_override": True}),
                desk.press(order, admin, {"admin_override": {"on": 1}}), desk.press(order, admin),
                desk.press(desk.order("RECEIVED", columns={"status": "DRAFT"}), staff, OVERRIDE)]

    answers, rows = both(story)
    assert [(body["code"], status) for body, status in answers] == [
        ("ADMIN_ONLY", 403), ("REASON_REQUIRED", 422), ("ADMIN_OVERRIDE_SHAPE", 400), ("COMMAND_REQUIRED", 409), ("ADMIN_ONLY", 403)]
    assert len(rows["security_logs"]) == 4


def test_admin_override_on_drawing_stage(both: Both) -> None:
    """도면 단계는 관리자가 뚫어도 뒤 전이가 거절한다. 승인이 덜 모이면 뚫은 기록만 남는다."""
    def story(desk: Desk) -> Any:
        admin = desk.user("a", team="DRAWING", role="ADMIN")
        full = desk.order("DRAWING", team_quest("DRAWING", "DRAWING"))
        half = desk.order("DRAWING", team_quest("DRAWING", "DRAWING", "CS"))
        return [desk.press(full, admin, OVERRIDE), desk.press(half, admin, OVERRIDE)]

    (full, half), rows = both(story)
    assert full[1] == 409 and full[0]["code"] and half[1] == 200 and half[0]["missing_teams"] == ["CS"]
    assert sum("ADMIN_OVERRIDE" in line for line in rows["order_events"]) == 1


def test_not_allowed(both: Both) -> None:
    def story(desk: Desk) -> Any:
        maker, admin = desk.user("a", team="PRODUCTION"), desk.user("b", role="ADMIN")
        order = desk.order("RECEIVED", team_quest("RECEIVED", "CS"))
        site = desk.order("CONSTRUCTION", team_quest("CONSTRUCTION", "CONSTRUCTION"))
        urgent = {"emergency_override": True}
        return [desk.press(order, maker), desk.press(site, maker), desk.press(order, admin, urgent),
                desk.press(order, maker, {**urgent, "override_reason": "급함"})]

    answers, rows = both(story)
    assert [status for _, status in answers][:2] == [403, 403] and all(status in (400, 403, 422) for _, status in answers)
    assert "order_events" not in rows


def test_emergency_override_with_reason(both: Both) -> None:
    def story(desk: Desk) -> Any:
        admin = desk.user("a", team=None, role="ADMIN")
        urgent = {"emergency_override": True, "override_reason": " 급함 ", "team": "SALES"}
        teams = desk.order("RECEIVED", team_quest("RECEIVED", "CS", "SALES"))
        person = desk.order("MEASURE", confirm_quest_open(stage="MEASURE"))
        manager, held = desk.user("b", role="MANAGER"), desk.order("RECEIVED", team_quest("RECEIVED", "CS"))
        return [desk.press(teams, admin, urgent), desk.press(person, admin, urgent), desk.press(held, manager, urgent)]

    (teams, person, held), rows = both(story)
    assert held[1] == 200 and "SALES" in held[0]["quest"]["team_approvals"] and held[0]["missing_teams"] == ["CS"]
    assert teams[1] == person[1] == 200 and teams[0]["missing_teams"] == ["CS"] and person[0]["auto_transitioned"] is True
    assert sum("'override_reason': '급함'" in line for line in rows["order_events"]) >= 2


def test_no_team_to_sign_for(both: Both) -> None:
    def story(desk: Desk) -> Any:
        return desk.press(desk.order("RECEIVED", team_quest("RECEIVED", "CS", signed=("CS",))), desk.user("a", team=None, role="ADMIN"))

    answer, rows = both(story)
    assert answer == ({"success": False, "message": "팀이 지정되지 않았습니다."}, 400) and "security_logs" not in rows


def test_one_of_two_teams_then_the_last(both: Both) -> None:
    def story(desk: Desk) -> Any:
        first, last = desk.user("a"), desk.user("b", team="SALES")
        order = desk.order("RECEIVED", team_quest("RECEIVED", "CS", "SALES"))
        answers = [desk.press(order, first), desk.press(order, first), desk.press(order, last)]
        return [*answers, desk.saved(order).erp_stage_code, desk.press(order, last), desk.press(order, last, {"team": "SALES"})]

    (half, again, done, stage, late, late_with_team), _ = both(story)
    assert half[0]["all_approved"] is False and half[0]["missing_team_labels"] and half[0]["next_stage"] is None
    assert again[1] == 200 and done[0]["auto_transitioned"] is True and done[0]["next_stage"] == "실측" and stage == "MEASURE"
    # 다음 단계의 할 일이 이미 있으면, 그 단계도 승인할 수 있는 사람이 또 누른 것은 다음 단계의 승인이 된다
    assert late[1] == 200 and late[0]["next_stage"] == "도면"
    assert late_with_team[1] == 409 and late_with_team[0]["code"] == "COMMAND_REQUIRED"


def test_late_answer_after_stage_moved(both: Both) -> None:
    def story(desk: Desk) -> Any:
        actor = desk.user("a", role="ADMIN")
        order = desk.order("MEASURE", team_quest("RECEIVED", "CS", signed=("CS",), status="COMPLETED"))
        return desk.press(order, actor), desk.press(order, actor, {"team": "CS"})

    (late, named), _ = both(story)
    assert late[1] == 409 and late[0]["code"] == "ALREADY_TRANSITIONED" and "실측 단계로" in late[0]["message"]
    assert named[1] == 200


def test_quest_made_when_missing(both: Both) -> None:
    def story(desk: Desk) -> Any:
        actor = desk.user("a")
        order = desk.order("RECEIVED")
        bare = desk.order("RECEIVED", quests=None)
        return desk.press(order, actor), desk.press(bare, actor), len(desk.saved(bare).structured_data["quests"])

    (made, bare, count), _ = both(story)
    assert made[1] == bare[1] == 200 and made[0]["auto_transitioned"] is True and count >= 1


def test_stage_that_does_not_advance(both: Both) -> None:
    def story(desk: Desk) -> Any:
        actor, order = desk.user("a", team="PRODUCTION"), desk.order("PRODUCTION", team_quest("PRODUCTION", "PRODUCTION"))
        return [desk.press(order, actor), desk.press(order, actor)]

    (done, again), _ = both(story)
    assert done[0]["all_approved"] is True and done[0]["auto_transitioned"] is False and done[0]["next_stage"] == "시공"
    assert again[1] == 200 and again[0]["retransitioned"] is False


@pytest.mark.parametrize("columns, logged", [({}, 0), ({"is_regional": True}, 1), ({"is_regional": True, "measurement_completed": True}, 0)])
def test_measure_done_is_switched_on(both: Both, columns: dict[str, Any], logged: int) -> None:
    def story(desk: Desk) -> Any:
        sales = desk.user("a", team="SALES")
        order = desk.order("MEASURE", confirm_quest_open(stage="MEASURE"), sales=sales, columns=columns)
        return desk.press(order, sales), desk.saved(order).measurement_completed

    ((body, status), measured), rows = both(story)
    assert status == 200 and body["next_stage"] == "도면" and bool(measured) is bool(columns)
    assert sum("ORDER_CHECKLIST_UPDATED" in line for line in rows["security_logs"]) == logged


def test_finished_quest_sends_the_order_on_again(both: Both) -> None:
    def story(desk: Desk) -> Any:
        actor = desk.user("a")
        done = team_quest("RECEIVED", "CS", signed=("CS",), status="completed")
        order, other = desk.order("RECEIVED", done), desk.order("RECEIVED", done)
        return [desk.press(order, actor, key="k"), desk.press(other, actor, {"team": "CS"}, key="k"), desk.saved(other).erp_stage_code]

    (again, clash, stage), rows = both(story)
    assert again[0]["retransitioned"] is True and again[0]["auto_transitioned"] is True and again[0]["next_stage"] == "실측"
    assert "completion_blocked" not in again[0]
    assert clash[1] == 409 and clash[0]["code"] and stage == "RECEIVED"
    assert sum("재전이" in line for line in rows["security_logs"]) == 2


@pytest.mark.parametrize("in_header", [True, False])
def test_same_key_twice(both: Both, in_header: bool) -> None:
    def story(desk: Desk) -> Any:
        actor, key = desk.user("a"), "k" if in_header else None
        body = {"team": "CS"} if in_header else {"team": "CS", "idempotency_key": "k"}
        order, other = desk.order("RECEIVED", team_quest("RECEIVED", "CS")), desk.order("RECEIVED", team_quest("RECEIVED", "CS"))
        first = desk.press(order, actor, body, key)
        # 단계만 되돌아온 주문에 같은 열쇠가 또 오면 앞의 결과를 다시 쓴다
        saved = desk.saved(order)
        saved.structured_data = {**saved.structured_data, "workflow": {**saved.structured_data["workflow"], "stage": "RECEIVED"}}
        saved.erp_stage_code = "RECEIVED"
        db_session.commit()
        return [first, desk.press(order, actor, body, key), desk.press(other, actor, body, key),
                desk.press(other, actor, {**body, "memo": 1}, key), desk.saved(other).erp_stage_code]

    (first, replayed, other, clash, stage), rows = both(story)
    assert first[0]["auto_transitioned"] is True and replayed[1] == 200 and replayed[0]["auto_transitioned"] is False
    # 본문까지 같으면 다른 주문이라도 되풀이로 보고 단계를 옮기지 않는다. 본문이 다르면 거절한다
    assert other[1] == 200 and other[0]["auto_transitioned"] is False and clash[1] == 409 and stage == "RECEIVED"
    assert len(rows["order_mutation_receipts"]) == 1


def test_confirm_stage_drawing_gates(both: Both) -> None:
    def story(desk: Desk) -> Any:
        sales, admin, drafter = desk.user("a", team="SALES"), desk.user("b", role="ADMIN"), desk.user("c", team="DRAWING")
        papers = [without_final(drawing_status="TRANSFERRED"), without_final(), confirmed_drawing_sd()]
        answers = []
        for paper in papers:
            for actor, body in ((sales, {}), (drafter, {}), (admin, {}), (admin, OVERRIDE)):
                doc = {**paper, "assignments": {"sales_assignee_user_ids": [sales.id], "drawing_assignee_user_ids": [drafter.id]}}
                answers.append(desk.press(desk.order("CONFIRM", confirm_quest_open(), **doc), actor, body))
        return answers

    answers, rows = both(story)
    assert [status for _, status in answers] == [409, 409, 409, 200, 403, 409, 409, 200, 403, 200, 200, 200]
    assert [body.get("code") for body, status in answers if status == 409] == ["DRAWING_STATUS"] * 3 + ["FINAL_DRAWING_PENDING"] * 2
    assert sum("DRAWING_HANDED_TO_PRODUCTION" in line for line in rows["notifications"]) >= 4
    assert sum("ADMIN_OVERRIDE" in line for line in rows["order_events"]) == 2


def test_unconfirmed_drawing_with_final_upload(both: Both) -> None:
    """최종 도면은 올렸는데 확정이 풀린 주문. 단계가 한글로 적혀 있어도 막고, 관리자가 뚫으면 전이까지 간다."""
    def story(desk: Desk) -> Any:
        admin, doc = desk.user("a", role="ADMIN"), confirmed_drawing_sd(drawing_status="TRANSFERRED")
        korean = desk.order("고객컨펌", confirm_quest_open(stage="고객컨펌"), columns={"erp_stage_code": "CONFIRM"}, **doc)
        return [desk.press(korean, admin), desk.press(desk.order("CONFIRM", confirm_quest_open(), **doc), admin, OVERRIDE)]

    (refused, passed), _rows = both(story)
    assert refused[1] == 409 and refused[0]["code"] == "DRAWING_STATUS"
    assert passed[1] == 200 and passed[0]["auto_transitioned"] is True


def test_address_reads_body_header_and_login(app: Flask, both: Both) -> None:
    """주소 함수가 본문 · 머리글 · 로그인한 사람을 읽어 넘기고, 받은 상태 번호를 그대로 내보낸다."""
    def story(desk: Desk) -> Any:
        actor = desk.user("a")
        order = desk.order("RECEIVED", team_quest("RECEIVED", "CS"))
        view = new_api.api_order_quest_approve if desk.is_new else old.api_order_quest_approve
        answers = []
        for number, sent in ((order, {"json": {"team": "CS"}}), (999_999, {"data": "글자"})):
            db_session.remove()
            with app.test_request_context(f"/api/orders/{number}/quest/approve", method="POST",
                                          headers={"Idempotency-Key": "key-840"}, **sent):
                session.update(user_id=actor.id, username=actor.username, role="STAFF")
                g.current_user = db_session.get(User, actor.id)
                response = app.make_response(view(number))
                answers.append((response.get_json(), response.status_code))
            db_session.commit()
        return answers

    (done, missing), rows = both(story)
    assert done[1] == 200 and done[0]["auto_transitioned"] is True and missing[1] == 404
    assert any("key-840" in line for lines in rows.values() for line in lines)


@pytest.mark.parametrize("stage_word, again", [("고객컨펌", False), ("CONFIRM", True)])
def test_finished_confirm_quest_with_override(both: Both, stage_word: str, again: bool) -> None:
    """단계가 영문이면 전이만 다시 걸고, 한글이면 승인부터 다시 적는다. 어느 쪽이든 관리자가 뚫은 기록이 남는다."""
    def story(desk: Desk) -> Any:
        sales, admin = desk.user("a", team="SALES"), desk.user("b", role="ADMIN")
        order = desk.order(stage_word, confirm_quest_completed(stage=stage_word), sales=sales,
                           columns={"erp_stage_code": "CONFIRM"}, **without_final())
        return [desk.press(order, admin, OVERRIDE), desk.saved(order).erp_stage_code, list(desk.handed)]

    (answer, stage, handed), rows = both(story)
    assert answer[0]["retransitioned"] is again
    assert answer[1] == 200 and stage == "PRODUCTION" and len(handed[0]) == 1
    assert sum("ADMIN_OVERRIDE" in line for line in rows["order_events"]) == 1


def test_cs_approval_completes_the_order(both: Both) -> None:
    def story(desk: Desk) -> Any:
        actor, sales = desk.user("a"), desk.user("b", team="SALES")
        order = desk.order("CS", team_quest("CS", "CS"))
        held = desk.order("CS", team_quest("CS", "CS"), workflow={"hold": {"active": True}})
        both_teams = desk.order("CS", team_quest("CS", "CS", "SALES"))
        clash = desk.order("CS", team_quest("CS", "CS"))
        return [desk.press(order, actor, key="k"), desk.saved(order).erp_stage_code, desk.press(held, actor),
                desk.press(both_teams, sales), desk.press(clash, actor, {"team": "CS"}, key="k"), desk.saved(clash).erp_stage_code]

    (done, stage, held, half, clash, clash_stage), rows = both(story)
    assert done[0]["auto_transitioned"] is True and done[0]["next_stage"] == "완료" and stage == "COMPLETED"
    assert held[0]["completion_blocked"]["code"] == "HOLD_ACTIVE" and held[0]["auto_transitioned"] is False
    assert half[0]["all_approved"] is False and half[0]["completion_blocked"] is None
    assert clash[1] == 409 and clash_stage == "CS"
    assert sum("CS_COMPLETED" in line for line in rows["order_events"]) >= 1


def test_finished_cs_quest_tries_again(both: Both) -> None:
    done = team_quest("CS", "CS", signed=("CS",), status="COMPLETED")

    def story(desk: Desk) -> Any:
        actor = desk.user("a")
        order = desk.order("CS", done)
        held = desk.order("CS", done, workflow={"hold": {"active": True}})
        clash = desk.order("CS", done)
        return [desk.press(order, actor, {"team": "CS"}, key="k"), desk.press(held, actor), desk.press(clash, actor, key="k"),
                list(desk.emptied)]

    (again, held, clash, emptied), _ = both(story)
    assert again[0]["auto_transitioned"] is True and again[0]["retransitioned"] is True and again[0]["next_stage"] == "완료"
    assert held[0]["completion_blocked"]["code"] == "HOLD_ACTIVE" and held[0]["next_stage"] is None
    assert clash[1] == 409 and emptied.count("모두") >= 2


def test_cs_approval_without_edit_right(both: Both) -> None:
    def story(desk: Desk) -> Any:
        return desk.press(desk.order("CS", team_quest("CS", "PRODUCTION")), desk.user("a", team="PRODUCTION"))

    (body, status), _ = both(story)
    assert status == 200 and body["completion_blocked"]["code"] == "NO_COMPLETE_PERMISSION"


@pytest.mark.parametrize("breaks", [False, True])
def test_handed_alert_after_commit(monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, breaks: bool) -> None:
    """저장 뒤 알림을 보낼 때 배지 캐시도 비우고, 보내다 깨져도 넘김을 막지 않는다."""
    emptied: list[Any] = []
    monkeypatch.setattr("foms.services.notifications.badge_cache.invalidate_badge_cache_for_user_ids", emptied.append)
    monkeypatch.setattr(old, "invalidate_badge_cache_for_user_ids", emptied.append)

    def send(_db: Any, rows: list[Any], *, invalidate_badges: Callable[[Any], None]) -> None:
        invalidate_badges(rows)
        if breaks:
            raise RuntimeError("알림 고장")

    for module in (old, new_steps):
        monkeypatch.setattr(module, "finalize_drawing_handed_to_production_alert", send)
        caplog.clear()
        find(module, "_finalize_handed_alert")(None, [])
        find(module, "_finalize_handed_alert")(None, [7])
        assert len([r for r in caplog.records if "alert finalize" in r.getMessage()]) == int(breaks)
    assert emptied == [[7], [7]]


def test_alert_rows_that_break_do_not_stop_the_handover(both: Both) -> None:
    def story(desk: Desk) -> Any:
        def broken(*_a: Any, **_k: Any) -> None:
            raise RuntimeError("알림 줄 고장")

        desk.patch.setattr(new_steps if desk.is_new else old, "apply_drawing_handed_to_production_alert", broken)
        sales, admin = desk.user("a", team="SALES"), desk.user("b", role="ADMIN")
        order = desk.order("CONFIRM", confirm_quest_open(), sales=sales, **confirmed_drawing_sd())
        return desk.press(order, admin), desk.saved(order).erp_stage_code, list(desk.handed)

    (answer, stage, handed), rows = both(story)
    assert answer[1] == 200 and stage == "PRODUCTION" and handed == [[]] and "notifications" not in rows


# 최종 도면을 다 올린 뒤 생산으로 넘기는 규칙. 옛 이름을 바꿔 끼우는 옛 시험과 같은 뜻을 새 이름으로 본다.


def hand_over(desk: Desk, actor: Any, sales: Any, drafter: Any) -> tuple[Any, str, list[Any]]:
    owners = {"sales_assignee_user_ids": [sales.id], "drawing_assignee_user_ids": [drafter.id]}
    order = desk.order("CONFIRM", confirm_quest_open(), **{**confirmed_drawing_sd(), "assignments": owners})
    answer = desk.press(order, actor)
    alerts = db_session.query(Notification).filter_by(order_id=order, notification_type="DRAWING_HANDED_TO_PRODUCTION")
    return answer, desk.saved(order).erp_stage_code, [(n.target_user_id, n.message) for n in alerts]


def test_handover_passes_and_alerts_the_sales_owner_only(both: Both) -> None:
    def story(desk: Desk) -> Any:
        sales, drafter = desk.user("a", team="SALES"), desk.user("b", team="DRAWING")
        desk.user("c", team="PRODUCTION")
        return sales.id, hand_over(desk, drafter, sales, drafter)

    (sales_id, ((body, status), stage, alerts)), _ = both(story)
    assert status == 200 and stage == "PRODUCTION", plain(body)
    assert [target for target, _ in alerts] == [sales_id] and "생산으로 넘겼어요" in alerts[0][1]


def test_handover_by_the_sales_owner_alerts_nobody(both: Both) -> None:
    def story(desk: Desk) -> Any:
        admin = desk.user("a", team="SALES", role="ADMIN")
        return hand_over(desk, admin, admin, desk.user("b", team="DRAWING"))

    ((_, status), _, alerts), _ = both(story)
    assert status == 200 and alerts == []
