"""주문 한 건의 단계를 바꾸는 주소가 옛 코드와 같은지, 같은 자료를 두 번 만들어 차례로 보내 본다."""

from __future__ import annotations

import datetime
import logging
from collections.abc import Callable, Iterator
from typing import Any

import pytest
from flask import g, session

from db import db_session, engine
from foms.api.cs import complete as old_complete
from foms.api.orders import status as old_status
from foms.api.orders import status_common as old_common
from foms.api.orders import status_logistics as old_logistics
from foms.areas.order_rules.service.transition_commands import TransitionError
from foms.areas.order_stage.routes import status as new_views
from foms.areas.order_stage.service import status as new_status
from foms.areas.order_stage.service import status_common as new_common
from foms.areas.order_stage.service import status_logistics as new_logistics
from foms.core.area import one_job
from foms.services.orders.status_constants import STATUS
from models import Base, Order, User
from tests.areas.order_quest.conftest import _empty_tables, _Watch, plain
from tests.support.item_construction_seed import seed_sd

FIRST_ORDER, FIRST_USER, MISSING = 1_030_001, 930_001, 1_039_999
ONE, MANY = "orders.update_order_status", "orders.bulk_update_order_status"
STAGES = ["RECEIVED", "MEASURE", "DRAWING", "CONFIRM", "PRODUCTION", "CONSTRUCTION", "CS", "COMPLETED"]
PUNCH = {"admin_override": True, "override_reason": "급한 납기"}
HELD = {"stage": "MEASURE", "hold": {"active": True, "reason": "시험"}}
OPEN_AS = {"as_lifecycle": {"status": "RECEIVED"}}
HALF_MADE = {"production": {"steps": [{"key": "cut", "done": True}]}}


def _without_switch_read(log: list[str]) -> list[str]:
    """스위치 값을 읽고 닫는 두 줄을 뺀다. 잠깐 기억해 두고 쓰는 값이라 읽는 때가 들쭉날쭉하다."""
    kept: list[str] = []
    lines = iter(log)
    for line in lines:
        if "FROM system_settings" in line and "area_switches" in line:
            assert next(lines) == "되돌리기"
        else:
            kept.append(line)
    return kept


class Desk:
    """주문과 사람을 심고 단계를 바꾸는 자리. 옛 주소와 새 주소가 같은 번호를 쓴다."""

    def __init__(self, app: Any, is_new: bool, patch: pytest.MonkeyPatch, caplog: Any) -> None:
        self.app, self.is_new, self.patch, self.caplog = app, is_new, patch, caplog
        self.next_order, self.next_user = FIRST_ORDER, FIRST_USER
        self.log: list[str] = []

    @property
    def status_module(self) -> Any:
        return new_status if self.is_new else old_status

    @property
    def logistics_module(self) -> Any:
        return new_logistics if self.is_new else old_logistics

    def user(self, role: str = "ADMIN", active: bool = True) -> int:
        number, self.next_user = self.next_user, self.next_user + 1
        db_session.add(User(id=number, username=f"same-t1a-{number}", password="x", name="작업자", role=role,
                            team="CS", is_active=active))
        db_session.commit()
        return number

    def order(self, stage: str = "MEASURE", *, status: str | None = None, workflow: dict | None = None,
              columns: dict | None = None, **doc: Any) -> int:
        number, self.next_order = self.next_order, self.next_order + 1
        values = {"received_date": "2026-01-01", "customer_name": "손님", "phone": "010-0000-0000",
                  "address": "서울", "product": "장", "status": status or stage, "erp_stage_code": stage,
                  "is_erp_order": True, "structured_data": {"workflow": workflow or {"stage": stage}, **doc}}
        db_session.add(Order(id=number, **{**values, **(columns or {})}))
        db_session.commit()
        return number

    def ask(self, body: Any = None, *, user: int | None, raw: str | None = None, key: str | None = None,
            view: str = ONE) -> tuple[int, dict]:
        """한 번 보내고 ``(번호, 본문)`` 을 준다. 답 글자 · 머리글 · SQL · 커밋 자리 · 기록 글도 적어 둔다."""
        db_session.remove()
        sent = {"json": body} if raw is None else {"data": raw, "content_type": "application/json"}
        headers = {"Idempotency-Key": key} if key else None
        go = getattr(new_views, view.split(".")[1]) if self.is_new else self.app.view_functions[view]
        with (self.app.test_request_context("/x", method="POST", headers=headers, **sent), one_job(),
              _Watch(self.log), self.caplog.at_level(logging.WARNING)):
            session["user_id"] = user
            g.current_user = db_session.get(User, user) if user else None
            db_session.rollback()
            self.log.append("보냄")
            self.caplog.clear()
            got = self.app.make_response(go())
        self.log += [got.get_data(as_text=True), str(sorted(got.headers.items()))]
        self.log += [f"{r.name} {r.levelname} {r.getMessage()} {bool(r.exc_info)}" for r in self.caplog.records]
        self.log.append(f"남은 것 {plain(list(db_session.new))} {plain(list(db_session.dirty))}")
        db_session.rollback()
        return got.status_code, got.get_json(silent=True) or {}

    def move(self, order_id: int, to: str, *, user: int | None = None, key: str | None = None,
             **more: Any) -> tuple[int, dict]:
        return self.ask({"order_id": order_id, "status": to, **more}, user=user or self.user(), key=key)

    def saved(self, order_id: int) -> Order:
        db_session.expire_all()
        return db_session.get(Order, order_id)

    def rows(self) -> dict[str, list[str]]:
        """모든 표의 모든 줄(사건 · 감사 · 영수증 · 바깥 일 상자까지)."""
        db_session.remove()
        with engine.connect() as conn:
            found = {t.name: [plain(dict(r._mapping)) for r in conn.execute(t.select())]
                     for t in Base.metadata.sorted_tables}
        return {name: rows for name, rows in found.items() if rows}


Both = Callable[[Callable[[Desk], Any]], tuple[Any, dict[str, list[str]], list[str]]]


@pytest.fixture
def both(app: Any, caplog: pytest.LogCaptureFixture) -> Iterator[Both]:
    """이야기를 옛 주소 · 새 주소로 돌려 답 · 모든 표의 줄 · SQL 차례 · 커밋 자리 · 기록 글을 견준다."""
    with engine.connect() as conn:
        before = {t.name for t in Base.metadata.sorted_tables if conn.execute(t.select().limit(1)).first()}
    empty = {t.name for t in Base.metadata.sorted_tables} - before

    def run(story: Callable[[Desk], Any]) -> tuple[Any, dict[str, list[str]], list[str]]:
        seen = []
        for is_new in (False, True):
            _empty_tables(empty)
            with pytest.MonkeyPatch.context() as patch:
                desk = Desk(app, is_new, patch, caplog)
                answers = story(desk)
            seen.append((answers, desk.rows(), _without_switch_read(desk.log)))
        for was, now in zip(seen[0], seen[1], strict=True):
            assert plain(now) == plain(was)
        return seen[1]

    yield run
    _empty_tables(empty)


# ── 단계 쌍 ───────────────────────────────────────────────────────────


@pytest.mark.parametrize("punch", [{}, PUNCH], ids=["그냥", "뚫기"])
@pytest.mark.parametrize("target", list(STATUS))
@pytest.mark.parametrize("start", STAGES)
def test_every_stage_pair(both: Both, start: str, target: str, punch: dict) -> None:
    (code, body), rows, _ = both(lambda d: d.move(d.order(start), target, **punch))
    assert code in ((200, 409) if punch else (200, 403, 409)), body
    if code == 200 and start != target:
        assert "order_events" in rows and "security_logs" in rows


@pytest.mark.parametrize("target", ["DRAWING", "MEASURED", "AS_RECEIVED", "COMPLETED"])
def test_plain_steps_write(both: Both, target: str) -> None:
    """바로 다음 단계 · 물류 · AS 는 그냥도 써지고, 완료는 CS 완료 길로 안내한다."""
    (code, body), _, _ = both(lambda d: d.move(d.order("MEASURE" if target != "COMPLETED" else "CS"), target))
    assert (code, body.get("code")) == ((409, "USE_CS_COMPLETE") if target == "COMPLETED" else (200, None))


ORDERS: dict[str, tuple[dict[str, Any], str, int]] = {
    "비 ERP": ({"columns": {"is_erp_order": False, "structured_data": None}}, "COMPLETED", 200),
    "비 ERP 초안 글": ({"columns": {"is_erp_order": False, "structured_data": None}, "status": "DRAFT"}, "MEASURE", 200),
    "초안": ({"status": "DRAFT"}, "MEASURE", 409),
    "보류 중": ({"workflow": HELD}, "DRAWING", 200),
    "휴지통": ({"columns": {"deleted_at": datetime.datetime(2026, 1, 2)}}, "DRAWING", 200),
    "AS 열림 · 물류 목표": ({"status": "AS_RECEIVED", **OPEN_AS}, "SCHEDULED", 200),
    "AS 열림 · 본 단계 목표": ({"status": "AS_RECEIVED", **OPEN_AS}, "DRAWING", 200),
    "AS 접수일이 이미 있음": ({"columns": {"as_received_date": "2026-01-05"}}, "AS_RECEIVED", 200),
    "물류 표시가 남음": ({"status": "SCHEDULED", "workflow": {"stage": "MEASURE", "logistics_status": "SCHEDULED"}},
                  "DRAWING", 200),
    "같은 물류 값": ({"stage": "CONSTRUCTION", "status": "SCHEDULED"}, "SCHEDULED", 200),
    "완료에 물류 값": ({"stage": "COMPLETED"}, "SCHEDULED", 409),
    "공정 덜 끝남": ({"stage": "PRODUCTION", **HALF_MADE}, "CONSTRUCTION", 409),
    "제품 시공이 남음": ({"stage": "CONSTRUCTION", **{k: v for k, v in seed_sd("CONSTRUCTION", "partial").items()
                                              if k != "workflow"}}, "CS", 409),
    "단계 글이 없음": ({"workflow": {"stage": ""}, "status": "RECEIVED"}, "ON_HOLD", 200),
}


@pytest.mark.parametrize("name", list(ORDERS))
def test_odd_orders(both: Both, name: str) -> None:
    made, target, want = ORDERS[name]
    (code, body), _, _ = both(lambda d: d.move(d.order(**made), target))
    assert code == want, body


@pytest.mark.parametrize("name", list(ORDERS))
def test_odd_orders_punched(both: Both, name: str) -> None:
    """뚫어도 초안 · 휴지통 · 남은 제품은 못 넘는다."""
    made, target, _ = ORDERS[name]
    (code, body), _, _ = both(lambda d: d.move(d.order(**made), target, **PUNCH))
    want = {"초안": 409, "휴지통": 404, "제품 시공이 남음": 409, "완료에 물류 값": 409}.get(name, 200)
    assert code == want, body


def test_as_flag_is_kept(both: Both) -> None:
    def story(d: Desk) -> Any:
        made = d.order(status="AS_RECEIVED", **OPEN_AS)
        answer = d.move(made, "DRAWING")
        return answer, d.saved(made).status, d.saved(made).structured_data["workflow"]["stage"]

    ((code, body), status, stage), _, _ = both(story)
    assert (code, body["new_status"], body["stage"], body["as_overlay_kept"]) == (
        200, "AS_RECEIVED", "DRAWING", "AS_RECEIVED")
    assert (status, stage) == ("AS_RECEIVED", "DRAWING")


def test_punched_completion(both: Both) -> None:
    """뚫은 완료는 CS 완료 서비스를 거치고 뚫은 문을 이력에 남긴다."""
    (code, body), rows, _ = both(lambda d: d.move(d.order("CS"), "COMPLETED", key="done-1", **PUNCH))
    assert (code, body["status_display"]) == (200, "완료")
    assert any("USE_CS_COMPLETE" in row for row in rows["order_events"])
    assert any("done-1" in row for row in rows["order_mutation_receipts"])


def test_completion_service_refusal(both: Both) -> None:
    """완료 서비스가 막으면 그 답을 그대로 준다. 같은 열쇠를 다른 본문으로 다시 쓴 때다."""
    def story(d: Desk) -> Any:
        user, made = d.user(), d.order("CS")
        first = d.move(made, "COMPLETED", user=user, key="k", **PUNCH)
        order = d.saved(made)
        order.status, order.structured_data = "CS", {"workflow": {"stage": "CS"}}
        db_session.commit()
        return first, d.move(made, "COMPLETED", user=user, key="k", **{**PUNCH, "override_reason": "다른 까닭"})

    (first, second), _, _ = both(story)
    assert first[0] == 200 and second[0] == 409


# ── 사람과 본문 ───────────────────────────────────────────────────────


@pytest.mark.parametrize("role", ["VIEWER", "STAFF", "MANAGER", "ADMIN", None])
def test_who_asks(both: Both, role: str | None) -> None:
    def story(d: Desk) -> Any:
        return d.ask({"order_id": d.order(), "status": "DRAWING"}, user=d.user(role) if role else None)

    (code, _), rows, _ = both(story)
    assert (code == 200) == (role in ("STAFF", "MANAGER", "ADMIN"))
    assert ("order_events" in rows) == (code == 200)


@pytest.mark.parametrize("role", ["STAFF", "MANAGER", "ADMIN"])
@pytest.mark.parametrize("punch", [PUNCH, {"admin_override": True}, {"admin_override": {}}, {"admin_override": "yes"}])
def test_who_may_punch(both: Both, role: str, punch: dict) -> None:
    (code, _), rows, _ = both(lambda d: d.move(d.order(), "RECEIVED", user=d.user(role), **punch))
    denied = any("ADMIN_OVERRIDE_DENIED" in row for row in rows.get("security_logs", []))
    if punch is PUNCH:
        assert (code == 200, denied) == (role == "ADMIN", role != "ADMIN")


BODIES: dict[str, tuple[dict[str, Any], int]] = {
    "빈 본문": ({"body": {}}, 400),
    "null": ({"raw": "null"}, 400),
    "번호 없음": ({"body": {"status": "DRAWING"}}, 400),
    "단계 없음": ({"body": {"order_id": FIRST_ORDER}}, 400),
    "모르는 단계": ({"body": {"order_id": FIRST_ORDER, "status": "NOWHERE"}}, 400),
    "없는 주문": ({"body": {"order_id": MISSING, "status": "DRAWING"}}, 404),
    "깨진 본문": ({"raw": "{깨짐"}, 500),
    "목록 본문": ({"raw": "[1]"}, 500),
    "목록 단계": ({"body": {"order_id": FIRST_ORDER, "status": ["DRAWING"]}}, 500),
    "사전 번호": ({"body": {"order_id": {"a": 1}, "status": "DRAWING"}}, 500),
}


@pytest.mark.parametrize("name", list(BODIES))
def test_bodies(both: Both, name: str) -> None:
    sent, want = BODIES[name]

    def story(d: Desk) -> Any:
        d.order()
        return d.ask(user=d.user(), **sent)

    (code, _), _, log = both(story)
    assert code == want
    assert any("주문 상태 업데이트 실패" in line for line in log) == (want == 500)


# ── 같은 열쇠로 다시 온 것 ─────────────────────────────────────────────


@pytest.mark.parametrize("target", ["DRAWING", "SCHEDULED"])
@pytest.mark.parametrize("where", ["머리글", "본문", "둘 다", "빈칸", "긴 것"])
def test_same_key_again(both: Both, target: str, where: str) -> None:
    """단계를 되돌려 놓고 같은 열쇠로 다시 보내면 옛것처럼 되풀이로 본다."""
    key, more = {"머리글": ("k-1", {}), "본문": (None, {"idempotency_key": " k-1 "}),
                 "둘 다": ("k-1", {"idempotency_key": "k-2"}), "빈칸": (None, {"idempotency_key": "  "}),
                 "긴 것": ("k" * 90, {})}[where]

    def story(d: Desk) -> Any:
        user, made = d.user(), d.order()
        first = d.move(made, target, user=user, key=key, **more)
        order = d.saved(made)
        order.status, order.structured_data = "MEASURE", {"workflow": {"stage": "MEASURE"}}
        db_session.commit()
        return first, d.move(made, target, user=user, key=key, **more), d.saved(made).status

    (first, second, status), rows, _ = both(story)
    assert first[0] == second[0] == 200
    assert (status == "MEASURE") == (where != "빈칸")
    saved = " ".join(rows["order_mutation_receipts"])
    assert ("k-1'" in saved) == (where in ("머리글", "본문", "둘 다")) and "k-2" not in saved
    assert ("k" * 64 + "'" in saved) == (where == "긴 것")


@pytest.mark.parametrize("target", ["DRAWING", "SCHEDULED"])
def test_same_key_other_body(both: Both, target: str) -> None:
    """같은 열쇠에 다른 본문이면 되감고 409 다."""
    def story(d: Desk) -> Any:
        user, made = d.user(), d.order()
        d.move(made, target, user=user, key="k")
        order = d.saved(made)
        order.status, order.structured_data = "MEASURE", {"workflow": {"stage": "MEASURE"}}
        db_session.commit()
        return d.move(made, target, user=user, key="k", memo="다른 본문")

    (code, _), _, log = both(story)
    assert code == 409 and "되돌리기" in log


# ── 되감는 자리 ───────────────────────────────────────────────────────


def _boom(*_a: Any, **_k: Any) -> Any:
    raise RuntimeError("중간에 멈춤")


@pytest.mark.parametrize("name", ["_sync_erp_stage", "log_access"])
def test_breaks_midway(both: Both, name: str) -> None:
    """커밋 앞에서 나면 아무것도 안 남고, 커밋 뒤 감사에서 나면 단계는 남는다."""
    def story(d: Desk) -> Any:
        made = d.order()
        d.patch.setattr(d.status_module, name, _boom)
        return d.move(made, "AS_RECEIVED"), d.saved(made).status

    ((code, body), status), _, log = both(story)
    assert (code, body["message"]) == (500, "상태를 바꾸지 못했습니다. 잠시 뒤 다시 해 주세요.")
    assert status == ("MEASURE" if name == "_sync_erp_stage" else "AS_RECEIVED")
    assert any("ERROR 주문 상태 업데이트 실패: 중간에 멈춤 True" in line for line in log)


def test_closing_logistics_fails(both: Both) -> None:
    def refuse(*_a: Any, **_k: Any) -> Any:
        raise TransitionError("물류를 못 닫음")

    def story(d: Desk) -> Any:
        d.patch.setattr(d.logistics_module, "close_logistics_before_main", refuse)
        return d.move(d.order(), "DRAWING")

    (code, body), rows, log = both(story)
    assert (code, body["message"]) == (409, "물류를 못 닫음")
    assert "order_events" not in rows and "되돌리기" in log


@pytest.mark.parametrize("name", ["StageConflictError", "TransitionError", "RevisionError", "KeyError"])
def test_error_answers(app: Any, name: str) -> None:
    error = {"StageConflictError": new_common.StageConflictError("stage", expected="MEASURE", actual="DRAWING"),
             "TransitionError": TransitionError("x"), "RevisionError": new_status.RevisionError("x"),
             "KeyError": KeyError("x")}[name]
    with app.test_request_context("/x"):
        was, code = old_common._transition_error_response(error)
    assert new_common.transition_error_response(error) == (was.get_json(), code)
    assert old_status.TransitionError is new_status.TransitionError


@pytest.mark.parametrize("header", [None, "", "  ", " a ", "h" * 70])
@pytest.mark.parametrize("body", [{}, {"idempotency_key": None}, {"idempotency_key": 7}, {"idempotency_key": "b" * 70}])
def test_key_reading(app: Any, header: str | None, body: dict) -> None:

    with app.test_request_context("/x", headers={"Idempotency-Key": header} if header is not None else None):
        was = old_common._idempotency_key(body)
        assert old_complete._idempotency_key(body) == was
    assert new_common.idempotency_key_of(header, body) == was


# ── 여러 건 쪽에서 맞춘 줄 ─────────────────────────────────────────────


@pytest.mark.parametrize("count", [1, 3])
@pytest.mark.parametrize("key", [None, "batch-1"])
@pytest.mark.parametrize("target", ["DRAWING", "SCHEDULED"])
def test_bulk_lines(both: Both, target: str, key: str | None, count: int) -> None:
    """머리글 열쇠는 본 단계 전환만 쓴다. 여러 건이 그 열쇠를 나눠 쓰면 옛것처럼 409 다."""
    def story(d: Desk) -> Any:
        body = {"order_ids": [d.order() for _ in range(count)], "status": target}
        return d.ask(body, user=d.user(), key=key, view=MANY)

    (code, _), rows, _ = both(story)
    shared = key is not None and target == "DRAWING"
    assert code == (409 if shared and count > 1 else 200)
    in_receipts = any("batch-1" in row for row in rows.get("order_mutation_receipts", []))
    assert in_receipts == (shared and count == 1)


@pytest.mark.parametrize("name", ["close_logistics_before_main", "물류 전환", "본 단계 전환"])
def test_bulk_refusals(both: Both, name: str) -> None:
    def refuse(*_a: Any, **_k: Any) -> Any:
        raise TransitionError("막힘")

    def story(d: Desk) -> Any:
        module, spot = {"물류 전환": (d.logistics_module, "transition_order"),
                        "본 단계 전환": (d.status_module, "transition_order")}.get(name, (d.logistics_module, name))
        d.patch.setattr(module, spot, refuse)
        target = "SCHEDULED" if name == "물류 전환" else "DRAWING"
        return d.ask({"order_ids": [d.order()], "status": target}, user=d.user(), view=MANY)

    (code, body), _, log = both(story)
    assert (code, body["message"]) == (409, "막힘") and "되돌리기" in log
