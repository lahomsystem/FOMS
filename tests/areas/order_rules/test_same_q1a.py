"""할 일 표시와 승인 판정을 나눈 새 코드가 옛 코드와 같은 답을 내는지 나란히 돌려 본다."""

from __future__ import annotations

import copy
import dataclasses
import datetime
import itertools
import logging
from types import SimpleNamespace
from typing import Any

import pytest
from sqlalchemy import event

from foms.areas.order_rules.service import display_names as new_names
from foms.areas.order_rules.service import quest_display as new
from foms.areas.order_rules.service import quest_policy as new_policy
from foms.core import company
from foms.services import erp_display as old_names
from foms.services import erp_quest_display as old
from foms.services.orders import erp_policy_quests as old_policy
from models import User
from tests.postgres._helpers import pg_session

ORDER_IDS = itertools.count(820_001)
STAGES = {"RECEIVED": "주문접수", "MEASURE": "실측", "DRAWING": "도면", "CONFIRM": "고객컨펌", "PRODUCTION": "생산",
          "CONSTRUCTION": "시공", "CS": "CS", "COMPLETED": "완료"}
OWN, OTHER = "라홈", "다른 발주사"
NOW = datetime.datetime(2026, 1, 2, 3, 4, 5)
NAMES = {11: "영업가", 12: "도면가", 13: "관리가", 0: "영번"}


def person(role: str, team: str | None, number: int) -> SimpleNamespace:
    return SimpleNamespace(id=number, role=role, team=team, name=f"직원{number}", username=f"u{number}", is_active=True)


PEOPLE = {"관리자": person("ADMIN", None, 1), "소문자 관리자": person("admin", None, 2), "영업": person("STAFF", "SALES", 11),
          "상담": person("STAFF", "CS", 3), "도면 담당": person("STAFF", "DRAWING", 12), "도면": person("STAFF", "DRAWING", 14),
          "생산": person("STAFF", "PRODUCTION", 4), "시공": person("STAFF", "CONSTRUCTION", 5),
          "보기만": person("VIEWER", "SALES", 6), "남": None}


class StillClock(datetime.datetime):
    """멈춘 시계."""

    @classmethod
    def now(cls, tz: Any = None) -> datetime.datetime:
        return NOW


@pytest.fixture(autouse=True)
def looked_up(monkeypatch: pytest.MonkeyPatch) -> dict[str, list[str]]:
    """시계를 멈추고, 이름으로 직원을 찾는 조회는 부른 차례만 적는다."""
    calls: dict[str, list[str]] = {"old": [], "new": []}
    for policy in (old_policy, new_policy):
        monkeypatch.setattr(policy, "datetime", SimpleNamespace(datetime=StillClock))

    def finder(side: str) -> Any:
        def find(text: str) -> str:
            calls[side].append(text)
            return "찾은이" if text == "77" else ""
        return find

    monkeypatch.setattr(old_names, "_lookup_user_name_from_candidate", finder("old"))
    monkeypatch.setattr(new_names, "_lookup_user_name_from_candidate", finder("new"))
    return calls


def tried(call: Any, *args: Any, **named: Any) -> Any:
    """답(칸 차례까지)이나 오류를 견줄 수 있는 모양으로 돌려준다. 받은 자료를 고쳤는지도 본다."""
    args, named = copy.deepcopy((args, named))
    try:
        answer = call(*args, **named)
    except Exception as error:  # noqa: BLE001 — 어떤 오류가 나는지 그대로 견준다
        return type(error).__name__, str(error)
    return repr(answer), repr(args), repr(named)


def same(name: str, *args: Any, **named: Any) -> Any:
    """옛 함수와 새 함수의 답이 같은지 보고 답을 돌려준다."""
    old_code, new_code = (old, new) if hasattr(old, name) and name in vars(new) else (old_policy, new_policy)
    before = tried(getattr(old_code, name), *args, **named)
    assert before == tried(getattr(new_code, name), *args, **named), (name, args, named)
    return before


def order_sheet(orderer: Any = OTHER, quests: Any = None, **more: Any) -> dict[str, Any]:
    return {"parties": {"orderer": {"name": orderer}, "manager": {"name": "담당이"}}, "quests": quests, **more}


def quest_shapes(stage: str) -> dict[str, list[Any]]:
    """한 단계에 있을 수 있는 할 일의 모양."""
    def one(status: Any = "OPEN", **more: Any) -> dict[str, Any]:
        return {"stage": stage, "title": f"{stage} {status}", "description": "글", "owner_team": "SALES", "status": status, **more}

    approved = {"approved": True, "approved_by": 3}
    return {
        "없음": [],
        "딴 단계": [{"stage": "없는 단계", "status": "OPEN"}, "글자", None],
        "열림": [one(created_at="2026-01-01"), one(created_at="2026-01-03", title="늦은 것"), one(updated_at="2026-01-02")],
        "때가 같음": [one(title="먼저", created_at="2026-01-01"), one(title="나중", created_at="2026-01-01")],
        "때가 없음": [one(title="먼저"), one(title="나중", created_at="")],
        "상태 없음": [{"stage": stage}],
        "하는 중": [one("in_progress", required_approvals=["CS", "SALES"], team_approvals={"CS": approved})],
        "팀마다 하는 중": [one("IN_PROGRESS", approval_mode="team", required_approvals=["CS", "SALES", "DRAWING"],
                          team_approvals={"CS": approved, "SALES": True, "DRAWING": {"approved": False}})],
        "팀 다 됨": [one("IN_PROGRESS", approval_mode="team", required_approvals=["CS"], team_approvals={"CS": approved})],
        "열렸는데 한 팀 승인": [one(approval_mode="team", required_approvals=["CS", "SALES"], team_approvals={"SALES": True})],
        "좁은 저장": [one(approval_mode="team", required_approvals=["CS"], team_approvals={})],
        "담당자 승인": [one("IN_PROGRESS", approval_mode="assignee", assignee_approval=approved)],
        "담당자 기다림": [one(approval_mode="assignee", assignee_approval={"approved": False}, owner_person="맡은이")],
        "끝남": [one("COMPLETED", completed_at="2026-01-02", title="먼저 끝남"), one("completed", completed_at="2026-01-05"),
               one("COMPLETED", updated_at="2026-01-04"), one("COMPLETED", created_at="2026-01-03")],
        "열린 때와 고친 때가 엇갈림": [one(title="늦게 고침", created_at="2026-01-01", updated_at="2026-01-09"),
                                 one(title="늦게 엶", created_at="2026-01-05", updated_at="2026-01-06")],
        "끝난 때가 없음": [one("COMPLETED", title="늦게 고침", created_at="2026-01-01", updated_at="2026-01-09"),
                      one("COMPLETED", title="늦게 엶", created_at="2026-01-05", updated_at="2026-01-06")],
        "끝나고 다시 열림": [one("COMPLETED", completed_at="2026-01-09"), one("OPEN", created_at="2026-01-01")],
        "취소": [one("CANCELLED")],
        "견줄 수 없는 때": [one(created_at="2026-01-01"), one(created_at=5)],
        "담을 수 없는 이름": [{"stage": [stage], "status": "OPEN"}],
    }


@pytest.mark.parametrize("code", STAGES)
def test_quest_panel_for_everyone(code: str) -> None:
    """단계 × 할 일 상태 × 사람 × 발주사 × 단계 적는 법 × 도면 상태."""
    seen = set()
    for (shape, quests), orderer, stage in itertools.product(
            quest_shapes(STAGES[code]).items(), (OWN, f"{OWN} 강남", OTHER, "", None), (STAGES[code], code)):
        for more in ({}, {"source": "PARTNER"}, {"drawing_status": "CONFIRMED"}, {"assignments": {"sales_assignee_user_ids": [11, "13"]}}):
            sd = order_sheet(orderer, quests, workflow={"stage": code}, **more)
            order = SimpleNamespace(id=next(ORDER_IDS), manager_name="담당이", customer_name="손님", structured_data=sd)
            same("resolve_current_quest", sd, stage, code)
            for who in PEOPLE.values():
                named = {"sd": sd, "stage": stage, "stage_code": code, "order": order, "current_user": who, "user_map": NAMES}
                answer = same("build_current_quest_payload", **named)
                seen.add((shape, answer[0][:4] if len(answer) == 3 else answer[0]))
    if code not in ("DRAWING", "CONSTRUCTION"):
        assert ("끝남", "None") not in seen
        assert {("취소", "None"), ("견줄 수 없는 때", "TypeError")} <= seen


def test_quest_panel_without_a_stage() -> None:
    for stage, code in ((None, None), ("실측", None), (None, "MEASURE"), ("", ""), ("모르는 단계", "UNKNOWN"), ("MEASURE", "실측")):
        for quests in ([], None, quest_shapes("실측")["열림"], quest_shapes("모르는 단계")["열림"]):
            same("resolve_current_quest", order_sheet(quests=quests), stage, code)
            same("build_current_quest_payload", sd=order_sheet(quests=quests), stage=stage, stage_code=code, order=None)


@pytest.mark.parametrize("code", STAGES)
def test_who_can_approve_as_assignee(code: str) -> None:
    answers = set()
    for who, mode, teams, orderer in itertools.product(PEOPLE.values(), (None, "assignee", "team"), (None, ["CS"], ["DRAWING"]), (OWN, OTHER)):
        sd = order_sheet(orderer, assignments={"drawing_assignee_user_ids": [12]})
        order = SimpleNamespace(id=next(ORDER_IDS), structured_data=sd, manager_name="담당이")
        quest = {"stage": STAGES[code], "approval_mode": mode, "required_approvals": teams}
        answers.add(same("_compute_can_assignee_approve", who, order, sd, code, quest)[0])
    assert answers == ({"True", "False"} if code in ("MEASURE", "DRAWING", "CONFIRM") else {"False"})


@pytest.mark.parametrize("stage", [*STAGES, *STAGES.values(), "모르는 단계", "", None])
def test_approvals_complete(stage: str | None) -> None:
    shapes = quest_shapes(stage or "실측")
    odd = [{"approval_mode": "team", "status": status, "stage": stage, "required_approvals": teams, "team_approvals": given}
           for status, teams, given in itertools.product(
               ("OPEN", "open", None, "IN_PROGRESS"),
               (None, [], "CS", ["CS", "SALES"], ["CS", None, 3]),
               (None, {}, [1], {"CS": True}, {"CS": {}, "SALES": {"approved": 1}}, {"CS": 0, "SALES": True}, {3: True, "None": True, "CS": True}))]
    odd += [{"approval_mode": "assignee", "stage": stage, "assignee_approval": given} for given in (None, {}, True, {"approved": 1})]
    answers = {same("check_quest_approvals_complete", order_sheet(quests=quests), stage)[0]
               for quests in (*shapes.values(), *([one] for one in odd), None, {"stage": stage}, [odd[0], {**odd[0], "status": "COMPLETED"}])}
    assert (len(answers) > 4) == bool(stage)


@pytest.mark.parametrize("stage", [*STAGES, *STAGES.values(), "모르는 단계", "", None])
def test_new_quest(stage: str | None) -> None:
    owners = [None, {}, "글자", order_sheet(None), {"source": "PARTNER"}, {"parties": {"orderer": "글자"}},
              *(order_sheet(name) for name in (OWN, f" {OWN} 강남 ", OTHER, "", "  "))]
    for owner, sd in itertools.product((None, "맡은이"), owners):
        same("create_quest_from_template", stage, owner, sd)
        same("cs_owns_orderer_stages", sd)
        for shape in quest_shapes(stage or "").values():
            quest = shape[0] if shape else None
            same("resolve_required_approval_teams", stage, quest)
            if isinstance(sd, dict) and isinstance(quest, dict) and stage:
                same("_apply_lahom_cs_override", quest, sd, stage)


def test_new_quest_from_an_odd_template(monkeypatch: pytest.MonkeyPatch) -> None:
    template = {"stages": {"PRODUCTION": {"title": None, "required_approvals": ["PRODUCTION", None, "", 7]}, "MEASURE": {"next_stage": "X"}, "CS": {}}}
    for policy in (old_policy, new_policy):
        monkeypatch.setattr(policy, "get_quest_templates", lambda: copy.deepcopy(template))
    for code in ("PRODUCTION", "MEASURE", "CS", "RECEIVED"):
        same("create_quest_from_template", code, None, None)
        same("resolve_current_quest", order_sheet(OWN), STAGES[code], code)
        same("check_quest_approvals_complete", order_sheet(), code)


def test_brand_follows_the_company_of_the_request(monkeypatch: pytest.MonkeyPatch) -> None:
    """발주사 이름에서 찾는 낱말은 부를 때마다 지금 회사의 설정에서 읽는다."""
    second = dataclasses.replace(company.current_company(), id=2, brand_keyword="새브랜드")
    monkeypatch.setitem(company._COMPANIES, 2, second)
    assert [new_policy.cs_owns_orderer_stages(order_sheet(name)) for name in (OWN, "새브랜드 본점")] == [True, False]
    token = company.company_id.set(2)
    try:
        assert [new_policy.cs_owns_orderer_stages(order_sheet(name)) for name in (OWN, "새브랜드 본점")] == [False, True]
    finally:
        company.company_id.reset(token)


IDS = (None, [], [11], ["13", 11, "x", 99, None, True, -4, "-4", 1.5], [99], ["²"])
ROWS = (None, [], [{"name": " 도면나 "}, {"id": "12"}], [{"id": "12"}, {"id": 12}, {"id": "x"}, {"id": None}, {"id": 0}, "글자"], [{"id": [1]}])
MANAGERS = ({"name": "담당이"}, {"name": 13}, {"name": "13"}, "13", 13, "77", "88", "담당이", "-", " ", None, {}, {"name": None}, ["글"])


def test_assignee_names_on_a_quest() -> None:
    order = SimpleNamespace(manager_name="주문 담당")
    for code, sales, drawing, rows, more_rows in itertools.product(("MEASURE", "CONFIRM", "DRAWING", "CS"), IDS, IDS, ROWS, ROWS):
        sd = {"assignments": {"sales_assignee_user_ids": sales, "drawing_assignee_user_ids": drawing, "drawing_assignees": rows},
              "drawing_assignees": more_rows, "parties": {"manager": "담당이"}}
        same("_assignee_display_names", sd, code, {}, order, NAMES)
        same("assignee_user_ids_from_sd", sd)
    for manager, who, owner in itertools.product(MANAGERS, (order, None, SimpleNamespace(manager_name=" ")), (None, "맡은이", 5)):
        for code in ("MEASURE", "DRAWING"):
            same("_assignee_display_names", {"parties": {"manager": manager}}, code, {"owner_person": owner}, who, {11: None})
    same("_assignee_display_names", {}, "MEASURE", {}, None, {})


def test_people_on_an_order(looked_up: dict[str, list[str]]) -> None:
    orders = (None, *(SimpleNamespace(manager_name=name) for name in ("주문 담당", "13", 13, "77", "-", "", None)), SimpleNamespace())
    for manager, order, sales in itertools.product(MANAGERS, orders, IDS):
        sd = {"parties": {"manager": manager}, "assignments": {"sales_assignee_user_ids": sales}}
        same("resolve_order_role_assignees", sd, order, NAMES)
        same("assignee_user_ids_from_sd", sd)
    assert looked_up["old"] == looked_up["new"] != []

    shipments = ({}, None, {"drawing_manager": " 도면다 ", "drawing_managers": ["안 보임"]}, {"drawing_managers": ["도면라", " ", None, 3, "도면라"]})
    for ids, rows, shipment in itertools.product(IDS, ROWS, shipments):
        same("resolve_order_role_assignees", {"assignments": {"drawing_assignee_user_ids": ids}, "drawing_assignees": rows, "shipment": shipment}, None, NAMES)
    workers = (None, [], [" 기사가 ", {"name": "기사나"}, "기사가", {"name": None}, {}, None, 7, " "], [" "], [{"name": 3}])
    for many, one in itertools.product(workers, (None, " 기사다 ", " ", 5)):
        same("resolve_order_role_assignees", {"shipment": {"construction_workers": many, "construction_worker": one}})


def test_names_from_the_database(pg_engine: Any, caplog: pytest.LogCaptureFixture) -> None:
    db = pg_session(pg_engine)
    first = next(ORDER_IDS)
    users = [User(id=first + i, username=f"same_q1a_{first + i}", password="x", name=name, role="STAFF", is_active=i != 1)
             for i, name in enumerate(("직원가", "직원나", ""))]
    db.add_all(users)
    db.commit()
    statements: list[tuple[str, str]] = []
    event.listen(pg_engine, "before_cursor_execute", lambda _c, _u, sql, values, *_: statements.append((sql, repr(values))))
    sheets = [{"assignments": {"sales_assignee_user_ids": [first, first + 2]}}, None, {"parties": {"manager": str(first + 1)}}, {}]

    def read(code: Any) -> Any:
        db.expire_all()
        statements.clear()
        answers = [code.load_assignee_user_map(db, sd or {}) for sd in sheets], code.load_assignee_user_map_batch(db, sheets)
        return answers, list(statements)

    before = read(old)
    assert before == read(new)
    assert before[0][1] == {first: "직원가", first + 1: "직원나"}
    assert len(before[1]) == 3
    db.rollback()
    db.close()

    class Broken:
        def query(self, *_: Any) -> Any:
            raise RuntimeError("끊김")

    with caplog.at_level(logging.WARNING):
        assert old.load_assignee_user_map(Broken(), sheets[0]) == new.load_assignee_user_map(Broken(), sheets[0]) == {}
    assert [r.getMessage() for r in caplog.records] == ["load_assignee_user_map failed: 끊김"] * 2
