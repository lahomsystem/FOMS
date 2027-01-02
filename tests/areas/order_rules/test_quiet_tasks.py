"""할 일 마감일 · 틀 · 담당 팀 · 승인 상태를 새 코드가 옛 코드와 똑같이 정하는지 견준다."""

from __future__ import annotations

import copy
import datetime
import itertools
from types import SimpleNamespace
from typing import Any

import pytest

from foms.areas.order_rules.service import auto_tasks, policy_data, quest_display, quest_transition
from foms.services import erp_quest_display
from foms.services.orders import erp_policy_data_access, erp_policy_tasks, quest_transition_service

NOW = datetime.datetime(2027, 1, 4, 10, 0)
DATA = [
    {},
    {"workflow": {"stage": "MEASURE", "stage_updated_at": "2027-01-04T01:00:00"},
     "schedule": {"measurement": {"date": "2027-01-06"}, "construction": {"date": "2027-01-20"}}},
    {"workflow": {"stage_updated_at": "깨짐"}},
]
OFFSETS = [None, 0, 2, -2, "1", "하나", float("inf"), float("nan"), [1], 10 ** 7]
KINDS = ["measurement_date", "construction_date", "today", "blueprint_sla", "없는 것"]


def tried(call: Any, *args: Any) -> Any:
    """답이나 오류 이름을 돌려준다."""
    try:
        return call(*args)
    except Exception as error:  # noqa: BLE001 — 어떤 오류가 나는지 그대로 견준다
        return type(error).__name__, str(error)


def test_due_date_for_every_kind() -> None:
    answers = set()
    dues: list[Any] = ["글", None]
    for kind, offset in itertools.product(KINDS, OFFSETS):
        dues.append({"type": kind, "offset_business_days": offset, "offset_hours": 24})
    for due, data in itertools.product(dues, DATA):
        old = tried(erp_policy_tasks._resolve_due_date, due, data, NOW)
        assert tried(auto_tasks._resolve_due_date, due, data, NOW) == old, (due, data)
        answers.add(old)
    assert {None, "2027-01-04", "2027-01-06", "2027-01-20"} <= answers


ITEM = {"key": "call", "title": "전화", "due": {"type": "today"}}
TEMPLATES = [
    {}, {"stages": "글"}, {"stages": {"MEASURE": "글"}}, {"stages": {"MEASURE": {"key": "a"}}},
    {"stages": {"MEASURE": ["글", None, {"key": " ", "title": "x"}, {"key": "a", "title": ""}, ITEM]}},
]


@pytest.mark.parametrize("template", TEMPLATES)
def test_stage_templates_with_odd_shapes(template: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    for module in (erp_policy_tasks, auto_tasks):
        monkeypatch.setattr(module, "get_task_templates", lambda: copy.deepcopy(template))
    for data in DATA:
        old = [vars(one) for one in erp_policy_tasks.build_stage_template_tasks(data, now=NOW)]
        assert [vars(one) for one in auto_tasks.build_stage_template_tasks(data, now=NOW)] == old


STAGE_MAPS = [None, {}, {"MEASURE": "SALES"}, ["MEASURE"], "글"]


@pytest.mark.parametrize("stage_map", STAGE_MAPS)
def test_owner_team(stage_map: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    for module in (erp_policy_data_access, policy_data):
        monkeypatch.setattr(module, "get_policy", lambda: {"teams": {"default_owner_team_by_stage": stage_map}})
    for data in (None, {}, {"workflow": {"stage": "MEASURE"}}, {"workflow": {"stage": "없는 단계"}}):
        assert policy_data.recommend_owner_team(data) == erp_policy_data_access.recommend_owner_team(data)


def test_approval_state() -> None:
    quests = [{"status": status, "approval_mode": mode, "required_approvals": teams,
               "team_approvals": approvals}
              for status, mode, teams, approvals in itertools.product(
                  ("OPEN", "IN_PROGRESS", "COMPLETED"), (None, "team", "assignee"), ([], ["CS"], ["CS", "SALES"]),
                  ({}, {"CS": True}, {"CS": {"approved": True}, "SALES": None}))]
    for quest, stage in itertools.product(quests, ("RECEIVED", "MEASURE", "없음")):
        old = erp_quest_display._compute_approval_state(copy.deepcopy(quest), stage, {})
        assert quest_display._compute_approval_state(copy.deepcopy(quest), stage, {}) == old, (quest, stage)


@pytest.mark.parametrize("target", ["", "없는 단계"])
def test_no_quest_for_a_stage_without_template(target: str) -> None:
    old_order = SimpleNamespace(structured_data={"quests": []})
    new_order = SimpleNamespace(structured_data={"quests": []})
    before = old_order.structured_data, new_order.structured_data
    assert quest_transition_service._append_next_stage_quest(old_order, target, 1) is None
    assert quest_transition._append_next_stage_quest(new_order, target, 1) is None
    assert (old_order.structured_data, new_order.structured_data) == before
