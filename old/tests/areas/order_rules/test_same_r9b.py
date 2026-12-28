"""완료로 보내기 · 시공 끝 · 남은 제품 막기를 다듬은 새 코드가 옛 코드와 같은 답과 기록을 내는지 견준다."""

from __future__ import annotations

import copy
import dataclasses
import datetime
import itertools
from collections.abc import Callable
from types import SimpleNamespace
from typing import Any

import pytest

from foms.areas.order_rules.service import (
    construction_finish as new_finish,
)
from foms.areas.order_rules.service import (
    cs_complete as new_cs,
)
from foms.areas.order_rules.service import (
    items_construction_gate as new_gate,
)
from foms.areas.order_rules.service import (
    transition as new_move,
)
from foms.areas.order_rules.service import (
    transition_commands as new_commands,
)
from foms.areas.order_rules.service.mutation import RevisionConflictError as NewConflict
from foms.areas.order_rules.service.transition_commands import (
    StageConflictError as NewStageConflict,
)
from foms.services.orders import (
    construction_finish_service as old_finish,
)
from foms.services.orders import (
    cs_complete_service as old_cs,
)
from foms.services.orders import (
    items_construction_gate as old_gate,
)
from foms.services.orders import (
    order_transition_service as old_move,
)
from foms.services.orders.revision import RevisionConflictError as OldConflict
from models import (
    DomainSideEffectOutbox,
    Order,
    OrderConstructionAttempt,
    OrderEvent,
    OrderMutationReceipt,
    SecurityLog,
    User,
)
from tests.areas.order_rules.test_same_r3 import CLOCK
from tests.postgres._helpers import pg_session
from tests.support.item_construction_seed import FLAG, seed_sd

ORDER_IDS = itertools.count(800_001)
USER_IDS = itertools.count(805_001)
WHY = SimpleNamespace(reason="관리자 까닭")


def plain_answer(answer: Any) -> Any:
    """옛 답(응답 객체)과 새 답(본문)을 같은 꼴로 편다."""
    if isinstance(answer, tuple) and len(answer) == 2 and hasattr(answer[0], "get_json"):
        return dict(sorted(answer[0].get_json().items())), answer[1]
    if isinstance(answer, tuple) and len(answer) == 2 and isinstance(answer[0], dict):
        return dict(sorted(answer[0].items())), answer[1]
    return answer


class Desk:
    """옛 코드나 새 코드를 같은 주문 위에서 돌리는 자리."""

    def __init__(self, engine: Any, side: str, order: dict[str, Any]) -> None:
        self.cs, self.finish, self.gate = (old_cs, old_finish, old_gate) if side == "old" else (new_cs, new_finish, new_gate)
        self.db = pg_session(engine)
        self.user = User(id=next(USER_IDS), password="x", name="작업자", role="STAFF", is_active=True)
        self.user.username = f"same_r9b_{side}_{self.user.id}"
        self.ids: list[int] = []
        self.db.add(self.user)
        self.db.commit()
        self.user_id = self.user.id
        self.order = self.more(order)

    def more(self, order: dict[str, Any]) -> Order:
        """주문 하나와 지금 시공 차수 하나."""
        stage = order["structured_data"]["workflow"]["stage"]
        row = Order(**{"id": next(ORDER_IDS), "received_date": "2026-01-01", "customer_name": "손님", "phone": "010-0000-0000",
                       "address": "서울", "product": "장", "is_erp_order": True, "erp_stage_code": stage, "status": stage,
                       **copy.deepcopy(order)})
        self.ids.append(row.id)
        self.db.add(row)
        self.db.commit()
        self.db.add(OrderConstructionAttempt(order_id=row.id, legacy_seq=1, status="IN_PROGRESS", is_current=True))
        self.db.commit()
        return row

    def plain(self, value: Any) -> str:
        """주문 번호 · 사람 번호 · 시각을 이름으로 바꾼 글자."""
        shown = str(value).replace(str(self.user_id), "<사람>")
        for at, order_id in enumerate(self.ids):
            shown = shown.replace(str(order_id), f"<주문{at}>")
        return CLOCK.sub("<시각>", shown)

    def close(self, order: Order | None = None, **more: Any) -> Any:
        """완료로 보내고, 막히지 않았으면 커밋한다."""
        asked = {"actor_user": self.user, "actor_user_id": self.user_id, "body": {}, **more}
        answer = plain_answer(self.cs.complete_order_as_cs(self.db, order or self.order, **asked))
        self.db.commit()
        return self.plain(answer)

    def records(self) -> list[Any]:
        """주문 · 시공 차수 · 기록 · 뒷일 상자 · 영수증 · 감사 글."""
        self.db.expire_all()
        orders = self.db.query(Order).filter(Order.id.in_(self.ids)).order_by(Order.id).all()
        tries = self.db.query(OrderConstructionAttempt).filter(OrderConstructionAttempt.order_id.in_(self.ids))
        events = self.db.query(OrderEvent).filter(OrderEvent.order_id.in_(self.ids)).order_by(OrderEvent.id).all()
        effects = self.db.query(DomainSideEffectOutbox).order_by(DomainSideEffectOutbox.id)
        receipts = self.db.query(OrderMutationReceipt).filter_by(actor_user_id=self.user_id).order_by(OrderMutationReceipt.id)
        logs = self.db.query(SecurityLog).filter_by(user_id=self.user_id).order_by(SecurityLog.id)
        return [
            [(o.status, o.erp_stage_code, o.mutation_version, self.plain(o.structured_data)) for o in orders],
            [(t.status, t.is_current, t.completed_at is None, t.completed_by) for t in tries.order_by(OrderConstructionAttempt.order_id)],
            [(e.event_type, self.plain(e.payload)) for e in events],
            [(r.source_domain, r.effect_type, self.plain(r.payload)) for r in effects if r.payload.get("order_id") in self.ids],
            [(r.policy_id, r.idempotency_key, self.plain(r.resulting_versions)) for r in receipts],
            [self.plain(log.message) for log in logs],
        ]


@pytest.fixture(autouse=True)
def split_on(monkeypatch: pytest.MonkeyPatch) -> None:
    """나눠 시공 막기를 켠다."""
    monkeypatch.setenv(FLAG, "true")


@pytest.fixture
def both(pg_engine: Any, app: Any) -> Callable[..., tuple[Any, list[Any]]]:
    """같은 이야기를 옛 코드와 새 코드로 돌려 같은지 보고 그것을 돌려준다."""
    def run(order: dict[str, Any], story: Callable[[Desk], Any]) -> tuple[Any, list[Any]]:
        seen = []
        with app.app_context():
            for side in ("old", "new"):
                desk = Desk(pg_engine, side, order)
                try:
                    seen.append((story(desk), desk.records()))
                finally:
                    desk.db.close()
        assert seen[0] == seen[1]
        return seen[1]
    return run


def at(stage: str, kind: str = "plain", *, columns: dict[str, Any] | None = None, **sd: Any) -> dict[str, Any]:
    """그 단계에 선 주문의 칸."""
    return {"structured_data": {**seed_sd(stage, kind), **sd}, **(columns or {})}


HELD = {"workflow": {"stage": "CS", "hold": {"active": True, "reason": "시험"}}}
OPEN_QUEST = {"quests": [{"stage": "CS", "status": "OPEN", "team_approvals": {}}]}
REMAKE = {"remake_status": "MAKING"}
REGIONAL = {"is_regional": True}


# --- CS 완료 · 지방 완료 --------------------------------------------------------


@pytest.mark.parametrize(("order", "more", "said"), [
    (at("CS"), {}, "None"),
    (at("CS", shipment={"logistics_status": "SCHEDULED"}), {}, "None"),
    (at("CS", columns=REGIONAL), {}, "None"),
    (at("PRODUCTION", columns=REGIONAL), {}, "None"),
    (at("COMPLETED", columns=REGIONAL), {}, "INVALID_STAGE"),
    (at("CONSTRUCTION"), {}, "INVALID_STAGE"),
    (at("CONSTRUCTION"), {"override": WHY}, "None"),
    (at("CS", **OPEN_QUEST), {}, "QUEST_INCOMPLETE"),
    (at("CS", **OPEN_QUEST), {"override": WHY}, "None"),
    (at("CS", columns=REGIONAL, **OPEN_QUEST), {}, "None"),
    (at("CS", **HELD), {}, "HOLD_ACTIVE"),
    (at("CS", columns={"status": "AS_RECEIVED"}), {}, "AS_ACTIVE"),
    (at("CS", columns=REMAKE), {}, "REMAKE_ACTIVE"),
    (at("CS", columns=REMAKE), {"override": WHY}, "None"),
    (at("CS", "partial"), {}, "None"),
    (at("PRODUCTION", "partial", columns=REGIONAL), {}, "ITEMS_CONSTRUCTION_OPEN"),
    (at("PRODUCTION", "partial", columns=REGIONAL), {"close_remaining_items": True}, "ITEMS_CONSTRUCTION_OPEN"),
    (at("PRODUCTION", "partial", columns=REGIONAL),
     {"close_remaining_items": True, "body": {"reason": "본문 까닭"}}, "None"),
    (at("PRODUCTION", "partial"), {"close_remaining_items": True, "override": WHY}, "None"),
    (at("PRODUCTION", "partial", columns={**REGIONAL, "status": "DELETED"}), {}, "찾을 수 없습니다"),
    (at("CS"), {"expected_version": 99}, "'success': False"),
    (at("CS"), {"actor_user": None}, "None"),
])
def test_complete(both: Any, order: dict[str, Any], more: dict[str, Any], said: str) -> None:
    """단계 · 승인 · 보류 · AS · 남은 제품 갈래마다 답과 기록이 같다."""
    answer, _ = both(order, lambda desk: desk.close(**more))
    assert said in answer


def test_what_was_punched(both: Any) -> None:
    """관리자가 뚫은 문의 이름을 부른 쪽 목록에 차례대로 적는다."""
    def story(desk: Desk) -> Any:
        punched: list[str] = []
        return desk.close(override=WHY, punched=punched), punched
    answer, _ = both(at("CONSTRUCTION", workflow={"stage": "CONSTRUCTION", "hold": {"active": True}}), story)
    assert answer[1] == ["INVALID_STAGE", "HOLD_ACTIVE"]


@pytest.mark.parametrize("columns", [{}, REGIONAL])
def test_same_key_again(both: Any, columns: dict[str, Any]) -> None:
    """같은 열쇠로 다시 오면 기록이 늘지 않고, 다른 글이면 막힌다. 다른 주문까지 막는 것은 지방 주문뿐이다."""
    def story(desk: Desk) -> Any:
        first = desk.close(idempotency_key="k")
        again = desk.close(idempotency_key="k")
        other_body = desk.close(idempotency_key="k", body={"note": "다름"})
        other_order = desk.close(desk.more(at("CS", columns=columns)), idempotency_key="k")
        return first, again, other_body, other_order
    answer, _ = both(at("CS", columns=columns), story)
    assert answer[0] == "None"
    regional = columns.get("is_regional", False)
    assert ("INVALID_TRANSITION" in answer[1]) is not regional
    assert "False" in answer[2] and ("False" in answer[3]) is regional


def test_stage_changed_while_waiting(both: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """남은 제품을 찍으려고 행을 새로 읽는 사이 단계가 바뀌었으면 완료로 보내지 않는다."""
    def story(desk: Desk) -> Any:
        order, real = desk.order, desk.db.refresh
        calls = []

        def refresh(row: Any, **more: Any) -> None:
            real(row, **more)
            calls.append(1)
            row.structured_data = {**row.structured_data, "workflow": {"stage": "CONSTRUCTION"}}
            row.erp_stage_code = row.status = "CONSTRUCTION"
            desk.db.flush()
        monkeypatch.setattr(desk.db, "refresh", refresh)
        return desk.close(order, override=WHY, close_remaining_items=True), len(calls) > 0
    answer, _ = both(at("PRODUCTION", "partial"), story)
    assert "INVALID_STAGE" in answer[0] and answer[1]


def test_error_answers(app: Any) -> None:
    """전이 오류를 같은 코드 · 같은 번호로 바꾼다."""
    with app.app_context():
        for new, old in ((NewStageConflict("main", "CS", "MEASURE"), old_move.StageConflictError("main", "CS", "MEASURE")),
                         (NewConflict({1: 2}), OldConflict({1: 2})), (ValueError("그냥"), ValueError("그냥"))):
            assert new_cs.transition_error_response(new) == plain_answer(old_cs.transition_error_response(old))
    assert new_move is not old_move


# --- 시공 끝 --------------------------------------------------------------------


@pytest.mark.parametrize(("order", "closed"), [
    (at("CONSTRUCTION"), True), (at("CS"), True), (at("PRODUCTION"), False), (at("CONSTRUCTION", "partial"), False),
    (at("CONSTRUCTION", "all_done"), True), (at("CONSTRUCTION", columns={"status": "AS"}), False),
    (at("CONSTRUCTION", columns=REMAKE), False),
    (at("CONSTRUCTION", columns={"status": "DELETED"}), False), (at("CS", **HELD), False),
    (at("CONSTRUCTION", shipment={"logistics_status": "SCHEDULED"}), True),
])
def test_close_before_as(both: Any, order: dict[str, Any], closed: bool) -> None:
    """AS 를 받기 앞의 시공 끝 처리가 같은 주문만 닫고 같은 기록을 남긴다."""
    def story(desk: Desk) -> Any:
        done = desk.finish.close_before_as_register(desk.db, desk.order.id, desk.user)
        desk.db.commit()
        return done, desk.finish.close_before_as_register(desk.db, 1, None)
    answer, _ = both(order, story)
    assert answer == (closed, False)


def test_finish_gates_and_question(app: Any) -> None:
    """시공 완료를 막는 까닭 · 답과 AS 접수 때 물을지가 같다."""
    days = (None, datetime.date(2026, 11, 17), datetime.date(2026, 11, 18))
    codes = set()
    with app.app_context():
        for case in (at("CONSTRUCTION"), at("CS", **HELD), at("CONSTRUCTION", columns={"status": "AS_RECEIVED"}),
                     at("CONSTRUCTION", schedule={}), at("CONSTRUCTION", "partial")):
            order = Order(**{"status": "CONSTRUCTION", **case})
            code = new_finish.finish_gate_code(order)
            codes.add(code)
            assert code == old_finish.finish_gate_code(order)
            assert new_finish.can_close_main_flow(order) == old_finish.can_close_main_flow(order)
            for day in days:
                asks = new_finish.asks_finish_on_as_register(order, day)
                assert asks == old_finish.asks_finish_on_as_register(order, day)
        for code in codes - {None}:
            assert new_finish.finish_gate_response(code) == plain_answer(old_finish.finish_gate_response(code))
    assert codes == {None, "HOLD_ACTIVE", "AS_ACTIVE"}


# --- 남은 제품 -------------------------------------------------------------------


@pytest.mark.parametrize("bulk", [False, True])
def test_items_open_answer(app: Any, bulk: bool) -> None:
    """남은 제품 때문에 막은 답이 같다."""
    order = Order(id=800_900, **at("PRODUCTION", "partial"))
    with app.app_context():
        old = plain_answer(old_gate.items_open_response(old_gate.items_open_error(order), bulk=bulk))
        assert new_gate.items_open_response(new_gate.items_open_error(order), bulk=bulk) == old
    assert old[1] == 409
    assert old[0]["message"].startswith("#800900") is bulk


@pytest.mark.parametrize("name", ["CS_COMPLETE", "REGIONAL_COMPLETE", "CONSTRUCTION_COMPLETE", "SET_MAIN_STAGE"])
def test_the_stage_commands_are_known(app: Any, name: str) -> None:
    assert dataclasses.asdict(new_commands.get_command(name)) == dataclasses.asdict(old_move.get_command(name))
