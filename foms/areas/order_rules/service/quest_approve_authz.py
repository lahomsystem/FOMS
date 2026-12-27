"""누가 승인할 수 있는지 가린다."""

from __future__ import annotations

from foms.areas.order_rules.service.assignment import active_assignee_ids
from foms.areas.order_rules.service.policy import normalize_team, team_has_capability
from foms.areas.order_rules.service.policy_constants import DEFAULT_OWNER_TEAM_BY_STAGE
from foms.areas.order_rules.service.quest_policy import resolve_required_approval_teams

# 라우트 데코레이터 ``@role_required(['ADMIN','MANAGER','STAFF'])`` 의 문자열 집합.
# ``role_required`` 는 ``user.role not in roles`` 로 **대소문자 정규화 없이** 비교한다
# (foms/web/auth/routes.py). 화면 판정도 정확히 같은 방식(원문 in 튜플)으로 해야 답이 같다.
QUEST_APPROVE_ROLES: tuple[str, ...] = ("ADMIN", "MANAGER", "STAFF")


def _int_or_none(value):
    """int 변환 실패 시 None."""
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def find_stage_quest(
    sd: dict | None, stage_name: str, stage_code: str
) -> tuple[dict | None, int]:
    """현 단계 quest 와 그 인덱스. 없으면 ``(None, -1)``.

    매칭 규칙은 라우트 원본 그대로 — ``quests`` 리스트를 순회하며
    ``isinstance(q, dict) and q.get("stage") in (stage_name, stage_code)``.

    Args:
        sd: 주문 structured_data dict.
        stage_name: 현재 단계 한글 이름.
        stage_code: 현재 단계 영문 코드.

    Returns:
        (quest dict 또는 None, 인덱스 또는 -1) 튜플.
    """
    quests = (sd or {}).get("quests") or []
    for i, q in enumerate(quests):
        if isinstance(q, dict):
            quest_stage = q.get("stage")
            if quest_stage == stage_name or quest_stage == stage_code:
                return q, i
    return None, -1


def required_teams_for_stage(current_quest: dict | None, stage_code: str) -> list[str]:
    """지금 단계에서 승인해야 하는 팀. 할 일에 적힌 required_approvals 가 먼저고, 없으면 그 단계의 담당 팀이다.

    :param current_quest: 지금 단계의 할 일.
    :param stage_code: 지금 단계의 영문 이름.
    :return: 맞춰 적은 팀 이름 목록.
    """

    # 저장값을 그대로 믿지 않는다 — 승인 팀이 정책보다 좁게 저장된 quest 는 정책이 이긴다.
    teams = [normalize_team(t) for t in resolve_required_approval_teams(stage_code, current_quest) if t]
    if not teams:
        default = DEFAULT_OWNER_TEAM_BY_STAGE.get(stage_code)
        if default:
            teams = [normalize_team(default)]
    return [t for t in teams if t]


def actor_teams_for(
    user,
    order,
    stage_code: str,
    quest: dict | None,
    required_teams: list[str] | None = None,
    *,
    construction_assignee_ids=None,
) -> list[str]:
    """이 사람이 대신해 승인할 수 있는 팀 목록(이미 승인했는지는 보지 않는다).

    주소를 막는 쪽(:func:`authorize_quest_approve`)과 화면(다시 넘기기 단추 · 팀 단추)이 같은 답을 내도록 여기에
    모았다. ADMIN 은 필요한 팀 모두, 승인할 수 없는 등급(VIEWER 등)은 빈 목록이다.

    :param user: 지금 사용자.
    :param order: 주문. 부르는 꼴을 맞추려고 받는다(시공 배정은 ``construction_assignee_ids`` 로 받는다).
    :param stage_code: 지금 단계의 영문 이름.
    :param quest: 지금 단계의 할 일. 없으면 정책의 기본값을 쓴다.
    :param required_teams: 이미 구해 둔 팀이 있으면 그대로 쓴다.
    :param construction_assignee_ids: 시공 단계에 배정된 사람들의 번호. 있으면 배정된 사람만 된다.
    :return: 승인할 수 있는 팀 목록.
    """
    role = (getattr(user, "role", None) or "").strip()
    if not user or role not in QUEST_APPROVE_ROLES:
        return []
    teams = (
        [normalize_team(t) for t in required_teams if t]
        if required_teams
        else required_teams_for_stage(quest, stage_code)
    )
    actor_team = normalize_team(getattr(user, "team", None))
    if stage_code == "CONSTRUCTION":
        if role.upper() == "ADMIN":
            return ["CONSTRUCTION"]
        if construction_assignee_ids:
            uid = _int_or_none(getattr(user, "id", None))
            return ["CONSTRUCTION"] if uid is not None and uid in construction_assignee_ids else []
        return ["CONSTRUCTION"] if team_has_capability(actor_team, ("CS", "SALES", "CONSTRUCTION")) else []
    if role.upper() == "ADMIN":
        return list(teams)
    if stage_code == "CONFIRM":
        # 고객컨펌 → 생산 넘기기는 최종 도면을 올린 도면팀 몫이다. 영업·CS 는 고객컨펌 완료(도면 확정)까지만 한다.
        # 도면팀은 필수 팀 칸(영업·CS) 대신 서므로 슬롯 이름은 필수 팀 그대로 돌려준다.
        return list(teams) if team_has_capability(actor_team, ("DRAWING",)) else []
    return [t for t in teams if team_has_capability(actor_team, [t])]


def quest_approve_allowed(
    user,
    order,
    stage_code: str,
    quest: dict | None,
    required_teams: list[str] | None = None,
    *,
    construction_assignee_ids=None,
) -> bool:
    """현재 사용자가 이 단계 승인 API 에서 200 을 받는가(권한 축만)."""
    return bool(
        actor_teams_for(
            user, order, stage_code, quest, required_teams,
            construction_assignee_ids=construction_assignee_ids,
        )
    )


def approvable_teams_for(
    user,
    order,
    stage_code: str,
    quest: dict | None,
    required_teams: list[str] | None = None,
    *,
    construction_assignee_ids=None,
) -> list[str]:
    """팀 모드에서 아직 승인 안 된 팀 중 현재 사용자가 눌러 200 을 받을 팀. assignee 모드면 빈 목록."""
    quest = quest or {}
    if quest.get("approval_mode", "team") == "assignee":
        return []
    approvals = quest.get("team_approvals") or {}

    def _approved(team: str) -> bool:
        record = approvals.get(str(team)) or approvals.get(team)
        return bool(record.get("approved")) if isinstance(record, dict) else bool(record)

    return [
        t
        for t in actor_teams_for(
            user, order, stage_code, quest, required_teams,
            construction_assignee_ids=construction_assignee_ids,
        )
        if not _approved(t)
    ]


def display_team_axes(
    user,
    order,
    stage_code: str,
    quest: dict,
    required_teams: list[str],
    *,
    approval_mode: str,
    cta: dict,
) -> tuple[list[str], bool]:
    """화면에 줄 두 값 ``(approvable_teams, can_retransition)``.

    * ``approvable_teams``: 팀이 승인하는 할 일에서만 준다. 끝난 할 일은 빈 목록이다. 저장되지 않은 임시 할 일은
      RECEIVED · CS 에서만 준다. 생산 · 완료 · AS 는 보드의 단추가 일을 하고, PRODUCTION 할 일은 만들지 않는다.
    * ``can_retransition``: 할 일은 끝났는데 단계가 안 넘어간 때, 서버가 다시 넘기기를 받아 주는지와 같은 답.
    """
    is_done = bool(quest.get("is_done"))
    is_synth = bool(quest.get("is_synthesized"))
    # 도면을 확인하지 않아 막힌 주문은 관리자가 아니면 팀 단추와 다시 넘기기 단추를 보이지 않는다.
    if cta.get("approve_blocked") and str(getattr(user, "role", "") or "").strip().upper() != "ADMIN":
        return [], False
    if is_done or approval_mode != "team" or (is_synth and stage_code not in ("RECEIVED", "CS")):
        approvable: list[str] = []
    else:
        approvable = approvable_teams_for(user, order, stage_code, quest, required_teams)
    can_retransition = bool(
        is_done
        and cta.get("advances_stage")
        and not cta.get("command_required")
        and user is not None
        and quest_approve_allowed(user, order, stage_code, quest, required_teams)
    )
    return approvable, can_retransition


def _authorize_override(role: str, override_reason: str) -> tuple[bool, int, str]:
    """긴급 오버라이드를 허락할지. 관리자만, 까닭을 적었을 때만 된다."""
    if role not in ("ADMIN", "MANAGER"):
        return (False, 403, "긴급 오버라이드는 관리자만 가능합니다.")
    if not override_reason:
        return (False, 422, "오버라이드 승인은 사유(override_reason)가 필수입니다.")
    return (True, 200, "")


def _authorize_construction(db, user, order, stage_code: str, current_quest: dict | None) -> tuple[bool, int, str]:
    """시공 승인을 허락할지. 배정된 사람이 있으면 그 사람만, 아무도 없으면 팀 자격으로 본다."""
    assigned = active_assignee_ids(db, order.id, "CONSTRUCTION")
    if quest_approve_allowed(user, order, stage_code, current_quest, construction_assignee_ids=assigned):
        return (True, 200, "")
    if assigned:
        return (False, 403, "이 주문에 배정된 시공 담당자만 승인할 수 있습니다.")
    return (False, 403, "시공 승인 권한이 없는 팀입니다.")


def authorize_quest_approve(
    db, user, order, stage_code: str, current_quest: dict | None, *,
    emergency_override: bool = False,
    override_reason: str = "",
) -> tuple[bool, int, str]:
    """할 일을 승인할 권한이 있는지 본다. 단계를 바꾸거나 기록하지는 않는다.

    누르는 사람의 팀이 지금 단계에서 승인해야 하는 팀이어야 한다. 시공은 배정된 사람의 번호로 본다. 관리자가
    대신 승인하려면 까닭을 적어야 한다. DRAWING · CONFIRM 을 막는 일은 부르는 쪽이 먼저 한다.

    :param db: DB 세션(시공 배정을 찾는다).
    :param user: 승인하는 사람.
    :param order: 주문.
    :param stage_code: 지금 단계의 영문 이름.
    :param current_quest: 지금 단계의 할 일.
    :param emergency_override: 관리자가 대신 승인하는지.
    :param override_reason: 대신 승인하는 까닭.
    :return: (되는지, 번호, 글). 되면 ``(True, 200, "")``.
    """
    role = (getattr(user, "role", None) or "").strip().upper()

    # 관리자 오버라이드: 사유 필수(감사). role/team 불일치를 override_reason 으로만 뚫는다.
    if emergency_override:
        return _authorize_override(role, override_reason)

    # ADMIN 은 그대로 된다.
    if role == "ADMIN":
        return (True, 200, "")

    # 시공은 배정된 사람의 번호로 본다(주문에 적힌 이름은 쓰지 않는다).
    if stage_code == "CONSTRUCTION":
        return _authorize_construction(db, user, order, stage_code, current_quest)

    # 일반: actor team = 현 단계 필수 승인 팀(dynamic). 화면과 같은 술어를 쓴다.
    if quest_approve_allowed(user, order, stage_code, current_quest):
        return (True, 200, "")
    return (False, 403, "현재 단계 승인 권한이 없는 팀입니다. (오버라이드가 필요합니다.)")


def _slot_approved(quest: dict | None, team: str) -> bool:
    """quest.team_approvals 의 해당 칸이 이미 승인됐는가(approvable_teams_for 와 같은 판정)."""
    approvals = (quest or {}).get("team_approvals") or {}
    record = approvals.get(str(team)) or approvals.get(team)
    return bool(record.get("approved")) if isinstance(record, dict) else bool(record)


def _slot_candidates(db, user, order, stage_code: str, quest: dict | None) -> list[str]:
    """승인을 적을 수 있는 칸 — 아직 승인 안 된 자격 팀. 이미 승인된 칸은 넣지 않는다.

    승인 기록은 덮어쓰지 않는다. CS·영업 두 팀이 필요한 quest 에서 CS 가 이미 승인했는데 CS
    자격만 가진 다른 사람이 또 누르면, CS 칸을 돌려줄 때 먼저 승인한 사람과 시각이 지워진다.
    """
    construction_assignee_ids = None
    if stage_code == "CONSTRUCTION":
        construction_assignee_ids = active_assignee_ids(db, order.id, "CONSTRUCTION")

    cands = approvable_teams_for(
        user, order, stage_code, quest,
        construction_assignee_ids=construction_assignee_ids,
    )
    if cands:
        return cands
    # approvable_teams_for 는 담당자 승인 방식이면 늘 비어 있다. 그때도 칸은 자격 팀에서 고른다.
    teams = actor_teams_for(
        user, order, stage_code, quest,
        construction_assignee_ids=construction_assignee_ids,
    )
    return [t for t in teams if not _slot_approved(quest, t)]


def approval_slot_team(
    db,
    user,
    order,
    stage_code: str,
    quest: dict | None,
    *,
    payload_team: str = "",
    emergency_override: bool = False,
) -> str | None:
    """승인 기록을 적을 슬롯 팀 — actor 의 소속 팀이 아니라 **필수 팀 중 actor 가 자격을 갖는 팀**.

    완료 판정(:func:`check_quest_approvals_complete`)은 필수 팀 이름이 정확히 같은지만 본다.
    경리팀이 CS 필수 quest 를 승인할 때 칸을 ``ACCOUNTING`` 으로 적으면 CS 칸은 계속 비어
    보인다. 실제로 누른 팀은 라우트가 슬롯 값의 ``by_team`` 에 따로 남긴다.

    Args:
        db: DB 세션(시공 배정 조회용).
        user: 승인 주체(role/team/id).
        order: 대상 주문.
        stage_code: 현재 단계 영문 코드.
        quest: 현재 단계 quest dict.
        payload_team: 요청 본문이 지정한 팀(정규화 전 원문). ADMIN 이나 긴급 오버라이드면 그대로
            쓰고, 나머지는 후보에 있을 때만 쓴다.
        emergency_override: 관리자 오버라이드 요청 여부.

    Returns:
        슬롯 키로 쓸 팀 코드. 후보가 없으면 ``None`` 이고, 라우트가 actor 팀 칸에 적는다.
    """
    role = (getattr(user, "role", None) or "").strip().upper()
    wanted = normalize_team(payload_team)
    if (role == "ADMIN" or emergency_override) and wanted:
        return wanted

    cands = _slot_candidates(db, user, order, stage_code, quest)
    if not cands:
        return None
    if wanted and wanted in cands:
        return wanted
    return cands[0]
