"""단계 옮기기 · 강제 변경 · 완료 막기를 나눈 새 코드가 옛 코드와 같은 답 · 같은 기록 · 같은 오류를 내는지 견준다."""

from __future__ import annotations

import copy
import dataclasses
import datetime
import hashlib
import itertools
import re
from collections.abc import Callable
from types import SimpleNamespace
from typing import Any

import pytest

from foms.areas.order_rules.service import (
    board_state as new_board,
)
from foms.areas.order_rules.service import (
    complete_path as new_path,
)
from foms.areas.order_rules.service import (
    initial_stage as new_first,
)
from foms.areas.order_rules.service import (
    stage_override as new_override,
)
from foms.areas.order_rules.service import (
    transition as new_move,
)
from foms.areas.order_rules.service.state_axes import LOGISTICS_VALUES
from foms.services.orders import (
    board_state_display as old_board,
)
from foms.services.orders import (
    complete_path_policy as old_path,
)
from foms.services.orders import (
    initial_workflow_stage as old_first,
)
from foms.services.orders import (
    order_transition_service as old_move,
)
from foms.services.orders import (
    remake_state,
)
from foms.services.orders import (
    stage_override as old_override,
)
from models import DomainSideEffectOutbox, Order, OrderEvent, OrderMutationReceipt, User
from tests.postgres._helpers import pg_session
from tests.support.item_construction_seed import seed_sd

NOW = datetime.datetime(2026, 1, 2, 3, 4, 5)
HASH = hashlib.sha256(b"x").hexdigest()
ORDER_IDS = itertools.count(730_001)
USER_IDS = itertools.count(735_001)
STAGES = ("RECEIVED", "MEASURE", "DRAWING", "CONFIRM", "PRODUCTION", "CONSTRUCTION", "CS", "COMPLETED")
CLOCK = re.compile(r"20\d\d-\d\d-\d\d[T ]\d\d:\d\d:\d\d(\.\d+)?")


class Desk:
    """옛 코드나 새 코드를 같은 주문 하나 위에서 돌리는 자리."""

    def __init__(self, engine: Any, move: Any, override: Any, name: str, order: dict[str, Any]) -> None:
        self.move, self.override, self.db = move, override, pg_session(engine)
        self.user = User(id=next(USER_IDS), password="x", name="작업자", role="STAFF", is_active=True)
        self.user.username = f"same_r3_{name}_{self.user.id}"
        sd = order.get("structured_data") or {}
        base = {"id": next(ORDER_IDS), "received_date": "2026-01-01", "customer_name": "손님", "phone": "010-0000-0000",
                "address": "서울", "product": "장", "is_erp_order": True,
                "erp_stage_code": (sd.get("workflow") or {}).get("stage")}
        self.order = Order(**{**base, **copy.deepcopy(order)})
        self.db.add_all([self.user, self.order])
        self.db.commit()
        self.order_id, self.user_id = self.order.id, self.user.id

    def plain(self, value: Any) -> str:
        """주문 번호 · 사람 번호 · 지금 시각을 이름으로 바꾼 글자. 다른 모듈이 더 넣는 명령 목록은 뺀다."""
        shown = str(value).replace(str(self.order_id), "<주문>")
        return CLOCK.sub("<시각>", shown.replace(str(self.user_id), "<사람>")).split("; known=")[0]

    def tried(self, work: Callable[[], Any]) -> Any:
        """한 번 하고 커밋한다. 막히면 되돌리고 오류의 이름 · 글 · 딸린 값을 돌려준다."""
        try:
            answer = work()
            self.db.commit()
        except Exception as error:  # noqa: BLE001 — 어떤 오류가 나는지 그대로 견준다
            self.db.rollback()
            return type(error).__name__, self.plain(error), self.plain(sorted(vars(error).items()))
        return answer

    def go(self, command: str, start: str, target: str, **more: Any) -> Any:
        """명령으로 옮긴다."""
        def work() -> Any:
            asked = {"command_id": command, "order_id": self.order_id, "actor_user_id": self.user_id, "expected_from": start,
                     "target_value": target, "scope_hash": HASH, "request_hash": HASH, "now": NOW, **more}
            done = self.move.transition_order(self.db, **asked)
            axes = [side and self.plain(dataclasses.asdict(side)) for side in (done.axes_before, done.axes_after)]
            numbers = [done.event_id is None, done.outbox_id is None]
            return axes, done.event_type, numbers, done.replayed, self.plain(done.mutation.body["resources"])
        return self.tried(work)

    def force(self, target: Any, reason: Any = "까닭", **more: Any) -> Any:
        """강제로 바꾼다."""
        return self.tried(lambda: self.plain(self.override.apply_stage_override(
            order=self.order, to_stage=target, reason=reason, user_id=self.user_id, db=self.db, **more)))

    def records(self) -> list[Any]:
        """주문 · 기록 · 뒷일 상자 · 영수증."""
        self.db.expire_all()
        order = self.order
        events = self.db.query(OrderEvent).filter_by(order_id=self.order_id).order_by(OrderEvent.id).all()
        rank = {str(event.id): f"<기록{i}>" for i, event in enumerate(events)}
        effects = self.db.query(DomainSideEffectOutbox).order_by(DomainSideEffectOutbox.id)
        mine = [row for row in effects if row.payload.get("order_id") == self.order_id]
        receipts = self.db.query(OrderMutationReceipt).filter_by(actor_user_id=self.user_id).order_by(OrderMutationReceipt.id)
        return [
            (order.status, order.erp_stage_code, order.mutation_version, self.plain(order.structured_data)),
            [(e.event_type, self.plain(e.payload), e.created_by_user_id == self.user_id) for e in events],
            [(r.source_domain, r.effect_type, self.plain(r.payload),
              [rank.get(part, part) for part in r.dedupe_key.split(":")]) for r in mine],
            [(r.policy_id, r.idempotency_key, self.plain(r.resulting_versions)) for r in receipts],
        ]


def both(engine: Any, order: dict[str, Any], story: Callable[[Desk], Any]) -> tuple[Any, list[Any]]:
    """같은 이야기를 옛 코드와 새 코드로 돌려 답과 기록이 같은지 보고 그것을 돌려준다."""
    seen = []
    for name, move, override in (("old", old_move, old_override), ("new", new_move, new_override)):
        desk = Desk(engine, move, override, name, order)
        try:
            seen.append((story(desk), desk.records()))
        finally:
            desk.db.close()
    assert seen[0] == seen[1]
    return seen[1]


def at(stage: str, **sd: Any) -> dict[str, Any]:
    """그 단계에 선 주문의 칸."""
    return {"status": stage, "structured_data": {"workflow": {"stage": stage}, **sd}}


# --- 명령으로 옮기기 -------------------------------------------------------------


@pytest.mark.parametrize(("command", "start", "target"), [
    ("REQUEST_MEASUREMENT", "RECEIVED", "MEASURE"), ("COMPLETE_MEASUREMENT", "MEASURE", "DRAWING"),
    ("SET_LOGISTICS_STATUS", "NONE", "SCHEDULED"), ("HOLD_ORDER", "NONE", "HELD"), ("RELEASE_HOLD", "HELD", "NONE"),
])
def test_each_command(pg_engine: Any, command: str, start: str, target: str) -> None:
    order = at("RECEIVED" if command == "REQUEST_MEASUREMENT" else "MEASURE")
    if command == "RELEASE_HOLD":
        order["structured_data"]["workflow"]["hold"] = {"active": True, "held_at": "2026-01-01T00:00:00", "reason": "기다림"}
    answer, records = both(pg_engine, order, lambda d: d.go(command, start, target, reason="까닭", source_screen="목록"))
    assert answer[3] is False
    assert len(records[1]) == len(records[2]) == len(records[3]) == 1


@pytest.mark.parametrize("value", LOGISTICS_VALUES)
def test_logistics_values(pg_engine: Any, value: str) -> None:
    both(pg_engine, at("PRODUCTION"), lambda d: [d.go("SET_LOGISTICS_STATUS", "NONE", value), d.go("SET_LOGISTICS_STATUS", value, "NONE")])


@pytest.mark.parametrize(("command", "start", "target", "more", "name"), [
    ("NO_SUCH", "RECEIVED", "MEASURE", {}, "UnknownTransitionCommandError"),
    ("REQUEST_MEASUREMENT", "RECEIVED", "DRAWING", {}, "InvalidTransitionError"),
    ("REQUEST_MEASUREMENT", "DRAWING", "MEASURE", {}, "InvalidTransitionError"),
    ("REQUEST_MEASUREMENT", "DRAWING", "MEASURE", {"emergency_override": True}, "InvalidTransitionError"),
    ("REQUEST_MEASUREMENT", "PRODUCTION", "MEASURE", {"emergency_override": True, "reason": "급함"}, "StageConflictError"),
    ("COMPLETE_MEASUREMENT", "MEASURE", "DRAWING", {}, "StageConflictError"),
    ("REQUEST_MEASUREMENT", "RECEIVED", "MEASURE", {"expected_version": 9}, "RevisionConflictError"),
    ("REQUEST_MEASUREMENT", "RECEIVED", "MEASURE", {"order_id": 1}, None),
])
def test_blocked_moves(pg_engine: Any, command: str, start: str, target: str, more: dict[str, Any], name: str | None) -> None:
    answer, records = both(pg_engine, at("RECEIVED"), lambda d: d.go(command, start, target, **more))
    assert name is None or answer[0] == name
    assert records[1:] == [[], [], []]


def test_jump_with_reason_and_version(pg_engine: Any) -> None:
    def story(desk: Desk) -> Any:
        return desk.go("REQUEST_MEASUREMENT", "PRODUCTION", "MEASURE", emergency_override=True, reason="급함", expected_version=1)

    answer, records = both(pg_engine, at("PRODUCTION"), story)
    assert answer[1] == "MEASUREMENT_REQUESTED" and "'emergency_override': True" in records[1][0][1]


def test_same_request_twice(pg_engine: Any) -> None:
    def story(desk: Desk) -> Any:
        asked = ("REQUEST_MEASUREMENT", "RECEIVED", "MEASURE")
        return [desk.go(*asked, idempotency_key="k"), desk.go(*asked, idempotency_key="k"),
                desk.go(*asked, idempotency_key="k", request_hash="b" * 64)]

    answer, records = both(pg_engine, at("RECEIVED"), story)
    assert answer[1][:4] == ([None, None], None, [True, True], True) and answer[2][0] == "IdempotencyKeyConflictError"
    assert len(records[1]) == 1


@pytest.mark.parametrize("drawing", ["NONE", "TRANSFERRED", "RETURNED", "CONFIRMED"])
@pytest.mark.parametrize("waived", [False, True])
def test_drawing_gate(pg_engine: Any, drawing: str, waived: bool) -> None:
    def story(desk: Desk) -> Any:
        return desk.go("CUSTOMER_CONFIRM", "CONFIRM", "PRODUCTION", drawing_gate_waived=waived)

    answer, records = both(pg_engine, at("CONFIRM", drawing_status=drawing), story)
    assert (records[0][1] == "PRODUCTION") is waived
    assert waived or answer[0] == "DrawingGateBlockedError"


def test_unfinished_items_stop_even_an_admin(pg_engine: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    row = {"command_id": "FINISH_TEST", "policy_id": "P", "axis": "MAIN", "from_values": ("CONSTRUCTION",),
           "to_values": ("CS",), "event_type": "T", "effect_type": "STAGE_NOTIFICATION"}
    for code in (old_move, new_move):
        registry = code.get_command.__globals__["COMMAND_REGISTRY"]
        monkeypatch.setitem(registry, "FINISH_TEST", code.TransitionCommand(**row, extra_families=("AS_INDEX",)))
    kinds = {}
    for kind in ("partial", "plain", "all_done"):
        order = {"status": "CONSTRUCTION", "structured_data": seed_sd("CONSTRUCTION", kind)}
        kinds[kind] = both(pg_engine, order, lambda d: d.go("FINISH_TEST", "CONSTRUCTION", "CS", emergency_override=True, reason="급함"))[0]
    assert kinds["partial"][0] == "ItemsConstructionOpenError"
    assert "AS_INDEX" not in str(kinds["plain"][0]) and kinds["plain"][1] == kinds["all_done"][1] == "T"


def test_draft_cannot_move(pg_engine: Any) -> None:
    order = {**at("RECEIVED"), "status": "DRAFT"}
    answer, _ = both(pg_engine, order, lambda d: [d.go("REQUEST_MEASUREMENT", "RECEIVED", "MEASURE"), d.force("DRAWING")])
    assert answer[0][0] == answer[1][0] and "Draft" in answer[0][0]


# --- 강제 변경 -------------------------------------------------------------------


def worked(stage: str) -> dict[str, Any]:
    """뒤 단계의 끝난 표시가 잔뜩 남은 주문."""
    quests = [
        {"stage": "MEASURE", "status": "COMPLETED", "completed_at": "2026-01-01T00:00:00", "team_approvals": {"SALES": True}},
        {"stage": "실측", "status": "completed", "updated_at": "2026-01-03T00:00:00", "assignee_approval": {"approved": True}},
        {"stage": "DRAWING", "status": "COMPLETED", "created_at": "2026-01-02T00:00:00"},
        {"stage": "PRODUCTION", "status": "COMPLETED"}, {"stage": "CS", "status": "OPEN"}, "글",
    ]
    return at(stage, quests=quests, drawing_status="CONFIRMED", drawing={"status": "CONFIRMED"},
              schedule={"measurement": {"date": "2026-01-05"}, "construction": {"date": "2026-02-01"}},
              production={"factory_done": {"1": {"at": "x"}, "2": {"at": "y"}}, "date_done": {"2026-02-01": {"at": "z"}}})


@pytest.mark.parametrize("start", STAGES)
def test_force_every_pair(pg_engine: Any, start: str) -> None:
    for target in STAGES:
        _, records = both(pg_engine, worked(start), lambda d, to=target: d.force(to, user_name="관리자"))
        assert len(records[1]) == (start != target)


def test_force_undoes_later_work(pg_engine: Any) -> None:
    answer, records = both(pg_engine, worked("CS"), lambda d: d.force("MEASURE", "  되돌림 "))
    for name in ("quest_reopened", "factories_reopened", "drawing_reopened", "'reason': '되돌림'"):
        assert name in answer
    assert "reopened_by_override" in records[0][3] and "'date_done': {}" in records[0][3]


@pytest.mark.parametrize(("target", "reason"), [("AS", "까닭"), ("DELETED", "까닭"), (None, "까닭"), ("엉뚱", "까닭"), ("DRAWING", " "),
                                                ("DRAWING", None), ("MEASURE", "까닭"), ("실측", "까닭"), ("도면", "까닭")])
def test_force_refusals(pg_engine: Any, target: Any, reason: Any) -> None:
    answer, _ = both(pg_engine, at("MEASURE"), lambda d: d.force(target, reason))
    assert (answer[0] == "ValueError") is (target != "도면")


@pytest.mark.parametrize("status", ["AS", "AS_RECEIVED", "AS_COMPLETED", "SCHEDULED", "ON_HOLD", None])
@pytest.mark.parametrize("is_erp", [True, False])
def test_force_keeps_open_as_mark(pg_engine: Any, status: str | None, is_erp: bool) -> None:
    order = {**at("CONSTRUCTION"), "status": status or "RECEIVED", "is_erp_order": is_erp}
    _, records = both(pg_engine, order, lambda d: [d.force("CS"), d.force("DRAWING")])
    assert records[0][0] == (status if is_erp and status in ("AS", "AS_RECEIVED") else "DRAWING")


@pytest.mark.parametrize("start", ["CONSTRUCTION", "PRODUCTION", "CS", "COMPLETED"])
@pytest.mark.parametrize("kind", ["partial", "plain", "all_done"])
def test_force_over_unfinished_items(pg_engine: Any, start: str, kind: str) -> None:
    def story(desk: Desk) -> Any:
        return [desk.force(to, close_remaining_items=close, user_name="관리자") for to in ("CS", "COMPLETED") for close in (False, True)]

    answer, _ = both(pg_engine, {"status": start, "structured_data": seed_sd(start, kind)}, story)
    if start == "CONSTRUCTION" and kind == "partial":
        assert answer[0][0] == "ItemsConstructionOpen" and "items_closed" in answer[1]


# --- 완료를 막는 까닭 ---------------------------------------------------------------

ADMIN = SimpleNamespace(id=1, role="ADMIN", team="CS", name="관리자", is_active=True)
WORKER = SimpleNamespace(id=2, role="STAFF", team="PRODUCTION", name="제작", is_active=True)
SALES = SimpleNamespace(id=3, role="STAFF", team="SALES", name="영업", is_active=True)


def order_like(stage: Any, **changed: Any) -> Order:
    """DB 에 넣지 않은 주문."""
    sd = {"workflow": {"stage": stage}, **changed.pop("sd", {})}
    return Order(**{"id": 730_999, "status": stage, "is_erp_order": True, "erp_stage_code": stage, "structured_data": sd, **changed})


def complete_cases() -> dict[str, Order]:
    """단계 · 지방 · 막는 까닭을 엮은 주문들."""
    held = {"workflow": {"stage": "CS", "hold": {"active": True, "reason": "기다림"}}}
    quest = {"quests": [{"stage": "CS", "status": "OPEN", "team_approvals": {}}]}
    cases = {f"{stage}/{regional}": order_like(stage, is_regional=regional)
             for stage in (*STAGES, "AS", "모름", None, "시공") for regional in (False, True)}
    for regional in (False, True):
        cases |= {
            f"보류/{regional}": order_like("CS", sd=held, is_regional=regional),
            f"승인/{regional}": order_like("CS", sd=quest, is_regional=regional),
            f"승인 한글/{regional}": order_like("CS", sd={"quests": [{"stage": "고객상담"}]}, is_regional=regional),
            f"초안/{regional}": order_like("RECEIVED", status="DRAFT", is_regional=regional),
            f"재시공/{regional}": order_like("CS", remake_status=remake_state.MAKING, is_regional=regional),
            f"남은 시공/{regional}": order_like("CS", sd=seed_sd("CS", "partial"), is_regional=regional),
            f"옛 주문/{regional}": order_like("CS", is_erp_order=False, is_regional=regional),
            f"자료 없음/{regional}": order_like("CS", structured_data=None, is_regional=regional),
        }
        for status in ("AS", "AS_RECEIVED", "AS_COMPLETED", "DELETED", "SCHEDULED", "ON_HOLD"):
            cases[f"{status}/{regional}"] = order_like("CS", status=status, is_regional=regional)
    return cases


def path_answers(code: Any) -> dict[str, Any]:
    """완료 판정 모듈 하나의 답 전부."""
    answers: dict[str, Any] = {}
    for name, order in complete_cases().items():
        for user in (ADMIN, WORKER, SALES, None):
            who = getattr(user, "team", None)
            answers[f"{name}/{who}"] = (code.complete_block_reason(order, user), code.use_cs_complete_response_body(order, user),
                                        code.build_complete_ctas([order], user))
        answers[name] = [code.rejects_completed_field_write(order, value) for value in ("COMPLETED", " COMPLETED ", "CS", None)]
        answers[f"{name}/지방"] = code.uses_regional_completion(order)
    answers["빈 목록"] = (code.build_complete_ctas([], ADMIN), code.build_complete_ctas(None, ADMIN))
    return answers


@pytest.mark.parametrize("in_request", [True, False])
def test_why_it_cannot_complete(app: Any, in_request: bool) -> None:
    if in_request:
        with app.test_request_context("/erp/dashboard"):
            old, new = path_answers(old_path), path_answers(new_path)
    else:
        old, new = path_answers(old_path), path_answers(new_path)
    assert old == new
    codes = {answer[0][0] for answer in new.values() if isinstance(answer, tuple) and isinstance(answer[0], tuple)}
    assert codes >= {"NO_PERMISSION", "STAGE_NOT_CS", "INVALID_STAGE", "HOLD_ACTIVE", "AS_ACTIVE", "REMAKE_ACTIVE", "QUEST_INCOMPLETE"}


# --- 첫 단계 · 보드 칸 ---------------------------------------------------------------


def test_first_stage() -> None:
    days = (None, {}, "글", {"measurement_date": " "}, {"measurement_date": "2026-01-01"})
    items = (None, [], ["글", {}], [{"measurement_date": "2026-01-01"}], [{"measurement_date": ""}])
    who = (None, "", " ", "라홈", " 라홈 ", "하우드", "다른 곳")
    asked = [{"orderer": o, "schedule": s, "items": i} for o in who for s in days for i in items]
    answers = [new_first.resolve_initial_workflow_stage(**one) for one in asked]
    assert answers == [old_first.resolve_initial_workflow_stage(**one) for one in asked]
    assert set(answers) == {"MEASURE", "RECEIVED"}


def test_board_cell(app: Any) -> None:
    quests = (None, {}, {"is_done": True}, {"is_synthesized": True}, {"title": "제작"})
    orders = [order_like(stage, sd={"drawing_status": drawing}) for stage in STAGES for drawing in ("CONFIRMED", "RETURNED", "TRANSFERRED")]
    orders += [order_like("CONSTRUCTION", sd=seed_sd("CONSTRUCTION", kind)) for kind in ("partial", "all_done")]
    orders += [order_like("CONSTRUCTION", sd={"workflow": {"stage": "CONSTRUCTION", "history": [{"note": "시공 시작"}]}})]
    seen: dict[str, list[Any]] = {"old": [], "new": []}
    with app.test_request_context("/erp/dashboard"):
        for name, code in (("old", old_board), ("new", new_board)):
            for order, quest, run, viewer in itertools.product(orders, quests, (False, True), (None, ADMIN, WORKER)):
                sd = order.structured_data
                for stage in (sd["workflow"]["stage"], "AS", "AS_COMPLETED"):
                    seen[name].append(code.build_board_state(order, sd, stage, has_current_run=run, current_quest=quest, viewer=viewer))
            seen[name] += [code.construction_display_stage(order, order.structured_data) for order in orders]
    assert seen["old"] == seen["new"]
    assert {cell["kind"] for cell in seen["new"] if isinstance(cell, dict)} == {"production", "construction", "completed", "as"}
