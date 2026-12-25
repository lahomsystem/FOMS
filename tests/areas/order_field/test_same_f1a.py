"""칸 하나를 고친 뒤 따라오는 일(AS 완료일 · 뚫고 완료 · 알림 · 캐시)을 옛 코드와 새 코드로 나란히 돌려 본다."""

from __future__ import annotations

import logging
import re
from collections.abc import Callable, Iterator
from types import SimpleNamespace
from typing import Any

import pytest
from flask import Flask, Response, jsonify, make_response, session
from sqlalchemy import event, text

from db import db_session, engine
from foms.api import notifications as badge_api
from foms.api.orders import field_update as old
from foms.areas.order_field.routes import api as new_api
from foms.areas.order_field.service import field_effects as new_effects
from foms.areas.order_field.service import (
    field_record,
    field_status,
    field_update,
    field_writers,
)
from foms.core.area import one_job
from foms.services import shipment_as_recommendation_cache as as_rec_cache
from foms.services.common import dashboard_cache
from foms.services.construction.as_board import AsCompleteDenied
from foms.services.erp_display import clean_dict_like_name
from foms.services.notifications import (
    drawing_order_change,
    production_change,
    push_sender,
    realtime_notifications,
)
from foms.services.orders import as_cycle_service
from models import Base, Order, User
from tests.areas.order_quest.conftest import plain as without_time
from tests.support.new_names import find, name_in

FIRST_ORDER, FIRST_USER = 1_070_001, 970_001
OVERRIDE = {"admin_override": True, "admin_override_reason": "급한 납기", "override_reason": "급한 납기"}
#: AS 기록 줄에 붙는 임의 번호(만든 때 + 임의 글자).
_LOG_ID = re.compile(r"al_\d+_[0-9a-f]+")
#: 새 코드가 나뉘어 들어간 모듈. 맨 위에서 묶은 이름을 바꿔 끼울 때 모두 본다.
NEW_HOMES = (new_effects, field_update, field_status, field_writers, field_record)
Both = Callable[[Callable[["Desk"], Any]], tuple[Any, dict[str, list[str]], list[Any]]]


def plain(value: Any) -> str:
    """돌릴 때마다 달라지는 때와 임의 번호만 지운 글자."""
    return _LOG_ID.sub("<기록 번호>", without_time(value))


def open_as(cycle_id: str = "c1") -> dict[str, Any]:
    """접수만 된 AS 건 하나."""
    first = {"seq": 1, "from": "NONE", "to": "RECEIVED", "at": "2026-08-05T00:00:00", "command": "AS_LEGACY_BRIDGE"}
    return {"as_lifecycle": {"current_cycle_id": cycle_id, "cycles": [
        {"cycle_id": cycle_id, "origin": "LEGACY_BRIDGE", "opened_at": "2026-08-05T00:00:00", "transitions": [first]}]}}


class Desk:
    """빈 DB 에 자료를 심고 칸 하나를 고치는 자리. 옛 코드와 새 코드가 같은 번호의 주문 · 사람을 쓴다."""

    def __init__(self, app: Flask, is_new: bool, patch: pytest.MonkeyPatch) -> None:
        self.app, self.is_new, self.patch = app, is_new, patch
        self.effects = new_effects if is_new else old
        self.next_order, self.next_user = FIRST_ORDER, FIRST_USER
        self.log: list[str] = []
        #: 밖으로 나간 것(푸시 · 배지 비우기 · 실시간 신호 · 캐시 비우기)을 나간 차례대로.
        self.out: list[Any] = []
        self.swap(push_sender, "enqueue_push_for_notification", lambda nid, **_k: self.out.append(("푸시", nid)))
        self.swap(realtime_notifications, "emit_erp_notification_to_users",
                  lambda ids, body: self.out.append(("실시간", sorted(ids), body)))
        for home in (badge_api, production_change):
            self.swap(home, "invalidate_badge_cache_for_user_ids", lambda ids: self.out.append(("배지", sorted(ids))))
        self.swap(dashboard_cache, "invalidate_all_dashboard_slice_caches", lambda *a, **k: self.out.append(("모두", a, k)))
        self.swap(dashboard_cache, "invalidate_dashboard_families", lambda *a, **k: self.out.append(("묶음", a, k)))
        self.swap(dashboard_cache, "invalidate_order_dashboard_families",
                  lambda order, extra=(): self.out.append(("주문", order.id, order.erp_stage_code, extra)))
        self.swap(as_rec_cache, "invalidate_shipment_as_recommendation_cache", lambda **k: self.out.append(("AS 추천", k)))

    def swap(self, home: Any, name: str, stand_in: Any) -> None:
        """원래 자리의 함수를 바꿔 끼운다. 새 코드는 맨 위에서 이름을 묶으므로 묶인 이름도 함께 바꾼다."""
        self.patch.setattr(home, name_in(home, name), stand_in)
        for new_home in NEW_HOMES if self.is_new else ():
            if hasattr(new_home, bound := name_in(new_home, name)):
                self.patch.setattr(new_home, bound, stand_in)

    def user(self, team: str | None = "CS", role: str = "STAFF", name: str = "홍길동") -> User:
        number, self.next_user = self.next_user, self.next_user + 1
        db_session.add(User(id=number, username=f"same-f1a-{number}", password="x", name=name, role=role, team=team,
                            is_active=True))
        db_session.commit()
        return SimpleNamespace(id=number, username=f"same-f1a-{number}", name=name, role=role, team=team)

    def order(self, stage: str | None = "COMPLETED", *, erp: bool = True, **changed: Any) -> int:
        number, self.next_order = self.next_order, self.next_order + 1
        doc = {"workflow": {"stage": stage}, **changed.pop("doc", {})} if erp else changed.pop("doc", {})
        values = {"received_date": "2026-01-01", "customer_name": "김철수", "phone": "010-0000-0000", "address": "서울",
                  "product": "장", "status": stage or "RECEIVED", "is_erp_order": erp, "erp_stage_code": stage if erp else None,
                  "structured_data": doc, **changed}
        db_session.add(Order(id=number, **values))
        db_session.commit()
        return number

    def press(self, actor: Any, order_id: int, field: str, value: Any, key: str | None = None, **more: Any) -> tuple[Any, int]:
        """칸 하나를 고치고 ``(본문, 상태 번호)`` 를 돌려준다. 그 사이에 나간 SQL 과 커밋 자리도 적어 둔다."""
        db_session.remove()
        body = {"order_id": order_id, "field": field, "value": value, **more}
        code = (new_api if self.is_new else old).update_order_field_response
        headers = {"Idempotency-Key": key} if key else {}
        with self.app.test_request_context("/api/update_order_field", method="POST", json=body, headers=headers), \
                one_job(), _Watch(self.log):
            session["user_id"], session["username"] = actor.id, actor.username
            response = _answer(code(clean_dict_like_name=clean_dict_like_name))
        self.out.append("— 요청 끝 —")
        self.log.append(f"끝나고 남은 것 {plain(list(db_session.new))}" if db_session.new else "남은 것 없음")
        db_session.commit()
        return response.get_json(), response.status_code

    def call(self, name: str, *args: Any, user_id: int | None = None) -> Any:
        """안쪽 함수를 바로 부른다. 옛것은 세션에서 읽던 사용자 번호를 새것은 인자로 받는다."""
        with self.app.test_request_context("/api/update_order_field", method="POST"), one_job(), _Watch(self.log):
            if user_id is not None:
                session["user_id"] = user_id
            extra = (user_id,) if self.is_new and name == "_bridge_as_completed_date" else ()
            answer = find(self.effects, name)(*args, *extra)
            if isinstance(answer, Response) or (isinstance(answer, tuple) and len(answer) == 2 and isinstance(answer[1], int)):
                response = _answer(answer)
                return response.get_json(), response.status_code
            return answer

    def rows(self) -> dict[str, list[str]]:
        """모든 표의 모든 줄."""
        db_session.remove()
        with engine.connect() as conn:
            found = {table.name: [plain(dict(row._mapping)) for row in conn.execute(table.select())]
                     for table in Base.metadata.sorted_tables}
        return {name: rows for name, rows in found.items() if rows}


def _answer(answer: Any) -> Any:
    """새 코드의 ``(dict, 번호)`` 는 주소가 하듯 JSON 으로 만든 뒤에 견준다."""
    if isinstance(answer, tuple) and isinstance(answer[0], dict):
        return make_response(jsonify(answer[0]), answer[1])
    return make_response(answer)


class _Watch:
    """안에서 나간 SQL 과 커밋 · 되돌리기를 차례대로 적는다."""

    def __init__(self, log: list[str]) -> None:
        self.hooks = [
            ("after_cursor_execute", lambda _c, _cur, statement, values, _ctx, _many: log.append(f"{statement} {plain(values)}")),
            ("commit", lambda _c: log.append("커밋")),
            ("rollback", lambda _c: log.append("되돌리기")),
        ]

    def __enter__(self) -> None:
        for name, hook in self.hooks:
            event.listen(engine, name, hook)

    def __exit__(self, *_error: object) -> None:
        for name, hook in self.hooks:
            event.remove(engine, name, hook)


def _empty_tables(names: set[str]) -> None:
    assert str(engine.url).startswith("sqlite") and "memory" in str(engine.url)
    db_session.remove()
    with engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            if table.name in names:
                conn.execute(table.delete())
        if conn.execute(text("SELECT 1 FROM sqlite_master WHERE name='sqlite_sequence'")).first():
            conn.execute(text("DELETE FROM sqlite_sequence"))


@pytest.fixture
def both(app: Flask) -> Iterator[Both]:
    """이야기를 옛 코드 · 새 코드로 돌려 답 · 모든 표의 줄 · 나간 것 · SQL 차례 · 커밋 자리가 같은지 본다."""
    with engine.connect() as conn:
        before = {t.name for t in Base.metadata.sorted_tables if conn.execute(t.select().limit(1)).first()}

    def run(story: Callable[[Desk], Any]) -> tuple[Any, dict[str, list[str]], list[Any]]:
        seen = []
        for is_new in (False, True):
            _empty_tables({t.name for t in Base.metadata.sorted_tables} - before)
            with pytest.MonkeyPatch.context() as patch:
                desk = Desk(app, is_new, patch)
                answers = story(desk)
            seen.append((answers, desk.rows(), desk.out, desk.log))
        for was, now in zip(seen[0], seen[1], strict=True):
            assert plain(now) == plain(was)
        return seen[1][0], seen[1][1], seen[1][2]

    yield run


def logged(caplog: pytest.LogCaptureFixture) -> list[tuple[str, str, str, bool]]:
    """앱 로거에 남은 줄(이름 · 높이 · 글 · 예외가 붙었는지)."""
    return [(r.name, r.levelname, r.getMessage(), bool(r.exc_info)) for r in caplog.records if r.name == "app"]


def sent(out: list[Any], kind: str) -> list[Any]:
    return [line for line in out if isinstance(line, tuple) and line[0] == kind]


def test_log_goes_to_the_app_logger(app: Flask) -> None:
    assert new_effects.logger is app.logger and new_effects.logger.name == app.logger.name == "app"


def test_as_done_date_completes_and_cancels(both: Both) -> None:
    def story(desk: Desk) -> Any:
        office = desk.user()
        order = desk.order(status="AS_RECEIVED", as_received_date="2026-08-05", as_axis_status="RECEIVED", doc=open_as())
        stale = desk.order(status="AS_RECEIVED", as_received_date="2026-08-05", as_axis_status="RECEIVED",
                           as_completed_date="2026-08-01", doc=open_as())
        plain_order = desk.order(erp=False, status="AS_RECEIVED", as_axis_status="RECEIVED", doc=open_as("c2"))
        return [desk.press(office, order, "as_completed_date", "2026-13-45"),
                desk.press(office, order, "as_completed_date", "2026-08-24", key="k-1", note="문짝 고침"),
                desk.press(office, order, "as_completed_date", "2026-08-24", key="k-1", note="문짝 고침"),
                desk.press(office, order, "as_completed_date", " 2026-08-24 "),
                desk.press(office, order, "as_completed_date", "2026-08-25"),
                desk.press(office, order, "as_completed_date", ""),
                desk.press(office, stale, "as_completed_date", None, idempotency_key="k-2"),
                desk.press(office, plain_order, "as_completed_date", "2026-08-24"),
                desk.press(office, plain_order, "as_completed_date", "20260824")]

    answers, rows, out = both(story)
    assert [status for _, status in answers] == [400, 200, 200, 200, 409, 200, 200, 200, 400]
    assert answers[0][0] == {"success": False, "message": "완료일 형식이 올바르지 않습니다. (YYYY-MM-DD)"}
    assert answers[1][0]["success"] is True and "AS 완료" in str(rows["orders"]) and "AS 완료 취소" in str(rows["orders"])
    assert len(rows["order_field_changes"]) == 4 and sum("ORDER_FIELD_UPDATED" in line for line in rows["security_logs"]) == 4
    assert [line[1] for line in sent(out, "AS 추천")] == [{"reason": "field_update:as_completed_date"}] * 4
    assert len(sent(out, "모두")) >= 4


def test_as_done_date_refused(both: Both, caplog: pytest.LogCaptureFixture) -> None:
    def story(desk: Desk) -> Any:
        office, crew = desk.user(), desk.user(team="CONSTRUCTION", name="이영희")
        order = desk.order(status="AS_RECEIVED", as_axis_status="RECEIVED",
                           doc={**open_as(), "shipment": {"construction_workers": ["가짜담당"]}})
        never = desk.order()
        caplog.clear()
        answers = [desk.press(crew, order, "as_completed_date", "2026-08-24"),
                   desk.press(office, never, "as_completed_date", "2026-08-24"),
                   desk.press(office, never, "as_completed_date", "")]
        for crash in (RuntimeError("터짐"), AsCompleteDenied("못 끝냄"), ValueError("어긋남")):
            def boom(*_a: Any, _crash: Exception = crash, **_k: Any) -> None:
                raise _crash
            with pytest.MonkeyPatch.context() as patch, caplog.at_level(logging.WARNING):
                patch.setattr(as_cycle_service, "complete_as_cycle", boom)
                if desk.is_new:
                    patch.setattr(new_effects, "complete_as_cycle", boom)
                answers.append(desk.press(office, order, "as_completed_date", "2026-08-24"))
        return answers, [(r.name, r.levelname, r.getMessage()) for r in caplog.records]

    (answers, lines), rows, out = both(story)
    assert [status for _, status in answers] == [403, 409, 200, 500, 403, 409]
    assert answers[0][0]["message"].startswith("가짜담당 기사님 담당이라") and answers[3][0] == {"success": False, "message": "터짐"}
    assert answers[4][0] == {"success": False, "message": "못 끝냄"}
    assert any("AS command failed" in line[2] for line in lines)
    assert "order_field_changes" not in rows and not sent(out, "AS 추천")


def test_as_done_date_called_directly(both: Both) -> None:
    """요청 본문과 사용자 번호를 받는 안쪽 함수를 바로 불러도 같다."""
    def story(desk: Desk) -> Any:
        office = desk.user()
        number = desk.order(status="AS_RECEIVED", as_axis_status="RECEIVED", doc=open_as())
        answers = []
        for value in ("엉터리", "2026-08-24", "2026-08-24", ""):
            db_session.remove()
            order, user = db_session.get(Order, number), db_session.get(User, office.id)
            answers.append(desk.call("_bridge_as_completed_date", db_session, order, user, value,
                                     {"note": "고침", "idempotency_key": f"d-{value}"}, user_id=office.id))
        return answers

    answers, rows, _ = both(story)
    assert [status for _, status in answers] == [400, 200, 200, 200]
    assert all(f"'user_id': {FIRST_USER}" in line for line in rows["security_logs"]) and len(rows["security_logs"]) == 2
    assert all(f"'actor_user_id': {FIRST_USER}" in line for line in rows["order_field_changes"])


def test_team_scope(both: Both) -> None:
    def story(desk: Desk) -> Any:
        people = [desk.user(team=team, role=role) for team, role in (
            ("CS", "STAFF"), ("SALES", "STAFF"), ("SHIPMENT", "STAFF"), ("PRODUCTION", "STAFF"), (None, "ADMIN"))]
        asked = [("manager_name", "이영희"), ("status", "SCHEDULED"), ("status", "MEASURED"), ("status", "RECEIVED"),
                 ("status", None), ("address", "부산"), ("as_visit_date", "2026-01-01")]
        direct = [desk.call("_team_scope_error", db_session.get(User, who.id), field, value)
                  for who in people for field, value in asked]
        order = desk.order("RECEIVED")
        return direct, [desk.press(who, order, "manager_name", "이영희") for who in people]

    (direct, pressed), _, _ = both(story)
    refused = {"success": False, "code": "FORBIDDEN", "message": "이 칸을 바꿀 권한이 없는 팀입니다."}
    assert all(answer in (None, (refused, 403)) for answer in direct)
    # 출고팀은 물류 보드의 상태만, 생산팀은 담당자 · 상태 어느 것도 못 고친다
    assert [i for i, answer in enumerate(direct) if answer] == [14, 17, 18, 21, 22, 23, 24, 25]
    assert [status for _, status in pressed] == [200, 200, 403, 403, 200]


def test_completed_needs_override(both: Both) -> None:
    def story(desk: Desk) -> Any:
        office, admin = desk.user(), desk.user(team=None, role="ADMIN")
        waiting = desk.order("CS", doc={"quests": [{"stage": "CS", "status": "OPEN"}]})
        held = desk.order("PRODUCTION")
        return [desk.press(office, waiting, "status", "COMPLETED"),
                desk.press(admin, waiting, "status", "COMPLETED"),
                desk.press(admin, held, "status", "COMPLETED", **OVERRIDE),
                desk.press(admin, waiting, "status", "COMPLETED", **OVERRIDE),
                desk.press(admin, waiting, "status", "COMPLETED", **OVERRIDE)]

    answers, rows, out = both(story)
    assert [status for _, status in answers][:2] == [409, 409] and answers[0][0]["success"] is False
    assert answers[3] [1] == 200 and answers[3][0]["success"] is True
    done = [line for line in rows["orders"] if f"'id': {FIRST_ORDER}," in line]
    assert "'status': 'COMPLETED'" in done[0]
    assert sum("ADMIN_OVERRIDE" in line for line in rows["order_events"]) >= 1
    assert sum("ORDER_STATUS_CHANGED" in line for line in rows["security_logs"]) >= 1
    assert out


def test_completed_override_called_directly(both: Both) -> None:
    """뚫기가 없으면 409 본문을, CS 완료가 거절하면 그 답을 그대로, 지나가면 None 을 준다."""
    def story(desk: Desk) -> Any:
        admin = desk.user(team=None, role="ADMIN")
        number = desk.order("CS")
        answers = []
        for failed in (({"success": False, "code": "가짜"}, 418), None):
            db_session.remove()
            order, user = db_session.get(Order, number), db_session.get(User, admin.id)
            punched: list[str] = []
            seen: list[Any] = []

            def cs_complete(_db: Any, _order: Any, _failed: Any = failed, _seen: list[Any] = seen, **given: Any) -> Any:
                _seen.append(sorted(given))
                # 옛 CS 완료는 flask 답을, 새것은 dict 를 준다
                return (jsonify(_failed[0]), _failed[1]) if _failed and not desk.is_new else _failed

            def recorded(_db: Any, _order: Any, _seen: list[Any] = seen, **given: Any) -> None:
                _seen.append({key: value for key, value in given.items() if key != "override"})

            with pytest.MonkeyPatch.context() as patch:
                patch.setattr(desk.effects, "complete_order_as_cs", cs_complete)
                patch.setattr(desk.effects, "record_admin_override_event", recorded)
                none = desk.call("_complete_order_by_cs_override", db_session, order, user, admin.id, {}, None, punched)
                answer = desk.call("_complete_order_by_cs_override", db_session, order, user, admin.id, {"a": 1},
                                   object(), punched)
            db_session.commit()
            answers.append((none, answer, punched, seen))
        return answers

    answers, rows, _ = both(story)
    assert answers[0][0][1] == 409 and answers[0][1] == ({"success": False, "code": "가짜"}, 418)
    assert answers[1][1] is None and answers[1][2] == ["USE_CS_COMPLETE"]
    assert answers[1][3][1] == {"gates": ["USE_CS_COMPLETE"], "route": "orders.update_order_field", "axis": "MAIN",
                               "from_value": "CS", "to_value": "COMPLETED"}
    assert sum("ORDER_STATUS_CHANGED" in line for line in rows["security_logs"]) == 1


def test_change_alerts_go_out(both: Both) -> None:
    def story(desk: Desk) -> Any:
        office = desk.user()
        desk.user(team="DRAWING", name="도면 사람")
        desk.user(team="PRODUCTION", name="생산 사람")
        doc = {"schedule": {"construction": {"date": "2026-07-06"}, "measurement": {"date": "2026-06-01"}}}
        order = desk.order("PRODUCTION", doc=doc, scheduled_date="2026-07-06", measurement_date="2026-06-01")
        early = desk.order("RECEIVED", doc=doc, scheduled_date="2026-07-06", measurement_date="2026-06-01")
        local = desk.order("PRODUCTION", doc=doc, is_regional=True)
        return [desk.press(office, order, "scheduled_date", "2026-07-04"),
                desk.press(office, order, "scheduled_date", "2026-07-08"),
                desk.press(office, order, "scheduled_date", "2026-07-08"),
                desk.press(office, order, "measurement_date", "2026-06-03"),
                desk.press(office, order, "address", "부산 가짜로 1"),
                desk.press(office, order, "completion_date", "2026-07-30"),
                desk.press(office, early, "scheduled_date", "2026-07-04"),
                desk.press(office, early, "address", "부산 가짜로 2"),
                desk.press(office, local, "construction_type", "협력사 시공"),
                desk.press(office, local, "construction_type", "엉터리")]

    answers, rows, out = both(story)
    assert [status for _, status in answers] == [200, 200, 200, 200, 400, 200, 200, 400, 200, 409]
    assert len(rows["notifications"]) >= 2 and sent(out, "푸시") and sent(out, "배지") and sent(out, "실시간")
    first = out[:out.index("— 요청 끝 —")]
    assert [line[0] for line in first if line[0] in ("푸시", "주문", "AS 추천")][-2:] == ["주문", "AS 추천"]
    assert len(sent(first, "푸시")) == 3, "출고팀 · 도면팀 · 생산팀 알림이 하나씩 새로 생긴다"
    second = out[len(first) + 1:]
    second = second[:second.index("— 요청 끝 —")]
    assert not sent(second, "푸시") and sent(second, "실시간"), "60초 안에 합친 알림은 푸시를 다시 보내지 않는다"


@pytest.mark.parametrize("broken", ["apply_drawing_order_change_alert", "apply_production_change_alert",
                                    "finalize_drawing_order_change_alert", "finalize_production_change_alert",
                                    "invalidate_order_dashboard_families", "invalidate_shipment_as_recommendation_cache"])
def test_a_failing_side_job_only_leaves_a_warning(both: Both, caplog: pytest.LogCaptureFixture, broken: str) -> None:
    homes = {"invalidate_order_dashboard_families": dashboard_cache, "invalidate_shipment_as_recommendation_cache": as_rec_cache,
             "apply_production_change_alert": production_change, "finalize_production_change_alert": production_change}

    def story(desk: Desk) -> Any:
        office = desk.user()
        desk.user(team="DRAWING", name="도면 사람")
        desk.user(team="PRODUCTION", name="생산 사람")
        order = desk.order("PRODUCTION", doc={"schedule": {"construction": {"date": "2026-07-06"}}}, scheduled_date="2026-07-06")
        desk.swap(homes.get(broken, drawing_order_change), broken, lambda *_a, **_k: 1 / 0)
        caplog.clear()
        with caplog.at_level(logging.WARNING):
            answer = desk.press(office, order, "scheduled_date", "2026-07-04")
        return answer, logged(caplog)

    ((body, status), lines), rows, _ = both(story)
    assert status == 200 and body["success"] is True and "2026-07-04" in str(rows["orders"])
    wanted = {"apply_drawing_order_change_alert": "drawing order-change alert failed on field_update",
              "apply_production_change_alert": "production change alert failed on field_update",
              "finalize_drawing_order_change_alert": "drawing order-change finalize failed on field_update",
              "finalize_production_change_alert": "production change finalize failed on field_update"}
    assert ("app", "WARNING", wanted.get(broken, "[AS-REC] post field_update cache invalidate failed"), True) in lines


def test_alert_helpers_called_directly(both: Both) -> None:
    """알림 대상이 아닌 칸 · 시공일이 그대로인 때는 아무것도 만들지 않고, 마무리는 받은 것만 내보낸다."""
    def story(desk: Desk) -> Any:
        office = desk.user()
        desk.user(team="PRODUCTION", name="생산 사람")
        number = desk.order("PRODUCTION", scheduled_date="2026-07-06")
        order, user = db_session.get(Order, number), db_session.get(User, office.id)
        nothing = desk.call("_apply_field_update_change_alerts", db_session, order, "manager_name", {}, {}, None, user,
                            "아이디", None)
        nameless = SimpleNamespace(id=None, name="")
        made = desk.call("_apply_field_update_change_alerts", db_session, order, "status", {}, {}, None, nameless, None,
                         ("2026-07-06", "2026-07-04,2026-07-05"))
        db_session.commit()
        desk.call("_finalize_field_update_alerts", db_session, *made)
        desk.call("_finalize_field_update_alerts", db_session, None, False, None, False)
        given: list[Any] = []
        desk.swap(drawing_order_change, "apply_drawing_order_change_alert",
                  lambda *a, **k: given.append((a[2:], k)) or ("도면 알림", True))
        desk.swap(production_change, "apply_production_change_alert", lambda *a, **k: given.append((a[2:], k)) or ("생산 알림", False))
        order.construction_type, order.notes, order.is_regional = "협력사 시공", "메모", True
        for field in ("address", "construction_type", "measurement_date", "scheduled_date", "notes"):
            given.append(desk.call("_apply_field_update_change_alerts", db_session, order, field, {"옛": 1}, {"새": 1},
                                   "옛 값", user, "아이디", ("2026-07-06", "2026-07-09") if field == "scheduled_date" else None))
        db_session.rollback()
        desk.swap(drawing_order_change, "finalize_drawing_order_change_alert", lambda *a, **k: given.append(("도면 마무리", a[1:], k)))
        desk.swap(production_change, "finalize_production_change_alert", lambda *a, **k: given.append(("생산 마무리", a[1:], k)))
        desk.call("_finalize_field_update_alerts", db_session, "도면 알림", False, "생산 알림", True)
        desk.call("_finalize_field_update_alerts", db_session, "도면 알림", True, "생산 알림", False)
        return (nothing, made[0], made[1], len(made[2]), made[3]), given

    (answers, given), rows, out = both(story)
    assert answers == ((None, False, None, False), None, False, 2, True)
    assert given[1] == ("도면 알림", True, None, False) and given[9] == (None, False, None, False)
    assert given[2][1]["old_construction_type"] == "옛 값" and given[0][1]["old_construction_type"] == "협력사 시공"
    assert given[7][0] == ("construction_date", "7/6 → 7/9") and given[8] == ("도면 알림", True, "생산 알림", False)
    assert given[-4:] == [("도면 마무리", ("도면 알림",), {"created_new": False}), ("생산 마무리", ("생산 알림",), {"created_new": True}),
                          ("도면 마무리", ("도면 알림",), {"created_new": True}), ("생산 마무리", ("생산 알림",), {"created_new": False})]
    assert "SYSTEM" in str(rows["notifications"]) and len(sent(out, "푸시")) == 2


FIELDS = ("as_visit_date", "status", "address", "manager_name", "sales_delivery", "construction_workers", "construction_type",
          "measurement_date", "scheduled_date", "shipping_scheduled_date", "completion_date", "as_received_date", "notes",
          "regional_memo", None)


def test_caches_emptied_per_field(both: Both) -> None:
    def story(desk: Desk) -> Any:
        order = SimpleNamespace(id=FIRST_ORDER, erp_stage_code="PRODUCTION")
        for snapshot in ("RECEIVED", None, "AS", "AS_RECEIVED", "AS_COMPLETED"):
            for field in FIELDS:
                desk.call("_invalidate_field_update_caches", order, field, snapshot)
                desk.out.append((field, snapshot))
        return None

    _, _, out = both(story)
    by_field: dict[Any, list[Any]] = {}
    seen: list[Any] = []
    for line in out:
        if line[0] in ("모두", "주문", "AS 추천"):
            seen.append(line)
        else:
            by_field[line], seen = seen, []
    table = {
        "as_visit_date": ("shipment",), "sales_delivery": ("shipment",), "construction_workers": ("shipment",),
        "measurement_date": ("measurement",), "scheduled_date": ("shipment", "construction"),
        "shipping_scheduled_date": ("shipment",), "completion_date": ("history",),
        "address": (), "manager_name": (), "construction_type": (),
    }
    for field in FIELDS:
        rec = ("AS 추천", {"reason": f"field_update:{field}"})
        if field in table:
            assert by_field[(field, "RECEIVED")] == [("주문", FIRST_ORDER, "PRODUCTION", table[field]), rec]
        elif field == "status":
            assert by_field[(field, None)] == [("모두", (), {}), rec]
        else:
            assert by_field[(field, "RECEIVED")] == [] == by_field[(field, None)]
        assert by_field[(field, "AS")] == by_field[(field, "AS_RECEIVED")] == by_field[(field, "AS_COMPLETED")] == [("모두", (), {}), rec]
