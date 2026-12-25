"""지금 단계의 할 일과 승인 상태를 화면에 보일 꼴로 만든다."""

from __future__ import annotations

import copy
import logging
from typing import Any

from foms.areas.order_rules.queries.quest_people import find_users
from foms.areas.order_rules.service.display_names import manager_display_name, normalize_manager_name
from foms.areas.order_rules.service.permissions import can_modify_domain
from foms.areas.order_rules.service.policy_constants import STAGE_LABELS, STAGE_NAME_TO_CODE
from foms.areas.order_rules.service.quest_approve_authz import display_team_axes, quest_approve_allowed
from foms.areas.order_rules.service.quest_approve_cta import approve_blocked_for, build_approve_cta, display_quest_title
from foms.areas.order_rules.service.quest_policy import (
    create_quest_from_template,
    cs_owns_orderer_stages,
    resolve_required_approval_teams,
)

logger = logging.getLogger(__name__)
ACTIVE_QUEST_STATUSES = frozenset({"OPEN", "IN_PROGRESS"})
DONE_QUEST_STATUSES = frozenset({"COMPLETED"})


def _stage_aliases(stage: str, stage_code: str) -> set[str]:
    """Collect label/code aliases for matching quest.stage values."""
    stage_label_from_code = STAGE_LABELS.get(stage_code, stage)
    possible = {stage, stage_code, stage_label_from_code}
    if stage in STAGE_NAME_TO_CODE:
        possible.add(STAGE_NAME_TO_CODE[stage])
    if stage_code in STAGE_LABELS:
        possible.add(STAGE_LABELS[stage_code])
    return possible


def _newest_first(quests: list[dict[str, Any]], *time_fields: str) -> list[dict[str, Any]]:
    """적힌 때가 늦은 것부터. 때는 ``time_fields`` 가운데 먼저 채워진 칸을 본다."""

    def written_at(quest: dict[str, Any]) -> Any:
        return next((quest[field] for field in time_fields if quest.get(field)), "1970-01-01T00:00:00")

    return sorted(quests, key=written_at, reverse=True)


def _quests_with_status(quests: list[dict[str, Any]], statuses: frozenset[str]) -> list[dict[str, Any]]:
    """상태가 ``statuses`` 안에 드는 할 일. 상태가 없으면 OPEN 으로 본다."""
    return [quest for quest in quests if str(quest.get("status", "OPEN")).upper() in statuses]


def resolve_current_quest(
    sd: dict[str, Any],
    stage: str | None,
    stage_code: str | None,
) -> dict[str, Any] | None:
    """화면에 보일 이 단계의 할 일. 저장된 것이 없으면 틀로 만들어 보여 주기만 한다.

    Args:
        sd: 주문의 structured_data.
        stage: 단계 이름.
        stage_code: 단계 코드.

    Returns:
        할 일 dict. 할 일 칸을 숨겨야 하면 None. 끝난 할 일은 ``is_done=True``, 저장되지 않은
        할 일은 ``is_synthesized=True`` 를 얹은 복사본으로 돌려준다.
    """
    if not stage or not stage_code:
        return None
    if stage_code in ("CONSTRUCTION", "DRAWING"):
        return None

    possible_stages = _stage_aliases(stage, stage_code)
    matching = [q for q in sd.get("quests") or [] if isinstance(q, dict) and q.get("stage") in possible_stages]
    if not matching:
        made = create_quest_from_template(stage, None, sd)
        return {**made, "is_synthesized": True} if made else None

    active = _quests_with_status(matching, ACTIVE_QUEST_STATUSES)
    if active:
        return _newest_first(active, "created_at", "updated_at")[0]
    # 끝난 할 일도 보여 준다. 버리면 승인이 끝난 단계가 "-" 로 보인다.
    done = _quests_with_status(matching, DONE_QUEST_STATUSES)
    if done:
        return {**_newest_first(done, "completed_at", "updated_at", "created_at")[0], "is_done": True}
    return None


def _apply_lahom_cs_override(current_quest: dict[str, Any], sd: dict[str, Any], stage: str) -> list[str]:
    """우리 브랜드 발주사면 **주관 팀 표시**를 CS 로 바꾸고, 필수 승인 팀을 돌려준다.

    실측 · 고객컨펌은 CS 와 영업이 함께 주관한다(CS 자가실측, 영업 방문실측). 누가 승인할 수
    있는지는 :func:`resolve_required_approval_teams` 만 답하고, 여기서는 "누가 주관하는가"
    (표시 · 배정)만 바꾼다. ``team_approvals`` 는 줄이지 않는다. 줄이면 영업 승인 기록이
    화면에서 사라진다.
    """
    if stage in ("실측", "MEASURE", "고객컨펌", "CONFIRM"):
        if cs_owns_orderer_stages(sd):
            current_quest["owner_team"] = "CS"
    return list(resolve_required_approval_teams(stage, current_quest))


def _compute_approval_state(
    current_quest: dict[str, Any],
    stage: str,
    sd: dict[str, Any],
) -> tuple[bool, list[str], dict[str, bool], list[str]]:
    """Return all_approved, missing_teams, team_approvals, required_teams."""
    quest_status = str(current_quest.get("status", "OPEN")).upper()
    approval_mode = current_quest.get("approval_mode") or (
        "assignee" if stage in ("실측", "MEASURE", "도면", "DRAWING", "고객컨펌", "CONFIRM") else "team"
    )
    required_teams = _apply_lahom_cs_override(current_quest, sd, stage)
    team_approvals_raw = current_quest.get("team_approvals") or {}

    if approval_mode == "assignee":
        assignee = current_quest.get("assignee_approval") or {}
        approved = bool(assignee.get("approved")) or quest_status == "COMPLETED"
        return approved, [], {}, required_teams

    missing_teams: list[str] = []
    team_approvals: dict[str, bool] = {}
    all_approved = False

    if quest_status == "OPEN":
        missing_teams = required_teams.copy() if required_teams else []
        team_approvals = {team: False for team in required_teams}
    elif quest_status == "COMPLETED":
        team_approvals = {team: True for team in required_teams}
        all_approved = True
    else:
        if not required_teams:
            all_approved = quest_status == "COMPLETED"
        else:
            for team in required_teams:
                ad = team_approvals_raw.get(str(team)) or team_approvals_raw.get(team)
                team_approvals[team] = (
                    ad.get("approved", False)
                    if isinstance(ad, dict)
                    else bool(ad) if ad is not None else False
                )
            missing_teams = [t for t in required_teams if not team_approvals.get(t, False)]
            all_approved = len(missing_teams) == 0

    return all_approved, missing_teams, team_approvals, required_teams


def _number_or_none(value: Any) -> int | None:
    """정수로 바꾼 값. 바꿀 수 없으면 None."""
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _user_ids_in(values: Any) -> list[int]:
    """목록에서 직원 번호로 읽을 수 있는 것(정수와 숫자 글자)만 뽑는다."""
    return [
        value if isinstance(value, int) else int(value)
        for value in values or []
        if isinstance(value, int) or (isinstance(value, str) and value.isdigit())
    ]


def _drawing_assignee_rows(sd: dict[str, Any]) -> list[Any]:
    """도면 담당자 줄. 배정 칸과 주문 바로 아래, 두 군데에 저장돼 있다."""
    assignments = sd.get("assignments") or {}
    return (assignments.get("drawing_assignees") or []) + (sd.get("drawing_assignees") or [])


def _stage_assignee_ids(sd: dict[str, Any], stage_code: str) -> list[int]:
    """이 단계를 승인할 담당자의 직원 번호."""
    assignments = sd.get("assignments") or {}
    found: list[Any] = []
    if stage_code in ("MEASURE", "CONFIRM"):
        found = assignments.get("sales_assignee_user_ids") or []
    elif stage_code == "DRAWING":
        found = assignments.get("drawing_assignee_user_ids") or [
            row["id"] for row in _drawing_assignee_rows(sd) if isinstance(row, dict) and row.get("id")
        ]
    return [int(uid) for uid in found if isinstance(uid, (int, str)) and str(uid).isdigit()]


def _assignee_display_names(
    sd: dict[str, Any],
    stage_code: str,
    current_quest: dict[str, Any],
    order: Any,
    user_map: dict[int, str],
) -> list[str]:
    """담당자가 승인하는 할 일의 담당자 이름. 배정된 사람이 없으면 주문 담당자를 보여 준다."""
    user_ids = _stage_assignee_ids(sd, stage_code)
    if user_ids:
        mapped = [user_map.get(uid) for uid in user_ids]
        return [name for name in mapped if isinstance(name, str) and name]
    if stage_code not in ("MEASURE", "CONFIRM"):
        return []
    manager = (
        manager_display_name(sd.get("parties"))
        or getattr(order, "manager_name", None)
        or current_quest.get("owner_person")
        or ""
    )
    name = str(manager).strip()
    return [name] if name else []


def _join_display_names(names: list[str]) -> str:
    """담당자 표시명 목록을 UI용 단일 문자열로 합친다."""
    cleaned = [str(name).strip() for name in names if str(name or "").strip()]
    return ", ".join(cleaned) if cleaned else "-"


def _measurement_names(sd: dict[str, Any], order: Any, user_map: dict[int, str]) -> list[str]:
    """실측 담당. 배정된 영업 담당, 번호로 적힌 주문 담당자, 이름으로 적힌 주문 담당자 차례로 찾는다."""
    assigned = _user_ids_in((sd.get("assignments") or {}).get("sales_assignee_user_ids"))
    names = [user_map[uid] for uid in assigned if uid in user_map]
    if names:
        return names
    manager = manager_display_name(sd.get("parties") or {})
    manager_id = _number_or_none(manager or getattr(order, "manager_name", None))
    if manager_id in user_map:
        return [user_map[manager_id]]
    resolved = normalize_manager_name(manager, getattr(order, "manager_name", None) if order is not None else "")
    name = str(resolved or "").strip()
    return [name] if name and name != "-" else []


def _drawing_names(sd: dict[str, Any], user_map: dict[int, str]) -> list[str]:
    """도면 담당. 이름이 적힌 배정, 번호만 있는 배정, 출고 칸의 도면 담당자 차례로 찾는다."""
    names: list[str] = []
    ids: list[int | None] = []
    for assignee in sd.get("drawing_assignees") or []:
        if isinstance(assignee, dict):
            name = str(assignee.get("name") or "").strip()
            if name:
                names.append(name)
            else:
                ids.append(_number_or_none(assignee.get("id")))
    ids += _user_ids_in((sd.get("assignments") or {}).get("drawing_assignee_user_ids"))
    if names:
        return names
    names = [user_map[uid] for uid in dict.fromkeys(ids) if uid in user_map]
    return names or _drawing_manager_names(sd.get("shipment") or {})


def _drawing_manager_names(shipment: dict[str, Any]) -> list[str]:
    """출고 칸에 적힌 도면 담당자. 한 명 칸이 먼저이고, 비었으면 여러 명 칸을 본다."""
    drawing_manager = str(shipment.get("drawing_manager") or "").strip()
    if drawing_manager:
        return [drawing_manager]
    names = [str(raw or "").strip() for raw in shipment.get("drawing_managers") or []]
    return [name for name in names if name]


def _construction_names(shipment: dict[str, Any]) -> list[str]:
    """시공 기사. 같은 이름은 한 번만 보이고, 목록이 비었으면 예전 한 명 칸을 본다."""
    workers = [raw.get("name") if isinstance(raw, dict) else raw for raw in shipment.get("construction_workers") or []]
    names = [str(worker or "").strip() for worker in workers]
    unique = [name for name in dict.fromkeys(names) if name]
    if unique:
        return unique
    legacy_worker = shipment.get("construction_worker")
    return [legacy_worker.strip()] if isinstance(legacy_worker, str) and legacy_worker.strip() else []


def resolve_order_role_assignees(
    sd: dict[str, Any],
    order: Any = None,
    user_map: dict[int, str] | None = None,
) -> dict[str, str]:
    """실측 · 도면 · 시공 담당자의 이름을 주문 자료에서 찾는다.

    Args:
        sd: 주문의 structured_data.
        order: 주문. 자료에 담당자가 없을 때 ``manager_name`` 을 본다(선택).
        user_map: 직원 번호 → 이름.

    Returns:
        measurement_assignee, drawing_assignee, construction_assignee 키를 가진 dict
    """
    user_map = user_map or {}
    return {
        "measurement_assignee": _join_display_names(_measurement_names(sd, order, user_map)),
        "drawing_assignee": _join_display_names(_drawing_names(sd, user_map)),
        "construction_assignee": _join_display_names(_construction_names(sd.get("shipment") or {})),
    }


def _approval_mode(current_quest: dict[str, Any], stage_code: str) -> str:
    """담당자가 승인하는지(assignee) 팀이 승인하는지(team). 적혀 있지 않으면 단계로 정한다."""
    return current_quest.get("approval_mode") or (
        "assignee" if stage_code in ("MEASURE", "DRAWING", "CONFIRM") else "team"
    )


def _compute_can_assignee_approve(
    current_user: Any,
    order: Any,
    sd: dict[str, Any],
    stage_code: str,
    current_quest: dict[str, Any],
) -> bool:
    """Whether current_user may approve an assignee-mode quest."""
    if not current_user or not current_quest:
        return False
    if _approval_mode(current_quest, stage_code) != "assignee":
        return False

    domain = (
        "DRAWING_DOMAIN"
        if stage_code == "DRAWING"
        else ("SALES_DOMAIN" if stage_code in ("MEASURE", "CONFIRM") else None)
    )
    if not domain:
        return False

    # 서버가 승인을 받을 때 보는 팀 조건을 여기서도 먼저 본다. 빠지면 화면이 내민 버튼을
    # 서버가 403 으로 거부한다. ADMIN 은 서버가 그냥 통과시키므로 여기서도 통과시킨다.
    role = str(getattr(current_user, "role", "") or "").strip().upper()
    if role != "ADMIN":
        # 단계마다 다른 예외(고객컨펌에서 생산으로 넘기기는 도면팀 몫)까지 서버와 같은 답이
        # 나오도록 서버가 쓰는 함수를 그대로 부른다.
        required_teams = resolve_required_approval_teams(stage_code, current_quest)
        if required_teams and not quest_approve_allowed(
                current_user, order, stage_code, current_quest, required_teams):
            return False

    # 실측 · 고객컨펌은 서버가 팀만 보고 담당자 지정이나 이름은 따지지 않는다
    # (quest_approve_authz.authorize_quest_approve). 여기서 더 따지면 담당자 칸이 비었거나
    # 이름이 다른 주문에서 버튼이 뜨지 않는다.
    if domain == "SALES_DOMAIN":
        return True

    can_assignee = can_modify_domain(current_user, order, domain, False, None)
    if can_assignee:
        return True

    return False


def build_current_quest_payload(
    *,
    sd: dict[str, Any],
    stage: str | None,
    stage_code: str | None,
    order: Any,
    current_user: Any = None,
    user_map: dict[int, str] | None = None,
) -> dict[str, Any] | None:
    """Build template-ready current_quest payload for queue/detail views."""
    current_quest = resolve_current_quest(sd, stage, stage_code)
    if not current_quest:
        return None
    current_quest = copy.deepcopy(current_quest)

    stage_key = stage if isinstance(stage, str) else ""
    stage_code_key = stage_code or STAGE_NAME_TO_CODE.get(stage_key, stage_key)
    all_approved, missing_teams, team_approvals, required_teams = _compute_approval_state(current_quest, stage_key, sd)
    approval_mode = _approval_mode(current_quest, stage_code_key)
    assignee_display_names = []
    if approval_mode == "assignee":
        assignee_display_names = _assignee_display_names(sd, stage_code_key, current_quest, order, user_map or {})
    can_assignee_approve = _compute_can_assignee_approve(current_user, order, sd, stage_code_key, current_quest)
    cta = build_approve_cta(stage_code_key, order, sd=sd)  # 도면이 없어 막히는 조건은 승인 주소와 같다
    can_assignee_approve = can_assignee_approve and not approve_blocked_for(current_user, cta)
    approvable_teams, can_retransition = display_team_axes(
        current_user, order, stage_code_key, current_quest, required_teams,
        approval_mode=approval_mode, cta=cta,
    )

    return {
        "title": display_quest_title(stage_code_key, current_quest.get("title")),
        "description": current_quest.get("description", ""),
        "owner_team": current_quest.get("owner_team", ""),
        "status": current_quest.get("status", "OPEN"),
        "all_approved": all_approved,
        "missing_teams": missing_teams,
        "required_approvals": required_teams,
        "team_approvals": team_approvals,
        "approval_mode": approval_mode,
        "assignee_approval": current_quest.get("assignee_approval") or {},
        "assignee_display_names": assignee_display_names,
        "can_assignee_approve": can_assignee_approve,
        "is_done": bool(current_quest.get("is_done")),
        "is_synthesized": bool(current_quest.get("is_synthesized")),
        "approvable_teams": approvable_teams,
        "can_retransition": can_retransition,
        **cta,
    }


def assignee_user_ids_from_sd(sd: dict[str, Any]) -> set[int]:
    """주문 자료에 적힌 담당자(영업 · 도면 · 주문 담당자)의 직원 번호."""
    assignments = sd.get("assignments") or {}
    user_ids = set(_user_ids_in(assignments.get("sales_assignee_user_ids")))
    user_ids.update(_user_ids_in(assignments.get("drawing_assignee_user_ids")))
    for row in _drawing_assignee_rows(sd):
        row_id = _number_or_none(row.get("id") or None) if isinstance(row, dict) else None
        if row_id is not None:
            user_ids.add(row_id)
    # parties.manager 는 dict({name, id})로도, 이름이나 번호 하나로도 저장돼 있다.
    manager = (sd.get("parties") or {}).get("manager")
    user_ids.update(_user_ids_in([manager.get("name") if isinstance(manager, dict) else manager]))
    return user_ids


def _user_id_name_map(db, user_ids: set[int]) -> dict[int, str]:
    """직원 번호 → 이름. 한 번만 조회한다."""
    if not user_ids:
        return {}
    try:
        rows = find_users(db, user_ids)
    except Exception as exc:  # noqa: BLE001 — 이름을 못 읽어도 주문 화면은 떠야 한다
        logger.warning("load_assignee_user_map failed: %s", exc)
        return {}
    out: dict[int, str] = {}
    for u in rows:
        uid = getattr(u, "id", None)
        name = getattr(u, "name", None)
        if isinstance(uid, int) and isinstance(name, str) and name:
            out[uid] = name
    return out


def load_assignee_user_map(db, sd: dict[str, Any]) -> dict[int, str]:
    """Load user id → display name map for assignee ids referenced in structured_data."""
    return _user_id_name_map(db, assignee_user_ids_from_sd(sd))


def load_assignee_user_map_batch(db, sds: list[dict[str, Any]]) -> dict[int, str]:
    """여러 structured_data의 담당자 id를 합집합으로 1회 조회(모바일 큐 N+1 제거).

    id로 키된 map이므로 각 주문은 자신이 참조하는 id만 조회하던 결과와 동일하게 동작한다.
    """
    all_ids: set[int] = set()
    for sd in sds:
        all_ids |= assignee_user_ids_from_sd(sd or {})
    return _user_id_name_map(db, all_ids)
