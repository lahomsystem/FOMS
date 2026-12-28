"""ERP domain permission helpers."""

from __future__ import annotations

from typing import List, Optional

from foms.services.orders.erp_policy_constants import DEFAULT_OWNER_TEAM_BY_STAGE
from foms.services.orders.order_mutation_policy import team_has_capability


def get_assignee_ids(order, domain: str) -> List[int]:
    """주문의 특정 도메인에 대한 담당자 user_id 목록을 반환한다."""
    if not order or not order.structured_data:
        return []

    assignments = order.structured_data.get("assignments") or {}

    def _normalize_ids(values):
        out = []
        for value in values or []:
            try:
                out.append(int(value))
            except (TypeError, ValueError):
                continue
        return out

    if domain == "SALES_DOMAIN":
        return _normalize_ids(assignments.get("sales_assignee_user_ids") or [])
    if domain == "DRAWING_DOMAIN":
        ids = _normalize_ids(assignments.get("drawing_assignee_user_ids"))
        if ids:
            return ids
        legacy = assignments.get("drawing_assignees") or order.structured_data.get("drawing_assignees") or []
        legacy_ids = []
        for assignee in legacy:
            if not isinstance(assignee, dict):
                continue
            user_id = assignee.get("user_id", assignee.get("id"))
            try:
                legacy_ids.append(int(user_id))
            except (TypeError, ValueError):
                continue
        return legacy_ids
    return []


def can_modify_domain(
    user,
    order,
    domain: str,
    emergency_override: bool = False,
    override_reason: Optional[str] = None,
) -> bool:
    """사용자가 주문의 특정 도메인을 수정할 수 있는지 검사한다."""
    if not user:
        return False
    if user.role == "ADMIN":
        return True
    if domain in ("SALES_DOMAIN", "DRAWING_DOMAIN"):
        allowed_ids = get_assignee_ids(order, domain)
        if user.id in allowed_ids:
            return True
        if domain == "SALES_DOMAIN" and is_partner_order_cs_staff(user, order):
            return True
        if user.role == "MANAGER" and emergency_override and override_reason:
            return True
        return False
    return can_modify_by_team_policy(user, order, domain, emergency_override, override_reason)


def is_partner_order_cs_staff(user, order) -> bool:
    """외부 협력사 주문이고 사용자가 CS 업무 권한을 가진 우리 직원인가(스펙 §16).

    협력사 주문의 담당은 협력사 직원이라(우리 시스템 밖 사람) 우리 쪽 영업 몫(도면 수정 요청 ·
    도면 받음 확인 등)은 CS 팀이 대신 맡는다. 협력사 계정 자신은 ``partner_org_id`` 가 있어 빠진다.
    """
    if not user or not order or getattr(order, "partner_org_id", None) is None:
        return False
    if getattr(user, "partner_org_id", None) is not None:
        return False
    if (getattr(user, "role", None) or "").upper() not in ("STAFF", "MANAGER"):
        return False
    return team_has_capability(getattr(user, "team", None), ("CS",))


def can_modify_by_team_policy(
    user,
    order,
    domain: str,
    emergency_override: bool = False,
    override_reason: Optional[str] = None,
) -> bool:
    """팀 기반 권한 검사 (PRODUCTION, CONSTRUCTION, CS, AS 등)."""
    if not user or not order:
        return False
    if user.role == "MANAGER" and emergency_override and override_reason:
        return True
    if not order.structured_data or not order.structured_data.get("workflow"):
        return False

    current_stage = order.structured_data["workflow"].get("stage")
    if not current_stage:
        return False
    owner_team = DEFAULT_OWNER_TEAM_BY_STAGE.get(current_stage)
    if not owner_team:
        return False
    return user.team == owner_team


def is_drawing_workbench_participant(user, order) -> bool:
    """도면 담당자(지정), 도면팀(DRAWING) 소속, 또는 관리자."""
    if not user or not order:
        return False
    if user.role == "ADMIN":
        return True
    try:
        uid = int(user.id)
    except (TypeError, ValueError):
        return False
    if uid in get_assignee_ids(order, "DRAWING_DOMAIN"):
        return True
    if (getattr(user, "team", None) or "").strip() == "DRAWING":
        return True
    return False


def can_transfer_drawing(user, order) -> bool:
    """도면 전달(첫 전달·수정본 전달·마법사 전달 대기) 권한 술어 — 화면과 서버가 함께 쓴다.

    ADMIN 또는 지정 도면 담당만 참이다. 도면 담당이 한 명도 없으면 누구도 참이 아니다
    (서버가 담당 미지정 400 으로 막는다). 도면팀 소속만으로는 전달할 수 없다(M14-a).
    MANAGER 의 사유 있는 긴급 오버라이드는 서버 ``perform_drawing_transfer`` 에만 있다 —
    화면 버튼은 켜지 않는다.
    """
    if not user or not order:
        return False
    assignee_ids = get_assignee_ids(order, "DRAWING_DOMAIN")
    if not assignee_ids:
        return False
    if getattr(user, "role", None) == "ADMIN":
        return True
    try:
        uid = int(user.id)
    except (TypeError, ValueError):
        return False
    return uid in assignee_ids


def _is_active_internal(user) -> bool:
    """활성이고 협력사 소속이 아닌 사내 사용자인지."""
    if not user or getattr(user, "is_active", None) is False:
        return False
    return getattr(user, "partner_org_id", None) is None


def is_drawing_team_member(user) -> bool:
    """도면팀 사람인지 — 관리자는 제외한다(설계서 2026-12-19 §12-3).

    도면 능력이 있는 팀(겸직 팀 포함)의 STAFF · MANAGER 만 True. 관리자 · 영업 · 생산 · 협력사 · 비활성은 False.
    관리자까지 넣어야 하는 곳은 이 함수 결과에 ``role == 'ADMIN'`` 을 따로 더한다.

    Args:
        user: 사용자 객체(None 허용). ``role`` · ``team`` · ``is_active`` · ``partner_org_id`` 를 읽는다.

    Returns:
        활성 · 협력사 아님이고 STAFF · MANAGER 이면서 도면 능력 팀이면 True.
    """
    if not _is_active_internal(user):
        return False
    role = str(getattr(user, "role", None) or "").strip().upper()
    return role in ("STAFF", "MANAGER") and team_has_capability(getattr(user, "team", None), ("DRAWING",))


def can_set_sheet_factory(user) -> bool:
    """도면 장의 공장(1공장 · 2공장) 지정 권한 — 도면팀 누구나 + 관리자(설계서 2026-11-23 §5-1 · C3′). 주문을 받지 않는다.

    그 주문 도면 담당이 아니어도, 담당이 없는 주문도 된다(전달 권한 :func:`can_transfer_drawing` 은 넓히지 않는다).
    앞문 정책 ``DRAWING_TEAM`` 은 MANAGER 를 팀과 상관없이 지나보내므로(정책 엔진 3단계) 생산팀 MANAGER 는 이 술어가 막는다.

    Args:
        user: 사용자 객체(None 허용). ``role`` · ``team`` · ``is_active`` · ``partner_org_id`` 를 읽는다.

    Returns:
        활성 · 협력사 아님이고, ``role == 'ADMIN'`` 이거나 :func:`is_drawing_team_member` 이면 True. VIEWER · 다른 팀은 False.
    """
    if not _is_active_internal(user):
        return False
    role = str(getattr(user, "role", None) or "").strip().upper()
    return role == "ADMIN" or is_drawing_team_member(user)


def has_pending_unchecked_drawing_revision_requests(structured_data: object) -> bool:
    """REQUEST_REVISION 이벤트 중 review_check.checked가 아직 False인 항목이 있으면 True."""
    if not isinstance(structured_data, dict):
        return False
    for h in structured_data.get("drawing_transfer_history") or []:
        if not isinstance(h, dict) or h.get("action") != "REQUEST_REVISION":
            continue
        review = h.get("review_check") if isinstance(h.get("review_check"), dict) else {}
        if not bool(review.get("checked")):
            return True
    return False


__all__ = [
    "can_modify_by_team_policy",
    "can_transfer_drawing",
    "can_modify_domain",
    "get_assignee_ids",
    "is_drawing_workbench_participant",
    "has_pending_unchecked_drawing_revision_requests",
]
