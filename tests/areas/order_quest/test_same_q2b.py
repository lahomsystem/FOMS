"""할 일을 읽고 만들고 상태를 바꾸는 새 주소가 옛 주소와 같은 답 · 같은 줄 · 같은 SQL 차례를 내는지 나란히 돌려 본다."""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

import pytest
from flask import g, session
from sqlalchemy.orm import Session

from db import db_session
from foms.api import quest as old
from foms.areas.order_quest.routes import api as new
from foms.core.area import one_job
from models import User
from tests.areas.order_quest.conftest import Desk, _Watch, plain

Both = Callable[[Callable[[Desk], Any]], tuple[Any, dict[str, list[str]]]]
Answer = tuple[Any, int]
FIRST_ORDER = 870_001
GET, MAKE, CHANGE = "api_order_quest_get", "api_order_quest_create", "api_order_quest_update_status"
METHODS = {GET: "GET", MAKE: "POST", CHANGE: "PUT"}
TITLE_ONLY = {"title": "적어 둔 이름", "status": "OPEN"}


def visit(desk: Desk, view: str, order_id: int, actor: Any, body: Any = None, *, user_id: int | None = None) -> Answer:
    """로그인한 사람으로 주소를 한 번 부른다. 데코레이터까지 지나가고, 나간 SQL 과 커밋 자리도 적어 둔다."""
    db_session.remove()
    code = getattr(new if desk.is_new else old, view)
    sent = {} if body is None else {"data": body} if isinstance(body, str) else {"json": body}
    with desk.app.test_request_context(f"/api/orders/{order_id}/quest", method=METHODS[view], **sent), one_job():
        if actor:
            session.update(user_id=user_id or actor.id, username=actor.username, role=actor.role)
            g.current_user = db_session.get(User, actor.id)
        with _Watch(desk.log):
            response = desk.app.make_response(code(order_id))
        desk.log.append(f"{response.location} {plain(sorted(session.items()))}")
    db_session.commit()
    return response.get_json(silent=True), response.status_code


def order(desk: Desk, stage: str | None, *quests: dict[str, Any], **more: Any) -> int:
    desk.next_order = max(desk.next_order, FIRST_ORDER)
    return desk.order(stage, *quests, **more)


def saved_quests(desk: Desk, order_id: int) -> list[dict[str, Any]]:
    return desk.saved(order_id).structured_data["quests"]


def test_who_may_come_in(both: Both) -> None:
    """로그인하지 않았거나 역할이 맞지 않으면 돌려보낸다. 읽는 주소는 역할을 따지지 않는다."""
    def story(desk: Desk) -> Any:
        viewer, number = desk.user("a", role="VIEWER"), order(desk, "RECEIVED", {"stage": "RECEIVED"})
        return [visit(desk, view, number, who, {"status": "OPEN"}) for who in (None, viewer) for view in METHODS]

    answers, _ = both(story)
    assert [status for _, status in answers] == [302, 302, 302, 200, 302, 302]


def test_missing_order(both: Both) -> None:
    def story(desk: Desk) -> Any:
        actor = desk.user("a")
        return [visit(desk, view, 870_999, actor, [1]) for view in METHODS]

    answers, _ = both(story)
    assert answers == [({"success": False, "message": "주문을 찾을 수 없습니다."}, 404)] * 3


def test_read(both: Both) -> None:
    def story(desk: Desk) -> Any:
        actor = desk.user("a")
        other = {"stage": "MEASURE", **TITLE_ONLY}
        numbers = [
            order(desk, None), order(desk, "DRAWING", {"stage": "DRAWING"}),
            order(desk, "RECEIVED", other, {"stage": "주문접수", **TITLE_ONLY}, {"stage": "RECEIVED", "title": "둘째"}),
            order(desk, "MEASURE", {"stage": "RECEIVED"}, other), order(desk, "RECEIVED", other),
            order(desk, "없는단계"), order(desk, "없는단계", {"stage": "없는단계", **TITLE_ONLY}), order(desk, "RECEIVED", quests=None),
        ]
        answers = [visit(desk, GET, number, actor) for number in numbers]
        return answers, [saved_quests(desk, number) for number in numbers[4:6]], actor.username

    ((answers, saved, name), rows) = both(story)
    bodies = [body for body, _ in answers]
    assert {status for _, status in answers} == {200}
    assert bodies[0] == {"success": True, "quest": None, "stage": None}
    assert bodies[1]["quest"] is None and bodies[1]["message"] and bodies[1]["stage_label"] == "도면"
    assert bodies[2]["quest"]["stage"] == "주문접수" and bodies[3]["quest"]["stage"] == "MEASURE"
    assert bodies[4]["quest"]["owner_person"] == name and bodies[4]["quest"]["title"]
    assert bodies[5]["quest"] is None and bodies[5]["stage_label"] == "없는단계"
    assert bodies[6]["quest"]["title"] == "적어 둔 이름" and bodies[7]["quest"]["status"] == "OPEN"
    assert [len(quests) for quests in saved] == [1, 0] and "security_logs" not in rows


@pytest.mark.parametrize("rollback_fails", [False, True])
def test_crash_is_answered_with_500(both: Both, caplog: pytest.LogCaptureFixture, rollback_fails: bool) -> None:
    """읽다 깨지면 기록만 하고, 쓰다 깨지면 되돌리기까지 한다."""
    def story(desk: Desk) -> Any:
        actor, number = desk.user("a"), order(desk, "RECEIVED", quests=5)
        caplog.clear()
        with pytest.MonkeyPatch.context() as patch, caplog.at_level(logging.ERROR):
            if rollback_fails:
                patch.setattr(Session, "rollback", lambda _db: 1 / 0)
            answers = [visit(desk, GET, number, actor), visit(desk, MAKE, number, actor, [1]), visit(desk, CHANGE, number, actor, [1])]
        return answers, [record.getMessage() for record in caplog.records]

    (answers, logged), _ = both(story)
    assert [status for _, status in answers] == [500, 500, 500]
    assert [body["message"] for body, _ in answers] == [
        "승인 상태를 불러오지 못했습니다. 잠시 뒤 다시 해 주세요.", *["처리하지 못했습니다. 잠시 뒤 다시 해 주세요."] * 2]
    undone = [True, False] if rollback_fails else [False]
    assert ["quest rollback" in line for line in logged] == [False, *undone, *undone]


def test_body_that_is_too_big(both: Both) -> None:
    """본문을 읽다 깨지면 500 으로 답하고, 없는 주문이면 본문을 읽지 않고 404 로 답한다."""
    def story(desk: Desk) -> Any:
        actor, number = desk.user("a"), order(desk, "RECEIVED")
        desk.patch.setitem(desk.app.config, "MAX_CONTENT_LENGTH", 10)
        return [visit(desk, view, which, actor, {"stage": "가" * 50})
                for which in (number, 999_999_999) for view in (MAKE, CHANGE)]

    answers, _ = both(story)
    assert [status for _, status in answers] == [500, 500, 404, 404]
    assert answers[0][0]["message"] == "처리하지 못했습니다. 잠시 뒤 다시 해 주세요."


def test_create(both: Both) -> None:
    def story(desk: Desk) -> Any:
        actor = desk.user("a")
        first, second = order(desk, "RECEIVED"), order(desk, "RECEIVED", {"stage": "RECEIVED"}, quests=None)
        answers = [visit(desk, MAKE, first, actor, "글자"), visit(desk, MAKE, first, actor),
                   visit(desk, MAKE, first, actor, {"stage": "MEASURE", "owner_person": "맡은이"}),
                   visit(desk, MAKE, second, actor, {"owner_person": ""})]
        return answers, saved_quests(desk, first), saved_quests(desk, second), list(desk.emptied), actor.username

    ((made, again, named, bare), first, second, emptied, name), rows = both(story)
    assert made[1] == named[1] == bare[1] == 200 and again == ({"success": False, "message": "이미 해당 단계의 Quest가 존재합니다."}, 400)
    assert first == [made[0]["quest"], named[0]["quest"]] and second == [bare[0]["quest"]]
    assert [quest["owner_person"] for quest in first] == [name, "맡은이"] and second[0]["owner_person"] == name
    assert len(emptied) == 3 and sum("QUEST_CREATED" in line for line in rows["security_logs"]) == 3


def test_create_refused(both: Both) -> None:
    def story(desk: Desk) -> Any:
        actor, number = desk.user("a"), order(desk, "RECEIVED", {"stage": "실측"}, {"stage": "CS"})
        stages = ("MEASURE", "실측", "CS", "DRAWING", "도면", "없는단계")
        answers = [visit(desk, MAKE, number, actor, {"stage": stage}) for stage in stages]
        return [*answers, visit(desk, MAKE, order(desk, None), actor)], list(desk.emptied)

    (answers, emptied), rows = both(story)
    already, drawing = "이미 해당 단계의 Quest가 존재합니다.", "도면 단계 퀘스트는 비활성화되었습니다."
    assert [body["message"] for body, _ in answers] == [
        already, already, already, drawing, drawing, "Quest 템플릿을 찾을 수 없습니다.", "단계가 지정되지 않았습니다."]
    assert {status for _, status in answers} == {400} and emptied == [] and "security_logs" not in rows


def test_change_status(both: Both) -> None:
    def story(desk: Desk) -> Any:
        staff, manager = desk.user("a"), desk.user("b", role="MANAGER")
        number = order(desk, "RECEIVED", {"stage": "CS"}, {"stage": "주문접수", "owner_person": "앞사람"}, {"stage": "MEASURE"})
        ended = order(desk, "CS", {"stage": "CS", "completed_at": "예전"})
        bodies = ({"status": "IN_PROGRESS"}, {"status": "OPEN", "owner_person": "뒷사람", "reason": 5})
        answers = [*(visit(desk, CHANGE, number, staff, body) for body in bodies),
                   visit(desk, CHANGE, number, manager, {"status": "COMPLETED", "reason": " 급함 "}),
                   visit(desk, CHANGE, ended, manager, {"status": "COMPLETED", "reason": "다시"})]
        return answers, saved_quests(desk, number), manager.id, list(desk.emptied), desk.saved(number).erp_stage_code

    (answers, saved, manager_id, emptied, stage), rows = both(story)
    going, opened, done, ended = [body["quest"] for body, _ in answers]
    assert {status for _, status in answers} == {200} and stage == "RECEIVED" and len(emptied) == 4
    assert going["status"] == "IN_PROGRESS" and going["owner_person"] == "앞사람" and "manual_status" not in going
    assert opened["owner_person"] == done["owner_person"] == "뒷사람" and ended["completed_at"] == "예전"
    assert done["manual_status"] == {"status": "COMPLETED", "by": manager_id, "at": done["updated_at"], "reason": "급함"}
    assert done["completed_at"] == done["updated_at"] and saved == [{"stage": "CS"}, done, {"stage": "MEASURE"}]
    assert sum("QUEST_STATUS_CHANGED" in line for line in rows["security_logs"]) == 4


def test_change_status_refused(both: Both) -> None:
    def story(desk: Desk) -> Any:
        staff, admin = desk.user("a"), desk.user("b", role="ADMIN")
        number, done = order(desk, "RECEIVED", {"stage": "CS"}), {"status": "COMPLETED"}
        return [visit(desk, CHANGE, number, staff), visit(desk, CHANGE, number, staff, {"status": "open"}),
                visit(desk, CHANGE, number, staff, done), visit(desk, CHANGE, number, admin, {**done, "reason": " "}),
                visit(desk, CHANGE, order(desk, None), admin, {"status": "OPEN"}),
                visit(desk, CHANGE, number, admin, {**done, "reason": "급함"}), list(desk.emptied)]

    (empty, unknown, not_admin, no_reason, no_stage, no_quest, emptied), rows = both(story)
    assert empty == unknown == ({"success": False, "message": "유효하지 않은 상태입니다."}, 400)
    assert (not_admin[0]["code"], not_admin[1]) == ("ROLE_REQUIRED", 403)
    assert (no_reason[0]["code"], no_reason[1]) == ("REASON_REQUIRED", 400)
    assert no_stage == ({"success": False, "message": "현재 단계가 없습니다."}, 400)
    assert no_quest == ({"success": False, "message": "Quest를 찾을 수 없습니다."}, 404)
    assert emptied == [] and "security_logs" not in rows


def test_change_status_by_a_person_who_is_gone(both: Both) -> None:
    """들어올 때는 있던 사람이 그사이 지워졌으면 401 이다."""
    def story(desk: Desk) -> Any:
        actor, number = desk.user("a"), order(desk, "RECEIVED", {"stage": "RECEIVED"})
        for module in (old, new):  # 데코레이터 안쪽만 부른다
            desk.patch.setattr(module, CHANGE, getattr(module, CHANGE).__wrapped__.__wrapped__)
        return visit(desk, CHANGE, number, actor, {"status": "OPEN"}, user_id=999_999)

    answer, _ = both(story)
    assert answer == ({"success": False, "message": "사용자를 찾을 수 없습니다."}, 401)
