"""목록 줄의 칸 하나 고치기를 옛 코드와 새 코드로 나란히 돌려 본다(칸마다 · 거절 · 단계 옮기기 · 오류)."""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterator
from types import SimpleNamespace
from typing import Any

import pytest
from flask import Flask, session
from sqlalchemy import text

from db import db_session, engine
from foms.api.orders import field_update as old
from foms.areas.order_field.routes import api as new_api
from foms.areas.order_field.service import field_update
from foms.areas.order_field.service.field_values import ORDER_UPDATE_ALLOWED_FIELDS
from foms.core.area import one_job
from foms.core.company import current_company
from foms.services import kakao_alimtalk
from foms.services.erp_display import clean_dict_like_name
from foms.services.notifications import installer_notices
from foms.services.orders import (
    as_assignees,
    drawing_fix_marks,
    manager_names,
    order_field_change_writer,
    stage_override,
)
from foms.services.partners import notify as partner_notify
from foms.services.shipment import main_installers
from models import Base
from tests.areas.order_field import test_same_f1a as base
from tests.areas.order_field.test_same_f1a import (
    NEW_HOMES,
    OVERRIDE,
    logged,
    open_as,
    plain,
    sent,
)
from tests.support.new_names import name_in

FIRST_ORDER, FIRST_USER = 1_080_001, 980_001
Both = Callable[[Callable[["Desk"], Any]], tuple[Any, dict[str, list[str]], list[Any]]]

#: 칸마다 넣어 보는 값 — 맞는 값 · 빈 값 · 이상한 값.
VALUES: dict[str, tuple[Any, Any, Any]] = {
    "manager_name": ("홍길동, 김철수", "", {"name": "이영희"}),
    "scheduled_date": ("2026-09-01", "", "2026-09-01, 2026-09-03"),
    "status": ("MEASURE", "", "엉터리"),
    "shipping_scheduled_date": ("2026-09-02", "", "내일"),
    "completion_date": ("2026-09-10", "", "언젠가"),
    "measurement_completed": (True, None, "예"),
    "regional_sales_order_upload": (True, None, "true"),
    "regional_blueprint_sent": (True, None, "true"),
    "regional_order_upload": (True, None, "true"),
    "regional_cargo_sent": (True, None, "true"),
    "regional_construction_info_sent": (True, None, "true"),
    "as_received_date": ("2026-08-20", "", "2026-13-45"),
    "as_completed_date": ("2026-08-24", "", "엉터리"),
    "as_visit_date": ("2026-08-22", "", "2026-13-45"),
    "as_visit_availability": ({"days": "weekday", "time": "am", "note": "벨 누르기"}, None, "아무 때나"),
    "as_pending": (True, "", "false"),
    "as_blueprint": (True, "", "false"),
    "sales_delivery": (True, "", "false"),
    "measurement_date": ("2026-08-15", "", "8월 15일"),
    "regional_memo": ("현관 앞에 둔다", "", 123),
    "construction_type": ("하우드", "", "엉터리"),
    "is_cabinet": (True, False, "y"),
    "construction_workers": (["홍길동", "김철수"], [], "이영희"),
}


class Desk(base.Desk):
    """앞 몫의 자리에, 저장 뒤에 나가는 바깥 일(알림톡 · 협력사 · 기사 배정)을 적는 것을 더했다."""

    def __init__(self, app: Flask, is_new: bool, patch: pytest.MonkeyPatch) -> None:
        super().__init__(app, is_new, patch)
        self.next_order, self.next_user = FIRST_ORDER, FIRST_USER
        #: 열쇠 머리글을 읽은 횟수(새 코드만 센다).
        self.key_reads = 0
        # 알림톡은 원래 자리만 바꾼다. 새 코드가 그 자리까지 가는지도 함께 본다.
        patch.setattr(kakao_alimtalk, "maybe_send_measure_alimtalk", lambda order_id: self.out.append(("알림톡", order_id)))
        self.swap(partner_notify, "notify_partner_as_visit", lambda _db, order: self.out.append(("협력사", order.id)))
        self.swap(installer_notices, "notify_installer_assigned",
                  lambda _db, order, names, **more: self.out.append(("기사 배정", order.id, list(names), more)))

    def swap(self, home: Any, name: str, stand_in: Any) -> None:
        """원래 자리와, 옛 · 새 모듈이 맨 위에서 묶어 둔 같은 이름을 모두 바꾼다."""
        self.patch.setattr(home, name_in(home, name), stand_in)
        for bound in (old,) if not self.is_new else NEW_HOMES:
            if hasattr(bound, here := name_in(bound, name)):
                self.patch.setattr(bound, here, stand_in)

    def press(self, actor: Any, order_id: Any, field: str, value: Any, key: str | None = None, **more: Any) -> tuple[Any, int]:
        return self.send(actor, {"order_id": order_id, "field": field, "value": value, **more}, key)

    def send(self, actor: Any, body: dict[str, Any], key: str | None = None) -> tuple[Any, int]:
        """본문을 그대로 보내고 ``(본문, 상태 번호)`` 를 돌려준다."""
        db_session.remove()
        code = (new_api if self.is_new else old).update_order_field_response
        headers = {"Idempotency-Key": key} if key else {}
        with self.app.test_request_context("/api/update_order_field", method="POST", json=body, headers=headers), \
                one_job(), base._Watch(self.log, base.plain):
            if actor is not None:
                session["user_id"], session["username"] = actor.id, actor.username
            response = base._answer(code(clean_dict_like_name=clean_dict_like_name))
        self.out.append("— 요청 끝 —")
        self.log.append(f"끝나고 남은 것 {plain(list(db_session.new))}" if db_session.new else "남은 것 없음")
        db_session.commit()
        return response.get_json(), response.status_code


@pytest.fixture
def both(app: Flask) -> Iterator[Both]:
    """이야기를 옛 코드 · 새 코드로 돌려 답 · 모든 표의 줄 · 나간 것 · SQL 차례 · 커밋 자리가 같은지 본다."""
    with engine.connect() as conn:
        before = {t.name for t in Base.metadata.sorted_tables if conn.execute(t.select().limit(1)).first()}

    def run(story: Callable[[Desk], Any]) -> tuple[Any, dict[str, list[str]], list[Any]]:
        seen = []
        for is_new in (False, True):
            base._empty_tables({t.name for t in Base.metadata.sorted_tables} - before)
            with pytest.MonkeyPatch.context() as patch:
                desk = Desk(app, is_new, patch)
                answers = story(desk)
            seen.append((answers, desk.rows(), desk.out, desk.log))
        for was, now in zip(seen[0], seen[1], strict=True):
            assert plain(now) == plain(was)
        return seen[1][0], seen[1][1], seen[1][2]

    yield run


def statuses(answers: list[tuple[Any, int]]) -> list[int]:
    return [status for _, status in answers]


def test_table_covers_every_field_and_log_name(app: Flask) -> None:
    assert set(VALUES) == set(ORDER_UPDATE_ALLOWED_FIELDS)
    assert field_update.logger is app.logger and field_update.logger.name == "app"


#: 칸마다 ERP 주문에 [맞는 값 · 같은 값 또 · 빈 값 · 이상한 값], 이어서 ERP 가 아닌 주문에 같은 넷을 넣은 답의 번호.
EXPECTED: dict[str, list[int]] = {
    "as_completed_date": [409, 409, 200, 400] * 2,  # 연 AS 가 없는 주문은 완료할 수 없고, 비우기는 된다
    "as_visit_availability": [200, 200, 200, 409] * 2,
    "as_visit_date": [200, 200, 200, 400] * 2,
    "construction_type": [409, 409, 200, 409] * 2,  # 지방 주문이 아니면 빈 값만 받는다
    "manager_name": [200] * 7 + [500],
    **{name: [200, 200, 200, 500] * 2 for name in (
        "is_cabinet", "measurement_completed", "regional_blueprint_sent", "regional_cargo_sent",
        "regional_construction_info_sent", "regional_order_upload", "regional_sales_order_upload")},
}


@pytest.mark.parametrize("field", sorted(VALUES))
def test_each_field_takes_good_empty_and_odd_values(both: Both, field: str) -> None:
    good, empty, odd = VALUES[field]

    def story(desk: Desk) -> Any:
        office = desk.user()
        orders = [desk.order("RECEIVED", doc={"parties": {"manager": {"name": "이영희"}}}), desk.order(erp=False, status="RECEIVED")]
        return [desk.press(office, number, field, value) for number in orders for value in (good, good, empty, odd)]

    answers, rows, out = both(story)
    assert statuses(answers) == EXPECTED.get(field, [200] * 8), str(statuses(answers))
    assert out.count("— 요청 끝 —") == 8 and "orders" in rows


def test_refused_before_anything_is_written(both: Both) -> None:
    def story(desk: Desk) -> Any:
        office, shipper, guest = desk.user(), desk.user(team="SHIPMENT"), desk.user(team=None, role="VIEWER")
        ghost = SimpleNamespace(id=FIRST_USER + 500, username="없는 사람")
        order = desk.order("RECEIVED")
        return [desk.press(office, FIRST_ORDER + 500, "regional_memo", "가"), desk.send(office, {}),
                desk.send(None, {"order_id": order, "field": "regional_memo", "value": "가"}),
                desk.press(ghost, order, "regional_memo", "가"),
                desk.press(shipper, order, "measurement_date", "2026-08-15"),
                desk.press(guest, order, "scheduled_date", "2026-09-01"),
                desk.press(guest, order, "regional_memo", "가"),
                desk.press(office, order, "address", "부산"), desk.send(office, {"order_id": order}),
                desk.send(office, {"order_id": order, "field_name": "regional_memo", "new_value": "다른 이름으로"}),
                desk.send(office, {"order_id": order, "field": "regional_memo", "value": None,
                                   "field_name": "address", "new_value": "안 읽는다"})]

    answers, rows, _ = both(story)
    assert statuses(answers) == [404, 404, 401, 401, 403, 403, 403, 400, 400, 200, 200]
    assert answers[0][0] == {"success": False, "message": "유효하지 않은 주문입니다."}
    assert answers[2][0] == answers[3][0] == {"success": False, "message": "로그인이 필요합니다."}
    brands = ", ".join(brand.label for brand in current_company().brands)
    assert brands and answers[4][0] == answers[5][0] == {
        "success": False, "message": f"실측일/시공일 수정 권한이 없습니다. (영업, {brands}, CS팀만 가능)"}
    assert answers[6][0] == {"success": False, "message": "이 작업을 수행할 권한이 없습니다."}
    assert [body["message"] for body, _ in answers[7:9]] == ["허용되지 않은 필드입니다: address", "허용되지 않은 필드입니다: None"]
    assert len(rows["order_field_changes"]) == 2 and len(rows["security_logs"]) == 2


def test_admin_override_is_judged_first(both: Both) -> None:
    def story(desk: Desk) -> Any:
        office, admin = desk.user(), desk.user(team=None, role="ADMIN")
        order, gone = desk.order("RECEIVED"), desk.order("RECEIVED")
        draft = desk.order("RECEIVED", status="DRAFT")
        with engine.begin() as conn:
            conn.execute(text("UPDATE orders SET deleted_at = '2026-08-01 00:00:00' WHERE id = :id"), {"id": gone})
        return [desk.press(office, order, "regional_memo", "가", **OVERRIDE),
                desk.press(admin, order, "regional_memo", "가", admin_override=True),
                desk.press(admin, order, "regional_memo", "가", admin_override=[1]),
                desk.press(admin, order, "regional_memo", "가", **OVERRIDE),
                desk.press(admin, gone, "regional_memo", "가", **OVERRIDE),
                desk.press(admin, gone, "regional_memo", "가"),
                desk.press(office, draft, "status", "MEASURE"), desk.press(admin, draft, "status", "MEASURE", **OVERRIDE),
                desk.press(office, draft, "regional_memo", "가")]

    answers, rows, _ = both(story)
    assert statuses(answers) == [403, 422, 400, 200, 404, 200, 409, 409, 200]
    assert [body.get("code") for body, _ in answers[:3]] == ["ADMIN_ONLY", "REASON_REQUIRED", "ADMIN_OVERRIDE_SHAPE"]
    assert answers[4][0] == {"success": False, "code": "NOT_FOUND", "message": "삭제된 주문입니다. 휴지통에서 먼저 복구하세요."}
    # 거절된 뚫기 시도 셋은 감사 기록에만 남는다
    assert sum("orders.update_order_field" in line for line in rows["security_logs"]) == 3
    assert sum("ORDER_FIELD_UPDATED" in line for line in rows["security_logs"]) == 3


def test_stage_gates_open_only_for_an_override(both: Both) -> None:
    def story(desk: Desk) -> Any:
        office, admin = desk.user(), desk.user(team=None, role="ADMIN")
        answers = []
        for stage, target in (("RECEIVED", "PRODUCTION"), ("CONSTRUCTION", "MEASURE"), ("DRAWING", "CONFIRM"),
                              ("PRODUCTION", "CONSTRUCTION")):
            # 공정 칸을 하나만 켠 주문은 검수까지 끝나야 시공으로 간다
            order = desk.order(stage, doc={"production": {"steps": [{"key": "cut", "done": True}]}})
            answers += [desk.press(office, order, "status", target), desk.press(admin, order, "status", target),
                        desk.press(admin, order, "status", target, key=f"문-{stage}", **OVERRIDE)]
        return answers

    answers, rows, _ = both(story)
    assert statuses(answers) == [403, 403, 200, 403, 403, 200, 409, 409, 200, 409, 409, 200]
    assert answers[6][0]["code"] == "COMMAND_REQUIRED" and answers[9][0]["success"] is False
    events = [line for line in rows["order_events"] if "ADMIN_OVERRIDE" in line]
    assert len(events) == 4 and all("orders.update_order_field" in line for line in events)
    assert [gate for gate in ("OVERRIDE_BLOCK", "COMMAND_REQUIRED", "STEPS_INCOMPLETE") if any(gate in line for line in events)] \
        == ["OVERRIDE_BLOCK", "COMMAND_REQUIRED", "STEPS_INCOMPLETE"]
    assert sum("ORDER_STATUS_CHANGED" in line for line in rows["security_logs"]) == 4, plain(rows["security_logs"])


def test_status_moves_through_stage_and_logistics_paths(both: Both) -> None:
    def story(desk: Desk) -> Any:
        office, shipper = desk.user(), desk.user(team="SHIPMENT")
        fresh, site, done = desk.order("RECEIVED"), desk.order("CONSTRUCTION"), desk.order("COMPLETED")
        held = desk.order("PRODUCTION", status="ON_HOLD")
        service = desk.order("CONSTRUCTION", status="AS_RECEIVED", as_axis_status="RECEIVED", doc=open_as())
        plain_order = desk.order(erp=False, status="RECEIVED")
        stuck = desk.order("CONSTRUCTION")
        answers = [desk.press(office, fresh, "status", "MEASURE", key="k-1"),
                   desk.press(office, fresh, "status", "MEASURE", key="k-1"),
                   desk.press(office, fresh, "status", "MEASURE"),
                   desk.press(office, fresh, "status", "DRAWING", idempotency_key="b-1"),
                   desk.press(shipper, site, "status", "SCHEDULED", key="k-2"),
                   desk.press(shipper, site, "status", "SCHEDULED", key="k-2"),
                   desk.press(office, site, "status", "SHIPPED_PENDING"), desk.press(office, site, "status", "MEASURED"),
                   desk.press(shipper, site, "status", "CS"), desk.press(office, site, "status", "CS"),
                   desk.press(office, done, "status", "SCHEDULED"),
                   desk.press(office, held, "status", "CONSTRUCTION"), desk.press(office, held, "status", "SCHEDULED"),
                   desk.press(office, service, "status", "SCHEDULED"), desk.press(office, service, "status", "CS"),
                   *[desk.press(office, plain_order, "status", value) for value in ("SCHEDULED", "COMPLETED", "MEASURE")]]
        desk.swap(old, "items_gate_blocks_locked", lambda *_a: True)
        return [*answers, desk.press(office, stuck, "status", "CS")]

    answers, rows, out = both(story)
    assert statuses(answers) == [200, 200, 200, 200, 200, 200, 200, 200, 403, 200, 409, 200, 200, 200, 200, 200, 200, 200, 409]
    by_id = {int(line.split("'id': ")[1].split(",")[0]): line for line in rows["orders"]}
    assert "'status': 'DRAWING'" in by_id[FIRST_ORDER] and "'erp_stage_code': 'DRAWING'" in by_id[FIRST_ORDER]
    assert "'erp_stage_code': 'CS'" in by_id[FIRST_ORDER + 1]
    # 열린 AS 가 있으면 단계만 옮기고 상태 글은 AS 표시 그대로다
    assert "'status': 'AS_RECEIVED'" in by_id[FIRST_ORDER + 4] and answers[14][0]["success"] is True
    assert "'status': 'MEASURE'" in by_id[FIRST_ORDER + 5] and "'erp_stage_code': 'CONSTRUCTION'" in by_id[FIRST_ORDER + 6]
    assert rows["order_events"] and sent(out, "모두")


def test_wrong_values_roll_back_and_are_logged(both: Both, caplog: pytest.LogCaptureFixture) -> None:
    def story(desk: Desk) -> Any:
        office = desk.user()
        local, far = desk.order("RECEIVED"), desk.order("RECEIVED", is_regional=True)
        caplog.clear()
        with caplog.at_level(logging.WARNING):
            answers = [desk.press(office, local, "construction_type", "엉터리"),
                       desk.press(office, local, "construction_type", "하우드"),
                       desk.press(office, far, "construction_type", ""), desk.press(office, far, "construction_type", None),
                       desk.press(office, far, "construction_type", "하우드"), desk.press(office, far, "construction_type", "협력사"),
                       desk.press(office, local, "as_visit_availability", {"days": "매일"}),
                       desk.press(office, local, "as_visit_availability", {"days": "weekend", "time": "밤"}),
                       desk.press(office, local, "as_visit_date", "모레")]

            def boom(*_a: Any, **_k: Any) -> None:
                raise RuntimeError("터짐")
            desk.swap(order_field_change_writer, "record_field_changes", boom)
            answers.append(desk.press(office, local, "regional_memo", "남지 않는다"))
        return answers, logged(caplog)

    (answers, lines), rows, out = both(story)
    assert statuses(answers) == [409, 409, 409, 409, 200, 200, 409, 409, 400, 500]
    assert [body["message"] for body, _ in answers[:4]] == [
        "시공 구분은 하우드 시공 또는 협력사 시공만 가능합니다.", "비지방 주문에는 지방주문 구분을 저장할 수 없습니다.",
        "지방주문 구분(하우드/협력사)을 선택해주세요.", "지방주문 구분(하우드/협력사)을 선택해주세요."]
    assert answers[8][0] == {"success": False, "message": "방문일 형식이 올바르지 않습니다. (YYYY-MM-DD)"}
    assert answers[9][0] == {"success": False, "message": "저장하지 못했습니다. 잠시 뒤 다시 해 주세요."}
    assert ("app", "WARNING", f"주문 #{FIRST_ORDER} 필드 업데이트 중단: 가능 요일 값이 올바르지 않습니다.", False) in lines
    assert ("app", "ERROR", f"주문 #{FIRST_ORDER} 필드 업데이트 실패: 터짐", True) in lines
    assert sum(line[1] == "WARNING" and "필드 업데이트 중단" in line[2] for line in lines) == 6
    assert "남지 않는다" not in str(rows) and len(rows["order_field_changes"]) == 2 and out.count("— 요청 끝 —") == 10


def test_jobs_after_commit_go_out_in_the_old_order(both: Both) -> None:
    def story(desk: Desk) -> Any:
        office = desk.user()
        order = desk.order("CONSTRUCTION", doc={"shipment": {"construction_workers": ["홍길동"]}})
        plain_order = desk.order(erp=False, status="RECEIVED")
        return [desk.press(office, order, "measurement_date", "2026-08-15"),
                desk.press(office, order, "as_visit_date", "2026-08-22"), desk.press(office, order, "as_visit_date", ""),
                desk.press(office, order, "construction_workers", ["홍길동", "김철수"]),
                desk.press(office, order, "scheduled_date", "2026-09-01"), desk.press(office, order, "scheduled_date", "2026-09-05"),
                desk.press(office, order, "as_received_date", "2026-08-20"), desk.press(office, order, "as_pending", True),
                desk.press(office, order, "as_received_date", ""),
                desk.press(office, plain_order, "measurement_date", "2026-08-15"),
                desk.press(office, plain_order, "construction_workers", ["이영희"]),
                desk.press(office, plain_order, "as_visit_date", "2026-08-22")]

    answers, rows, out = both(story)
    assert statuses(answers) == [200] * 12
    assert sent(out, "알림톡") == [("알림톡", FIRST_ORDER), ("알림톡", FIRST_ORDER + 1)]
    assert sent(out, "협력사") == [("협력사", FIRST_ORDER), ("협력사", FIRST_ORDER + 1)]
    # ERP 가 아닌 주문의 시공자 칸은 아무것도 쓰지 않아 배정 알림도 없다
    assert sent(out, "기사 배정") == [("기사 배정", FIRST_ORDER, ["김철수"], {"actor_user_id": FIRST_USER})]
    assert out.index(("알림톡", FIRST_ORDER)) < out.index("— 요청 끝 —")
    assert "방문일 확정: 2026-08-22" in str(rows["orders"]) and "방문일 취소" in str(rows["orders"])


def test_helpers_are_called_with_the_old_values(both: Both) -> None:
    """남의 함수에 넘기는 값(고치기 전 내용 · 옛 상태 · 아이디 · 문을 보는 차례)이 옛것과 같다."""
    def story(desk: Desk) -> Any:
        def note(home: Any, name: str, show: Callable[..., Any]) -> None:
            real = getattr(home, name)
            desk.swap(home, name, lambda *a, **k: (desk.out.append((name, plain(show(*a, **k)))), real(*a, **k))[1])

        note(stage_override, "requires_privileged_override", lambda stage, value: (stage, value))
        note(drawing_fix_marks, "release_on_stage_exit", lambda _db, order, _doc, **more: (order, more["from_stage"], more["to_stage"]))
        note(main_installers, "keep_main_on_change", lambda before, after: (before.get("shipment"), after.get("shipment")))
        note(manager_names, "normalize_manager_party", lambda doc: doc["parties"]["manager"])
        note(as_assignees, "note_assign_on_change", lambda _before, _after, **more: (more["by_id"], more["by"], more["via"]))
        home = base.new_effects if desk.is_new else old
        desk.swap(home, "_invalidate_field_update_caches", lambda order, field, was: desk.out.append(("캐시", order.id, field, was)))
        nameless = desk.user(name="")
        order = desk.order("PRODUCTION", doc={"shipment": {"construction_workers": ["홍길동"]}, **open_as()})
        return [desk.press(nameless, order, "manager_name", "{'name': '홍길동'}, 김철수"),
                desk.press(nameless, order, "construction_workers", ["이영희"]),
                desk.press(nameless, desk.order("CONSTRUCTION"), "status", "SCHEDULED"),
                desk.press(nameless, order, "status", "엉터리")]

    answers, rows, out = both(story)
    assert [name for name, *_ in out if name == "requires_privileged_override"] != []
    assert ("캐시", FIRST_ORDER, "manager_name", "PRODUCTION") in out
    assert any(line[0] == "keep_main_on_change" for line in out) and any(line[0] == "normalize_manager_party" for line in out)
    assert ("note_assign_on_change", plain((FIRST_USER, f"same-f1a-{FIRST_USER}", "as_tab"))) in out
    # 물류 보드의 값은 단계 문을 보지 않는다
    assert [line[1] for line in out if line[0] == "requires_privileged_override"] == [plain(("PRODUCTION", "엉터리"))]
    assert ("캐시", FIRST_ORDER, "status", "PRODUCTION") in out and statuses(answers) == [200] * 4


def test_key_header_is_read_only_when_a_stage_moves(app: Flask) -> None:
    """머리글을 읽는 함수는 옛 코드가 머리글을 읽던 자리(단계를 옮기기 직전)에서만 불린다."""
    with engine.connect() as conn:
        before = {t.name for t in Base.metadata.sorted_tables if conn.execute(t.select().limit(1)).first()}
    base._empty_tables({t.name for t in Base.metadata.sorted_tables} - before)
    with pytest.MonkeyPatch.context() as patch:
        desk = Desk(app, True, patch)
        office = desk.user()
        order = desk.order("RECEIVED")
        reads: list[str] = []

        def read() -> str:
            reads.append("읽음")
            return "k-9"

        def ask(body: dict[str, Any]) -> tuple[dict[str, Any], int]:
            db_session.remove()
            with app.test_request_context("/api/update_order_field", method="POST"), one_job():
                answer = field_update.update_order_field_from_payload(
                    body, office.id, office.username, clean_dict_like_name=clean_dict_like_name, read_key_header=read)
            db_session.commit()
            return answer

        assert ask({"order_id": order + 9, "field": "status", "value": "MEASURE"})[1] == 404 and not reads
        assert ask({"order_id": order, "field": "regional_memo", "value": "가"})[1] == 200 and not reads
        assert ask({"order_id": order, "field": "status", "value": "PRODUCTION"})[1] == 403 and not reads
        body, status = ask({"order_id": order, "field": "status", "value": "MEASURE"})
        assert (status, body["success"], reads) == (200, True, ["읽음"]) and isinstance(body, dict)
    base._empty_tables({t.name for t in Base.metadata.sorted_tables} - before)
