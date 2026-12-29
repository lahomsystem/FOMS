"""단계 승인의 권한 · 버튼 글 · 단계 넘기기를 나눈 새 코드가 옛 코드와 같은 답 · 같은 기록 · 같은 오류를 내는지 견준다."""

from __future__ import annotations

import copy
import datetime
import hashlib
import itertools
import re
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from types import SimpleNamespace
from typing import Any

import pytest
from sqlalchemy import event
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.order_rules.service import (
    quest_approve_authz as new_authz,
)
from foms.areas.order_rules.service import (
    quest_approve_cta as new_cta,
)
from foms.areas.order_rules.service import (
    quest_transition as new_move,
)
from foms.core.company import current_company
from foms.services.auth.partner_scope import PARTNER_SOURCE_MARKER
from foms.services.orders import (
    quest_approve_authz as old_authz,
)
from foms.services.orders import (
    quest_approve_cta as old_cta,
)
from foms.services.orders import (
    quest_transition_service as old_move,
)
from foms.services.orders.erp_policy_quests import create_quest_from_template
from foms.services.orders.final_drawing_gate import FINAL_UPLOAD_FLAG
from models import (
    DomainSideEffectOutbox,
    Order,
    OrderAssignment,
    OrderEvent,
    OrderMutationReceipt,
    User,
)
from tests.postgres._helpers import pg_session

NOW = datetime.datetime(2026, 1, 2, 3, 4, 5)
HASH = hashlib.sha256(b"x").hexdigest()
ORDER_IDS = itertools.count(830_001)
USER_IDS = itertools.count(835_001)
STAGES = ("RECEIVED", "MEASURE", "DRAWING", "CONFIRM", "PRODUCTION", "CONSTRUCTION", "CS", "AS", "COMPLETED")
CLOCK = re.compile(r"20\d\d-\d\d-\d\d[T ]\d\d:\d\d:\d\d(\.\d+)?")
PEOPLE = {
    "관리자": ("ADMIN", "CS"), "매니저": ("MANAGER", "SALES"), "상담": ("STAFF", "CS"), "경리": ("STAFF", "ACCOUNTING"),
    "영업": ("STAFF", "SALES"), "도면": ("STAFF", "DRAWING"), "생산": ("STAFF", "PRODUCTION"),
    "시공": ("STAFF", "CONSTRUCTION"), "보기만": ("VIEWER", "CS"), "팀 없음": ("STAFF", None),
}
ORDERERS = ("우리 회사", "다른 회사", "협력사")


def orderer(kind: str) -> dict[str, Any]:
    """발주사 갈래마다 주문에 적히는 칸."""
    if kind == "협력사":
        return {"source": PARTNER_SOURCE_MARKER, "parties": {"orderer": {"name": "나무가구"}}}
    return {"parties": {"orderer": {"name": current_company().brand_keyword if kind == "우리 회사" else "나무가구"}}}


def quest(stage: str, teams: tuple[str, ...] = ("CS", "SALES"), done: tuple[str, ...] = (), **more: Any) -> dict[str, Any]:
    """그 단계의 할 일. ``done`` 은 이미 승인한 팀."""
    return {"stage": stage, "status": "OPEN", "required_approvals": list(teams),
            "team_approvals": {team: {"approved": True, "by": 1} for team in done}, **more}


def add_user(db: Any, name: str) -> User:
    """지어낸 사람 하나."""
    number = next(USER_IDS)
    user = User(id=number, username=f"same_q1b_{name}_{number}", password="x", name="작업자", role="STAFF", is_active=True)
    db.add(user)
    db.flush()
    return user


def add_order(db: Any, sd: dict[str, Any]) -> Order:
    """지어낸 주문 하나."""
    stage = (sd.get("workflow") or {}).get("stage")
    order = Order(id=next(ORDER_IDS), received_date="2026-01-01", customer_name="손님", phone="010-0000-0000", address="서울",
                  product="장", is_erp_order=True, status=stage or "RECEIVED", erp_stage_code=stage, structured_data=copy.deepcopy(sd))
    db.add(order)
    db.flush()
    return order


@contextmanager
def queries(db: Any) -> Iterator[list[str]]:
    """그동안 나간 SQL 을 차례대로 적는다."""
    seen: list[str] = []

    def note(_conn: Any, _cursor: Any, statement: str, *_rest: Any) -> None:
        seen.append(statement)

    engine = db.get_bind()
    event.listen(engine, "before_cursor_execute", note)
    try:
        yield seen
    finally:
        event.remove(engine, "before_cursor_execute", note)


# --- 누가 승인할 수 있나 ---------------------------------------------------------


@pytest.fixture
def crew(pg_engine: Any) -> Iterator[tuple[Any, dict[str, Any], dict[str, Order]]]:
    """사람들과 시공 배정이 다른 주문 셋."""
    db = pg_session(pg_engine)
    people = {}
    for name, (role, team) in PEOPLE.items():
        people[name] = SimpleNamespace(id=add_user(db, "who").id, role=role, team=team)
    orders = {kind: add_order(db, {"workflow": {"stage": "CONSTRUCTION"}}) for kind in ("배정 없음", "시공 배정", "생산 배정")}
    for kind, who in (("시공 배정", "시공"), ("생산 배정", "생산")):
        db.add(OrderAssignment(order_id=orders[kind].id, domain="CONSTRUCTION", user_id=people[who].id, source="TEAM_REPLACE",
                               assigned_by_user_id=people["관리자"].id))
    db.flush()
    try:
        yield db, people, orders
    finally:
        db.rollback()
        db.close()


def same_answer(db: Any, name: str, *args: Any, **more: Any) -> Any:
    """권한 함수 하나를 옛것과 새것으로 불러 답과 SQL 이 같은지 본다."""
    seen = []
    for module in (old_authz, new_authz):
        with queries(db) as sql:
            answer = getattr(module, name)(db, *args, **more)
        seen.append((answer, list(sql)))
    assert seen[0] == seen[1], (name, args, more)
    return seen[1]


QUESTS = (
    lambda stage: None,
    lambda stage: quest(stage),
    lambda stage: quest(stage, done=("CS",)),
    lambda stage: quest(stage, done=("CS", "SALES", "CONSTRUCTION")),
    lambda stage: quest(stage, teams=("CS",)),
    lambda stage: quest(stage, teams=("DRAWING", "PRODUCTION")),
    lambda stage: quest(stage, approval_mode="assignee"),
    lambda stage: quest(stage, done=("CS",), approval_mode="assignee"),
)


@pytest.mark.parametrize("stage", STAGES)
def test_who_may_approve(crew: Any, stage: str) -> None:
    db, people, orders = crew
    answers = set()
    for user, order, make in itertools.product(people.values(), orders.values(), QUESTS):
        for urgent, reason in ((False, ""), (True, ""), (True, "급함")):
            answer, sql = same_answer(db, "authorize_quest_approve", user, order, stage, make(stage),
                                      emergency_override=urgent, override_reason=reason)
            answers.add(answer)
            assert len(sql) == (stage == "CONSTRUCTION" and not urgent and user.role != "ADMIN")
    assert {(True, 200, ""), (False, 403, "긴급 오버라이드는 관리자만 가능합니다."),
            (False, 422, "오버라이드 승인은 사유(override_reason)가 필수입니다.")} < answers
    assert ((False, 403, "이 주문에 배정된 시공 담당자만 승인할 수 있습니다.") in answers) is (stage == "CONSTRUCTION")
    assert ((False, 403, "시공 승인 권한이 없는 팀입니다.") in answers) is (stage == "CONSTRUCTION")


def test_urgent_answer_comes_first(crew: Any) -> None:
    """급하게 넘기겠다고 하면 관리자도 까닭을 적어야 한다."""
    db, people, orders = crew
    order = orders["배정 없음"]
    ask = {"emergency_override": True, "override_reason": ""}
    assert same_answer(db, "authorize_quest_approve", people["관리자"], order, "CS", None, **ask)[0][1] == 422
    assert same_answer(db, "authorize_quest_approve", people["매니저"], order, "CS", None, **ask)[0][1] == 422
    assert same_answer(db, "authorize_quest_approve", people["상담"], order, "CS", None, **ask)[0][1] == 403


@pytest.mark.parametrize("stage", STAGES)
def test_which_team_slot(crew: Any, stage: str) -> None:
    db, people, orders = crew
    answers = set()
    for user, order, make in itertools.product(people.values(), orders.values(), QUESTS):
        for team, urgent in itertools.product(("", "SALES", "영업", "sales", "CS", "PRODUCTION"), (False, True)):
            answer, _sql = same_answer(db, "approval_slot_team", user, order, stage, make(stage), payload_team=team, emergency_override=urgent)
            answers.add(answer)
    assert None in answers and len(answers) > 2


def test_slot_answers_by_hand(crew: Any) -> None:
    """먼저 승인한 칸은 다시 주지 않고, 고른 팀은 자격이 있을 때만 쓴다."""
    db, people, orders = crew
    order = orders["시공 배정"]

    def slot(who: str, stage: str, found: Any, team: str = "", urgent: bool = False) -> Any:
        return same_answer(db, "approval_slot_team", people[who], order, stage, found, payload_team=team, emergency_override=urgent)

    both_teams = quest("RECEIVED")
    assert slot("경리", "RECEIVED", both_teams)[0] == "CS"
    assert slot("상담", "RECEIVED", quest("RECEIVED", done=("CS",)))[0] is None
    assert slot("상담", "RECEIVED", quest("RECEIVED", approval_mode="assignee"))[0] == "CS"
    assert slot("상담", "RECEIVED", quest("RECEIVED", done=("CS",), approval_mode="assignee"))[0] is None
    assert slot("도면", "CONFIRM", quest("CONFIRM"), "SALES")[0] == "SALES"
    assert slot("상담", "RECEIVED", both_teams, "PRODUCTION")[0] == "CS"
    assert slot("상담", "RECEIVED", both_teams, "PRODUCTION", urgent=True)[0] == "PRODUCTION"
    answer, sql = slot("관리자", "CONSTRUCTION", None, "SALES")
    assert answer == "SALES" and sql == []
    answer, sql = slot("시공", "CONSTRUCTION", None)
    assert answer == "CONSTRUCTION" and len(sql) == 1
    assert slot("상담", "CONSTRUCTION", None)[0] is None


@pytest.mark.parametrize("kind", ORDERERS)
def test_same_teams_through_orderers(crew: Any, kind: str) -> None:
    """발주사마다 만들어지는 할 일로 물어도 누가 어느 칸에 승인하는지 같다."""
    db, people, orders = crew
    for stage, user in itertools.product(STAGES, people.values()):
        found = create_quest_from_template(stage, "작업자", {"workflow": {"stage": stage}, **orderer(kind)})
        assert new_authz.required_teams_for_stage(found, stage) == old_authz.required_teams_for_stage(found, stage)
        same_answer(db, "authorize_quest_approve", user, orders["배정 없음"], stage, found,
                    emergency_override=False, override_reason="")
        same_answer(db, "approval_slot_team", user, orders["배정 없음"], stage, found)


# --- 승인 버튼에 적는 글 ---------------------------------------------------------


def drawings(state: str) -> dict[str, Any]:
    """도면이 어디까지 왔는지에 따른 칸."""
    files = [{"key": "a.pdf", "filename": "a.pdf"}, {"key": "b.pdf", "filename": "b.pdf"}]
    if state in ("NONE", "TRANSFERRED", "RETURNED"):
        return {"drawing_status": state}
    sent = {"확정": [], "한 장": files[:1], "모두": files}[state]
    return {"drawing_status": "CONFIRMED", "drawing_current_files": files,
            "drawing_transfer_history": [{"action": "TRANSFER", FINAL_UPLOAD_FLAG: True, "files": sent}]}


DRAWINGS = ("NONE", "TRANSFERRED", "RETURNED", "확정", "한 장", "모두")


@pytest.mark.parametrize("stage", (*STAGES, "고객컨펌", "없는 단계", "", None))
def test_button_words(stage: str | None) -> None:
    people = [SimpleNamespace(role=role, team=team) for role, team in PEOPLE.values()]
    orders = [None, SimpleNamespace(id=830_000, customer_name="손님", partner_org_id=None),
              SimpleNamespace(id=830_000, customer_name="", partner_org_id=3)]
    papers = [None, *({**drawings(state), **orderer(kind)} for state in DRAWINGS for kind in ORDERERS)]
    for order, sd in itertools.product(orders, papers):
        old, new = (module.build_approve_cta(stage, order, sd=copy.deepcopy(sd)) for module in (old_cta, new_cta))
        assert list(old.items()) == list(new.items())
        assert [old_cta.approve_blocked_for(p, old) for p in people] == [new_cta.approve_blocked_for(p, new) for p in people]


def test_button_words_by_hand() -> None:
    order = SimpleNamespace(id=830_000, customer_name="손님", partner_org_id=None)
    confirm = new_cta.build_approve_cta("CONFIRM", order, sd=drawings("한 장"))
    assert confirm["advances_stage"] and confirm["approve_blocked"] and confirm["approve_blocked_reason"]
    assert confirm["retransition_label"] == confirm["approve_label"] and confirm["retransition_confirm"] == confirm["approve_confirm"]
    assert not new_cta.build_approve_cta("CONFIRM", order, sd=drawings("모두"))["approve_blocked"]
    made = new_cta.build_approve_cta("PRODUCTION", order)
    assert made["approve_label"] and not made["advances_stage"] and made["retransition_label"] == made["retransition_confirm"] == ""
    assert "그대로 유지됩니다" in made["approve_confirm"] and "손님" in made["approve_confirm"]
    drawing = new_cta.build_approve_cta("DRAWING", order)
    assert drawing["command_required"] and drawing["approve_label"] is None and drawing["done_label"]


# --- 승인이 끝나면 다음 단계로 ---------------------------------------------------


class Desk:
    """옛 코드나 새 코드로 주문 하나를 넘겨 보는 자리."""

    def __init__(self, engine: Any, move: Any, name: str, sd: dict[str, Any]) -> None:
        self.move, self.db, self.sql = move, pg_session(engine), []
        self.user_id = add_user(self.db, name).id
        self.order = add_order(self.db, sd)
        self.order_id = self.order.id
        self.db.commit()

    def plain(self, value: Any) -> str:
        """주문 번호 · 사람 번호 · 시각을 이름으로 바꾼 글자. 부를 때 넘긴 시각은 따로 적는다."""
        shown = str(value).replace(str(self.order_id), "<주문>").replace(str(self.user_id), "<사람>")
        for given in (str(NOW), NOW.isoformat()):
            shown = shown.replace(given, "<넘긴 시각>")
        return CLOCK.sub("<시각>", shown)

    def go(self, **more: Any) -> Any:
        """넘기고 커밋한다. 막히면 되돌리고 오류의 이름 · 글 · 번호를 돌려준다."""
        asked = {"order_id": self.order_id, "actor_user_id": self.user_id, "scope_hash": HASH, "request_hash": HASH, "now": NOW, **more}
        with queries(self.db) as sql:
            try:
                done = self.move.advance_stage_on_quest_completion(self.db, **asked)
                self.db.commit()
            except Exception as error:  # noqa: BLE001 — 어떤 오류가 나는지 그대로 견준다
                self.db.rollback()
                answer = (type(error).__name__, self.plain(error), getattr(error, "status_code", None), getattr(error, "error_code", None))
            else:
                answer = done and (done.event_type, done.replayed, self.plain(done.mutation.body["resources"]))
        self.sql.append(list(sql))
        return answer

    def put_back(self, sd: dict[str, Any]) -> None:
        """주문을 처음 칸으로 되돌린다."""
        self.order.structured_data = copy.deepcopy(sd)
        flag_modified(self.order, "structured_data")
        self.order.status = self.order.erp_stage_code = sd["workflow"]["stage"]
        self.db.commit()

    def records(self) -> list[Any]:
        """주문 · 기록 · 알림 상자 · 영수증."""
        self.db.expire_all()
        order = self.order
        events = self.db.query(OrderEvent).filter_by(order_id=self.order_id).order_by(OrderEvent.id).all()
        rank = {str(row.id): f"<기록{i}>" for i, row in enumerate(events)}
        effects = self.db.query(DomainSideEffectOutbox).order_by(DomainSideEffectOutbox.id)
        receipts = self.db.query(OrderMutationReceipt).filter_by(actor_user_id=self.user_id).order_by(OrderMutationReceipt.id)
        return [
            (order.status, order.erp_stage_code, order.mutation_version, self.plain(order.structured_data)),
            [(e.event_type, self.plain(e.payload), e.created_by_user_id == self.user_id) for e in events],
            [(r.source_domain, r.effect_type, self.plain(r.payload), [rank.get(part, part) for part in r.dedupe_key.split(":")])
             for r in effects if r.payload.get("order_id") == self.order_id],
            [(r.policy_id, r.idempotency_key, self.plain(r.resulting_versions)) for r in receipts],
        ]


def both(engine: Any, sd: dict[str, Any], story: Callable[[Desk], Any]) -> tuple[Any, list[Any]]:
    """같은 이야기를 옛 코드와 새 코드로 돌려 답 · 기록 · SQL 차례가 같은지 보고 답과 기록을 돌려준다."""
    seen = []
    for name, move in (("old", old_move), ("new", new_move)):
        desk = Desk(engine, move, name, sd)
        try:
            seen.append((story(desk), desk.records(), desk.sql))
        finally:
            desk.db.close()
    assert seen[0] == seen[1]
    return seen[1][:2]


def at(stage: Any, kind: str = "우리 회사", **sd: Any) -> dict[str, Any]:
    """그 단계에 선 주문의 칸."""
    return {"workflow": {"stage": stage}, **orderer(kind), **sd}


def test_partner_order_waits_for_its_request(pg_engine: Any) -> None:
    """최종 도면을 모두 올렸어도 협력사가 제작을 요청하기 전에는 고객컨펌에 머문다."""
    finished = quest("CONFIRM", status="COMPLETED")
    _answer, records = both(pg_engine, at("CONFIRM", "협력사", quests=[finished], **drawings("모두")), lambda desk: desk.go())
    assert records[0][1] == "CONFIRM"


@pytest.mark.parametrize("kind", ORDERERS)
@pytest.mark.parametrize("stage", STAGES)
def test_move_from_each_stage(pg_engine: Any, stage: str, kind: str) -> None:
    finished = quest(stage, status="COMPLETED")
    # 협력사 주문은 협력사가 제작을 요청한 뒤라야 넘어간다.
    answer, records = both(pg_engine, at(stage, kind, quests=[finished], blueprint={"customer_confirmed": True}, **drawings("모두")),
                           lambda desk: desk.go())
    moved = {"RECEIVED": "MEASURE", "MEASURE": "DRAWING", "CONFIRM": "PRODUCTION"}.get(stage)
    if stage == "DRAWING":
        assert answer[0] == "StandaloneStageAdvanceError" and answer[2:] == (409, "STAGE_COMMAND_REQUIRED")
    elif moved is None:
        assert answer is None
    assert records[0][1] == (moved or stage)
    assert [len(rows) for rows in records[1:]] == ([1, 1, 1] if moved else [0, 0, 0])
    if stage == "RECEIVED":  # 실측 단계와 새로 생긴 실측 할 일
        assert records[0][3].count("'stage': 'MEASURE'") == 2


@pytest.mark.parametrize("stage", ["RECEIVED", "MEASURE", "CONFIRM", "PRODUCTION", "주문접수", "고객컨펌", None])
@pytest.mark.parametrize("done", [(), ("CS",), ("CS", "SALES")])
def test_waits_for_every_team(pg_engine: Any, stage: str | None, done: tuple[str, ...]) -> None:
    answer, records = both(pg_engine, at(stage, quests=[quest(stage or "RECEIVED", done=done)], **drawings("모두")), lambda desk: desk.go())
    if not done and stage in ("RECEIVED", "MEASURE", "CONFIRM"):
        assert answer[0] == "QuestIncompleteError" and answer[2:] == (409, "QUEST_INCOMPLETE")
        assert records[1:] == [[], [], []]


@pytest.mark.parametrize("state", DRAWINGS)
@pytest.mark.parametrize("waived", [False, True])
def test_drawing_gate_is_passed_on(pg_engine: Any, state: str, waived: bool) -> None:
    answer, _records = both(pg_engine, at("CONFIRM", **drawings(state)), lambda desk: desk.go(drawing_gate_waived=waived))
    assert waived is False or len(answer) == 3


def test_details_are_passed_on(pg_engine: Any) -> None:
    def story(desk: Desk) -> Any:
        return desk.go(reason="까닭", source_screen="목록", expected_version=1, idempotency_key="q1b-key")

    answer, records = both(pg_engine, at("RECEIVED"), story)
    assert answer[1] is False
    assert "까닭" in records[1][0][1] and "목록" in records[1][0][1]
    assert records[3][0][1] == "q1b-key"
    assert "<넘긴 시각>" in records[0][3]


def test_wrong_version_and_no_order(pg_engine: Any) -> None:
    answer, records = both(pg_engine, at("RECEIVED"), lambda desk: [desk.go(expected_version=9), desk.go(order_id=1)])
    assert answer[0][0] == "RevisionConflictError"
    assert answer[1] == ("OrderNotFoundError", "order 1 not found.", 404, "ORDER_NOT_FOUND")
    assert records[1:] == [[], [], []]


def test_same_request_adds_no_second_quest(pg_engine: Any) -> None:
    """같은 요청이 다시 오면 기록도 다음 할 일도 더하지 않는다."""
    first = at("RECEIVED")

    def story(desk: Desk) -> Any:
        ask = {"idempotency_key": "q1b-twice"}
        answers = [desk.go(**ask)]
        desk.put_back(first)
        return [*answers, desk.go(**ask)]

    answer, records = both(pg_engine, first, story)
    assert [one[1] for one in answer] == [False, True]
    assert "quests" not in records[0][3] and len(records[1]) == 1


# --- 오류 이름은 한 벌 -----------------------------------------------------------


ERRORS = ("StandaloneStageAdvanceError", "QuestIncompleteError", "OrderNotFoundError")


@pytest.mark.parametrize("name", ERRORS)
def test_one_class_for_each_error(name: str) -> None:
    """옛 이름으로 잡아도 새 코드가 던진 것이 잡히고, 거꾸로도 잡힌다."""
    assert getattr(new_move, name) is getattr(old_move, name)


@pytest.mark.parametrize(("thrower", "catcher"), [(new_move, old_move), (old_move, new_move)])
def test_caught_by_either_name(pg_engine: Any, thrower: Any, catcher: Any) -> None:
    db = pg_session(pg_engine)
    try:
        user = add_user(db, "catch")
        ask = {"actor_user_id": user.id, "scope_hash": HASH, "request_hash": HASH}
        drawing, waiting = add_order(db, at("DRAWING")), add_order(db, at("RECEIVED", quests=[quest("RECEIVED")]))
        for number, name in ((drawing.id, ERRORS[0]), (waiting.id, ERRORS[1]), (1, ERRORS[2])):
            with pytest.raises(getattr(catcher, name)):
                thrower.advance_stage_on_quest_completion(db, order_id=number, **ask)
    finally:
        db.rollback()
        db.close()
