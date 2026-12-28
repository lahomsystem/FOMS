"""단계마다의 할 일 틀과 승인할 팀."""

from __future__ import annotations

import datetime
from typing import Any, Dict, List, Optional

from foms.areas.order_rules.service.policy_constants import STAGE_LABELS, STAGE_NAME_TO_CODE
from foms.areas.order_rules.service.policy_data import get_quest_templates
from foms.core.company import current_company
from foms.services.auth.partner_scope import is_partner_sd

#: assignee 모드 quest 가 미승인일 때 ``missing`` 목록에 실리는 토큰(팀 코드가 아니다).
ASSIGNEE_MISSING_TOKEN = "ASSIGNEE"

#: 팀마다가 아니라 담당자 한 사람의 승인으로 끝나는 단계.
ASSIGNEE_APPROVAL_STAGES = ("실측", "MEASURE", "도면", "DRAWING", "고객컨펌", "CONFIRM")


def get_quest_template_for_stage(stage: Optional[str]) -> Optional[Dict[str, Any]]:
    """주어진 단계의 Quest 템플릿을 반환한다."""
    if not stage:
        return None
    stage_code = STAGE_NAME_TO_CODE.get(stage, stage)
    template = get_quest_templates()
    stages = (template.get("stages") or {}) if isinstance(template.get("stages"), dict) else {}
    return stages.get(stage_code)


def get_required_approval_teams_for_stage(stage: Optional[str]) -> List[str]:
    """주어진 단계의 필수 승인 팀 목록을 반환한다."""
    quest_template = get_quest_template_for_stage(stage)
    if not quest_template:
        return []
    required_approvals = quest_template.get("required_approvals")
    if isinstance(required_approvals, list):
        return [str(team) for team in required_approvals if team]
    return []


def get_next_stage_for_completed_quest(stage: Optional[str]) -> Optional[str]:
    """현재 단계 Quest 완료 후 다음 단계를 반환한다."""
    quest_template = get_quest_template_for_stage(stage)
    if not quest_template:
        return None
    next_stage = quest_template.get("next_stage")
    return str(next_stage) if next_stage else None


def _first_quest_of_stage(quests: List[Any], stage: str) -> Optional[Dict[str, Any]]:
    """단계 이름 · 코드 · 화면 이름 가운데 하나라도 맞는 첫 할 일."""
    stage_code = STAGE_NAME_TO_CODE.get(stage, stage)
    aliases = {stage, stage_code, STAGE_LABELS.get(stage_code, "")} - {""}
    for quest in quests:
        if isinstance(quest, dict) and quest.get("stage") in aliases:
            return quest
    return None


def _team_approved(team_approvals: Dict[Any, Any], team: Any) -> bool:
    """이 팀이 승인했는가. 승인 칸은 dict 로도, 참 · 거짓만으로도 저장돼 있다."""
    approval = team_approvals.get(str(team)) or team_approvals.get(team)
    if isinstance(approval, dict):
        return bool(approval.get("approved", False))
    return bool(approval)


def _team_approvals_complete(quest: Dict[str, Any], stage: str) -> tuple[bool, List[str]]:
    """필수 팀이 모두 승인했는지와 아직 승인하지 않은 팀."""
    required_teams = quest.get("required_approvals")
    if not required_teams or not isinstance(required_teams, list):
        required_teams = get_required_approval_teams_for_stage(stage)
    if not required_teams:
        return (True, [])

    team_approvals = quest.get("team_approvals") or {}
    if not isinstance(team_approvals, dict):
        return (False, required_teams)

    missing_teams = [team for team in required_teams if not _team_approved(team_approvals, team)]
    return (not missing_teams, missing_teams)


def check_quest_approvals_complete(sd: Dict[str, Any], stage: Optional[str]) -> tuple[bool, List[str]]:
    """현재 단계 할 일의 필수 승인이 끝났는지 돌려준다. 승인 판정은 이 함수만 한다.

    할 일은 ``stage`` 의 별칭(원문 · 영문 코드 · 한글 이름) 중 하나와 일치하는 **첫** 항목이다
    (``quest_approve_authz.find_stage_quest`` 와 같은 규칙). 판정 순서:

    1. 할 일 없음 → ``(False, 필수 팀)``.
    2. ``status == COMPLETED`` → ``(True, [])``. 승인 방식보다 먼저 본다. 담당자 승인으로 끝난
       할 일에는 팀 승인 기록이 없어서, 팀부터 보면 끝난 일을 막게 된다.
    3. ``approval_mode == assignee`` → ``assignee_approval.approved`` 로
       ``(True, [])`` / ``(False, [ASSIGNEE_MISSING_TOKEN])``.
    4. 그 밖 → ``team_approvals`` 로 팀마다 판정한다.
    """
    if not stage:
        return (False, [])

    quests = sd.get("quests") or []
    if not isinstance(quests, list):
        return (False, [])

    quest = _first_quest_of_stage(quests, stage)
    if not quest:
        return (False, get_required_approval_teams_for_stage(stage))

    if str(quest.get("status", "OPEN")).upper() == "COMPLETED":
        return (True, [])

    if quest.get("approval_mode") == "assignee":
        approval = quest.get("assignee_approval")
        if isinstance(approval, dict) and bool(approval.get("approved")):
            return (True, [])
        return (False, [ASSIGNEE_MISSING_TOKEN])

    return _team_approvals_complete(quest, stage)


#: 우리 브랜드 발주사 주문에서 **주관 팀**을 CS 로 바꾸는 단계(표시 · 배정에만 쓴다).
#: 누가 승인할 수 있는지는 여기서 좁히지 않는다.
LAHOM_CS_OWNER_STAGES = ("실측", "MEASURE", "고객컨펌", "CONFIRM")  # noqa: FOMS1 — 옛 코드와 같은 이름이라 그대로 둔다


def resolve_required_approval_teams(
    stage: Optional[str],
    quest: Optional[Dict[str, Any]] = None,
) -> List[str]:
    """이 단계를 **누가 승인할 수 있는가**. 화면 · 서버 · 감사가 함께 쓴다.

    실측 · 고객컨펌은 CS(자가실측)와 영업(방문실측)이 함께 주관하므로 어느 팀이든 승인할 수 있다.
    우리 브랜드 발주사 주문의 ``owner_team=CS`` 는 "누가 주관하는가"(표시 · 배정)이고
    "누가 승인할 수 있는가"와는 다르다. 이 함수는 승인만 답한다.

    할 일에 저장된 ``required_approvals`` 가 정책보다 **좁으면 정책을 쓴다**. 예전 규칙으로
    한 팀만 저장된 할 일이 남아 있기 때문이다. 저장값이 정책과 같거나 더 넓으면 그대로 쓴다.

    Args:
        stage: 단계(한글명 또는 영문 코드).
        quest: 저장된 할 일 dict(없으면 정책만 본다).

    Returns:
        승인 가능한 팀 코드 목록(정규화 전 원본 코드).
    """
    policy = [str(t) for t in (get_required_approval_teams_for_stage(stage) or []) if t]
    raw = quest.get("required_approvals") if isinstance(quest, dict) else None
    saved = [str(t) for t in (raw or []) if t]
    if not saved:
        return policy
    if not policy:
        return saved
    # 저장값이 정책의 진부분집합이면 예전 규칙으로 좁혀진 것이라 정책을 따른다.
    if set(saved) < set(policy):
        return policy
    return saved


def cs_owns_orderer_stages(sd: Optional[Dict[str, Any]]) -> bool:
    """실측 · 고객컨펌을 CS 가 주관하는 주문인가.

    우리 브랜드 발주사 주문과 외부 협력사 주문(실측은 협력사가 이미 했고 CS 가 받아 확인)이 그렇다.
    만들 때(:func:`create_quest_from_template`)와 보일 때(``quest_display``)가 같은 규칙을 쓴다.
    """
    if not isinstance(sd, dict):
        return False
    orderer_name = (((sd.get("parties") or {}).get("orderer") or {}).get("name") or "").strip()
    return bool(orderer_name and current_company().brand_keyword in orderer_name) or is_partner_sd(sd)


def _blank_team_approvals(teams: List[Any]) -> Dict[str, Dict[str, Any]]:
    """팀마다 아직 승인하지 않은 칸."""
    return {str(team): {"approved": False, "approved_by": None, "approved_at": None} for team in teams if team}


def _blank_assignee_approval() -> Dict[str, Any]:
    """담당자가 아직 승인하지 않은 칸."""
    return {"approved": False, "approved_by": None, "approved_by_name": None, "approved_at": None}


def create_quest_from_template(
    stage: Optional[str],
    owner_person: Optional[str] = None,
    structured_data: Optional[Dict[str, Any]] = None,
) -> Optional[Dict[str, Any]]:
    """단계의 틀로 할 일을 만든다."""
    if not stage:
        return None

    quest_template = get_quest_template_for_stage(stage)
    if not quest_template:
        return None

    now = datetime.datetime.now()
    required_teams = quest_template.get("required_approvals") or []
    owner_team = quest_template.get("owner_team") or ""

    # 주관 팀(표시 · 배정)만 바꾼다. 승인할 수 있는 팀은 좁히지 않는다.
    if stage in LAHOM_CS_OWNER_STAGES:  # noqa: FOMS1 — 옛 코드와 같은 이름이라 그대로 둔다
        owner_team = "CS" if cs_owns_orderer_stages(structured_data) else owner_team

    is_assignee_based = stage in ASSIGNEE_APPROVAL_STAGES
    return {
        "stage": stage,
        "title": quest_template.get("title") or "",
        "description": quest_template.get("description") or "",
        "owner_team": owner_team,
        "owner_person": owner_person or "",
        "status": "OPEN",
        "required_approvals": required_teams,
        "team_approvals": {} if is_assignee_based else _blank_team_approvals(required_teams),
        "approval_mode": "assignee" if is_assignee_based else "team",
        "assignee_approval": _blank_assignee_approval() if is_assignee_based else None,
        "created_at": now.isoformat(),
        "updated_at": now.isoformat(),
    }
