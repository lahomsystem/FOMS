"""ERP quest display SSOT — resolve current quest and approval UI fields."""

from __future__ import annotations

import copy
import logging
from typing import Any

logger = logging.getLogger(__name__)

from foms.services.erp_display import manager_display_name, normalize_manager_name
from foms.services.erp_policy import (
    STAGE_LABELS,
    STAGE_NAME_TO_CODE,
    can_modify_domain,
    create_quest_from_template,
    get_quest_template_for_stage,
)
from foms.services.orders.erp_policy_quests import cs_owns_orderer_stages, resolve_required_approval_teams
from foms.services.orders.quest_approve_authz import display_team_axes, quest_approve_allowed
from foms.services.orders.quest_approve_cta import (
    approve_blocked_for,
    build_approve_cta,
    display_quest_title,
)

__all__ = [
    "ACTIVE_QUEST_STATUSES",
    "resolve_current_quest",
    "build_current_quest_payload",
    "resolve_order_role_assignees",
    "assignee_user_ids_from_sd",
    "load_assignee_user_map",
    "load_assignee_user_map_batch",
]

ACTIVE_QUEST_STATUSES = frozenset({"OPEN", "IN_PROGRESS"})


def _stage_aliases(stage: str, stage_code: str) -> set[str]:
    """Collect label/code aliases for matching quest.stage values."""
    stage_label_from_code = STAGE_LABELS.get(stage_code, stage)
    possible = {stage, stage_code, stage_label_from_code}
    if stage in STAGE_NAME_TO_CODE:
        possible.add(STAGE_NAME_TO_CODE[stage])
    if stage_code in STAGE_LABELS:
        possible.add(STAGE_LABELS[stage_code])
    return possible


def resolve_current_quest(
    sd: dict[str, Any],
    stage: str | None,
    stage_code: str | None,
) -> dict[str, Any] | None:
    """Resolve the active (or latest completed) quest for display (display-only synthesis allowed).

    Args:
        sd: Order structured_data.
        stage: Human-readable stage label from ``_erp_get_stage``.
        stage_code: Normalized stage code.

    Returns:
        Quest dict for UI, or None when quest UI should be hidden. 완료된 quest 는
        ``is_done=True`` 가 얹힌 얕은 복사본으로 돌아온다.
    """
    if not stage or not stage_code:
        return None
    if stage_code in ("CONSTRUCTION", "DRAWING"):
        return None

    quests = sd.get("quests") or []
    possible_stages = _stage_aliases(stage, stage_code)
    matching = [
        q for q in quests if isinstance(q, dict) and q.get("stage") in possible_stages
    ]
    if matching:
        active = [
            q
            for q in matching
            if str(q.get("status", "OPEN")).upper() in ACTIVE_QUEST_STATUSES
        ]
        if active:
            sort_key = lambda x: (x.get("created_at") or x.get("updated_at") or "1970-01-01T00:00:00",)
            active.sort(key=sort_key, reverse=True)
            return active[0]
        # 활성 quest 가 없어도 이 단계의 **완료된** quest 는 보여 준다(2026-09-17 — 예전엔 COMPLETED
        # 를 버려 담당자 승인이 끝난 고객컨펌이 "-" 로 보였다). 얕은 복사에 is_done 만 얹는다.
        done = [q for q in matching if str(q.get("status", "OPEN")).upper() == "COMPLETED"]
        if not done:
            return None
        done_key = lambda x: (
            x.get("completed_at") or x.get("updated_at") or x.get("created_at") or "1970-01-01T00:00:00",
        )
        done.sort(key=done_key, reverse=True)
        return {**done[0], "is_done": True}

    quest_tpl = get_quest_template_for_stage(stage)
    if not quest_tpl:
        return None
    temp_quest = create_quest_from_template(stage, None, sd)
    if temp_quest:  # 저장되지 않은 합성 quest — 표시 전용 dict 라 표식을 얹어도 안전하다.
        return {**temp_quest, "is_synthesized": True}
    team_approvals_template = {
        str(team): {"approved": False, "approved_by": None, "approved_at": None}
        for team in quest_tpl.get("required_approvals", []) or []
        if team
    }
    return {
        "stage": stage,
        "title": quest_tpl.get("title", ""),
        "description": quest_tpl.get("description", ""),
        "owner_team": quest_tpl.get("owner_team", ""),
        "status": "OPEN",
        "team_approvals": team_approvals_template,
        "is_synthesized": True,
    }


def _apply_lahom_cs_override(current_quest: dict[str, Any], sd: dict[str, Any], stage: str) -> list[str]:
    """라홈 발주사면 **주관 팀 표시**를 CS 로 바꾸고, 필수 승인 팀을 돌려준다.

    2026-09-13 정정. 예전에는 이 함수가 승인 축까지 ``["CS"]`` 로 좁히고
    ``team_approvals`` 도 CS 한 칸만 남겼다. 그 규칙이 업무와 달랐다 — 실측·고객컨펌은
    CS 와 영업이 함께 주관한다(CS 자가실측, 영업 방문실측). 승인 축은
    :func:`resolve_required_approval_teams` 가 단독으로 답하고, 여기서는
    "누가 주관하는가"(표시·배정)만 바꾼다.

    ``team_approvals`` 를 CS 한 칸으로 줄이던 것도 함께 뺐다 — 필수 팀에 영업이 들어온
    지금 그렇게 하면 영업 승인 기록이 화면에서 사라진다.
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


def _assignee_display_names(
    sd: dict[str, Any],
    stage_code: str,
    current_quest: dict[str, Any],
    order: Any,
    user_map: dict[int, str],
) -> list[str]:
    """Resolve assignee display names for assignee-approval quests."""
    assignments = sd.get("assignments") or {}
    user_ids: list[int] = []
    if stage_code in ("MEASURE", "CONFIRM"):
        user_ids = assignments.get("sales_assignee_user_ids") or []
    elif stage_code == "DRAWING":
        user_ids = assignments.get("drawing_assignee_user_ids") or []
        if not user_ids:
            for a in (assignments.get("drawing_assignees") or []) + (sd.get("drawing_assignees") or []):
                if isinstance(a, dict) and a.get("id"):
                    user_ids.append(a["id"])
    user_ids = [int(uid) for uid in user_ids if isinstance(uid, (int, str)) and str(uid).isdigit()]
    names: list[str] = []
    if user_ids:
        for uid in user_ids:
            mapped = user_map.get(uid)
            if isinstance(mapped, str) and mapped:
                names.append(mapped)
    elif stage_code in ("MEASURE", "CONFIRM"):
        mgr = (
            manager_display_name(sd.get("parties"))
            or getattr(order, "manager_name", None)
            or current_quest.get("owner_person")
            or ""
        )
        if str(mgr).strip():
            names = [str(mgr).strip()]
    return names


def _join_display_names(names: list[str]) -> str:
    """담당자 표시명 목록을 UI용 단일 문자열로 합친다."""
    cleaned = [str(name).strip() for name in names if str(name or "").strip()]
    return ", ".join(cleaned) if cleaned else "-"


def resolve_order_role_assignees(
    sd: dict[str, Any],
    order: Any = None,
    user_map: dict[int, str] | None = None,
) -> dict[str, str]:
    """실측/도면/시공 담당 표시명을 structured_data에서 해석한다.

    Args:
        sd: Order.structured_data
        order: Order ORM(실측 담당 manager fallback용, 선택)
        user_map: user_id → 표시명 (sales/drawing assignee id 해석용)

    Returns:
        measurement_assignee, drawing_assignee, construction_assignee 키를 가진 dict
    """
    user_map = user_map or {}
    assignments = sd.get("assignments") or {}
    shipment = sd.get("shipment") or {}
    parties = sd.get("parties") or {}

    sales_ids: list[int] = []
    for raw in assignments.get("sales_assignee_user_ids") or []:
        if isinstance(raw, int):
            sales_ids.append(raw)
        elif isinstance(raw, str) and raw.isdigit():
            sales_ids.append(int(raw))
    measurement_names = [user_map[uid] for uid in sales_ids if uid in user_map]
    if not measurement_names:
        raw_manager = manager_display_name(parties) or None
        if raw_manager is None and order is not None:
            raw_manager = getattr(order, "manager_name", None)
        try:
            manager_uid = int(raw_manager)  # type: ignore[arg-type]
            if manager_uid in user_map:
                measurement_names = [user_map[manager_uid]]
        except (TypeError, ValueError):
            pass
    if not measurement_names:
        resolved = normalize_manager_name(
            manager_display_name(parties),
            getattr(order, "manager_name", None) if order is not None else "",
        )
        if str(resolved or "").strip() and str(resolved).strip() != "-":
            measurement_names = [str(resolved).strip()]

    drawing_names: list[str] = []
    drawing_ids: list[int] = []
    for assignee in sd.get("drawing_assignees") or []:
        if isinstance(assignee, dict):
            name = str(assignee.get("name") or "").strip()
            if name:
                drawing_names.append(name)
            elif assignee.get("id") is not None:
                try:
                    drawing_ids.append(int(assignee["id"]))
                except (TypeError, ValueError):
                    pass
    for raw in assignments.get("drawing_assignee_user_ids") or []:
        if isinstance(raw, int):
            drawing_ids.append(raw)
        elif isinstance(raw, str) and raw.isdigit():
            drawing_ids.append(int(raw))
    if not drawing_names and drawing_ids:
        drawing_names = [user_map[uid] for uid in dict.fromkeys(drawing_ids) if uid in user_map]
    if not drawing_names:
        drawing_manager = str(shipment.get("drawing_manager") or "").strip()
        if drawing_manager:
            drawing_names = [drawing_manager]
        else:
            for raw in shipment.get("drawing_managers") or []:
                name = str(raw or "").strip()
                if name:
                    drawing_names.append(name)

    construction_names: list[str] = []
    for raw in shipment.get("construction_workers") or []:
        if isinstance(raw, str):
            name = raw.strip()
        elif isinstance(raw, dict):
            name = str(raw.get("name") or "").strip()
        else:
            name = str(raw or "").strip()
        if name and name not in construction_names:
            construction_names.append(name)
    if not construction_names:
        legacy_worker = shipment.get("construction_worker")
        if isinstance(legacy_worker, str) and legacy_worker.strip():
            construction_names = [legacy_worker.strip()]

    return {
        "measurement_assignee": _join_display_names(measurement_names),
        "drawing_assignee": _join_display_names(drawing_names),
        "construction_assignee": _join_display_names(construction_names),
    }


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
    approval_mode = current_quest.get("approval_mode") or (
        "assignee" if stage_code in ("MEASURE", "DRAWING", "CONFIRM") else "team"
    )
    if approval_mode != "assignee":
        return False

    domain = (
        "DRAWING_DOMAIN"
        if stage_code == "DRAWING"
        else ("SALES_DOMAIN" if stage_code in ("MEASURE", "CONFIRM") else None)
    )
    if not domain:
        return False

    # 서버 게이트(`_authorize_quest_approve`)와 **같은 팀 술어**를 먼저 통과해야 한다.
    # 이게 없으면 화면이 "누를 수 있다"고 판단한 버튼을 서버가 403 으로 거부한다
    # (2026-09-13 운영 신고: 영업팀이 라홈 실측 완료를 눌렀다가 거부당했다).
    # ADMIN 은 서버가 role bypass 하므로 여기서도 통과시킨다.
    role = str(getattr(current_user, "role", "") or "").strip().upper()
    if role != "ADMIN":
        # 고객컨펌 → 생산 넘기기는 도면팀 몫(2026-12-15) 같은 단계별 예외까지 서버와 같은 답을 내도록
        # 서버 술어(quest_approve_allowed)를 그대로 쓴다 — 영업 휴대폰에 [생산으로 넘기기]가 떠서
        # 누르면 403 이던 것(2026-12-15 운영 신고).
        required_teams = resolve_required_approval_teams(stage_code, current_quest)
        if required_teams and not quest_approve_allowed(
                current_user, order, stage_code, current_quest, required_teams):
            return False

    # 실측·고객컨펌(SALES_DOMAIN)은 서버 게이트가 **팀 capability 만** 본다 — 담당자 지정·이름
    # 일치는 요구하지 않는다(quest_approve_authz.authorize_quest_approve). 그런데 화면은 여기서
    # 담당자/이름 일치까지 요구해 담당자 칸이 비었거나 다른 이름인 주문은 모바일에서 버튼이
    # 안 뜨고 PC 로 가야 했다(2026-09-20 스테이징 페르소나 검수 P1). 서버와 같은 답을 낸다.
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
    all_approved, missing_teams, team_approvals, required_teams = _compute_approval_state(
        current_quest, stage_key, sd
    )
    approval_mode = current_quest.get("approval_mode") or (
        "assignee" if stage_code_key in ("MEASURE", "DRAWING", "CONFIRM") else "team"
    )
    assignee_display_names = (
        _assignee_display_names(sd, stage_code_key, current_quest, order, user_map or {})
        if approval_mode == "assignee"
        else []
    )
    can_assignee_approve = _compute_can_assignee_approve(
        current_user, order, sd, stage_code_key, current_quest
    )
    cta = build_approve_cta(stage_code_key, order, sd=sd)  # 도면 게이트 == 승인 라우트(2a-2)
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
    """structured_data가 참조하는 담당자 user id 집합(영업/도면 배정)."""
    assignments = sd.get("assignments") or {}
    user_ids: set[int] = set()
    for raw in assignments.get("sales_assignee_user_ids") or []:
        if isinstance(raw, int):
            user_ids.add(raw)
        elif isinstance(raw, str) and raw.isdigit():
            user_ids.add(int(raw))
    for raw in assignments.get("drawing_assignee_user_ids") or []:
        if isinstance(raw, int):
            user_ids.add(raw)
        elif isinstance(raw, str) and raw.isdigit():
            user_ids.add(int(raw))
    for a in (assignments.get("drawing_assignees") or []) + (sd.get("drawing_assignees") or []):
        if isinstance(a, dict) and a.get("id"):
            try:
                user_ids.add(int(a["id"]))
            except (TypeError, ValueError):
                pass
    # parties.manager 는 dict({name,id}) 와 스칼라(이름 문자열·user id) 두 모양을 다 쓴다
    # (실측 대시보드·AS 전달 배정은 normalize_manager_name 으로 둘 다 받는다). dict 를 가정하면
    # 스칼라 주문 한 건이 대시보드 전체를 500 으로 만든다 — 2026-09-09 로컬 재현.
    manager_value = (sd.get("parties") or {}).get("manager")
    manager_raw = manager_value.get("name") if isinstance(manager_value, dict) else manager_value
    if isinstance(manager_raw, int):
        user_ids.add(manager_raw)
    elif isinstance(manager_raw, str) and manager_raw.isdigit():
        user_ids.add(int(manager_raw))
    return user_ids


def _user_id_name_map(db, user_ids: set[int]) -> dict[int, str]:
    """user id 집합 → 표시명 map (1회 in_ 조회)."""
    if not user_ids:
        return {}
    try:
        from models import User

        rows = db.query(User).filter(User.id.in_(user_ids)).all()  # perf-ok: assignee id.in_ from structured_data
    except Exception as exc:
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
