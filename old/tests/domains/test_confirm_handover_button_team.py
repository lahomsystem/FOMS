"""고객컨펌 단계 [생산으로 넘기기] 단추를 누가 보는가 — 화면 판정 == 서버 판정.

운영 신고(2026-12-15): 영업 휴대폰 주문 상세에 [생산으로 넘기기]가 떠서 누르면
"현재 단계 승인 권한이 없는 팀입니다. (오버라이드가 필요합니다.)" 403. 서버는 고객컨펌 단계 승인을
도면팀 + 관리자로 바꿨는데(7d0a5cb6f), 휴대폰 단추 판정(_compute_can_assignee_approve)은 옛 팀 술어를 썼다.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from foms.services.erp_quest_display import _compute_can_assignee_approve
from foms.services.orders.quest_approve_authz import quest_approve_allowed

TEAMS = (("SALES", "MANAGER"), ("SALES", "STAFF"), ("CS", "STAFF"), ("DRAWING", "STAFF"),
         ("PRODUCTION", "STAFF"), ("", "ADMIN"))


def _user(team: str, role: str) -> SimpleNamespace:
    return SimpleNamespace(id=7, role=role, team=team, name="테스터", username="tester")


def _order() -> SimpleNamespace:
    return SimpleNamespace(id=1, customer_name="김종천", manager_name="테스터", structured_data={}, is_erp_order=True)


def _quest(stage: str) -> dict:
    return {"stage": stage, "title": "단계", "status": "OPEN", "approval_mode": "assignee",
            "required_approvals": ["SALES", "CS"]}


@pytest.mark.parametrize("team,role", TEAMS)
@pytest.mark.parametrize("stage", ["CONFIRM", "MEASURE"])
def test_screen_matches_server(stage: str, team: str, role: str) -> None:
    """화면이 단추를 내밀면 서버도 받아야 한다(고객컨펌 · 실측 둘 다 — 실측은 음성 대조군)."""
    user, order, quest = _user(team, role), _order(), _quest(stage)
    screen = _compute_can_assignee_approve(user, order, {}, stage, quest)
    server = quest_approve_allowed(user, order, stage, quest)
    assert screen == server, f"{stage}/{team}/{role}: 화면={screen} 서버={server}"


def test_sales_does_not_see_handover_on_confirm() -> None:
    """운영 재현 — 영업은 고객컨펌 단계에서 [생산으로 넘기기]를 못 본다. 도면팀 · 관리자는 본다."""
    order, quest = _order(), _quest("CONFIRM")
    assert _compute_can_assignee_approve(_user("SALES", "MANAGER"), order, {}, "CONFIRM", quest) is False
    assert _compute_can_assignee_approve(_user("DRAWING", "STAFF"), order, {}, "CONFIRM", quest) is True
    assert _compute_can_assignee_approve(_user("", "ADMIN"), order, {}, "CONFIRM", quest) is True


def test_sales_still_sees_measure_done() -> None:
    """음성 대조군 — 실측 완료는 영업이 계속 누른다(2026-09-13 운영 신고가 다시 나지 않게)."""
    assert _compute_can_assignee_approve(_user("SALES", "MANAGER"), _order(), {}, "MEASURE", _quest("MEASURE")) is True
