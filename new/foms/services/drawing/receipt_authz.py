"""도면 고객컨펌 완료 권한 판정 한 곳(순수 판정, 쓰기 없음).

고객컨펌 완료 라우트와 다른 구역이 함께 쓰도록 services 에 둔다. 판정 순서는
도면팀 → 도메인 권한 → SALES 배정 행(id 대조) → 배정이 하나도 없을 때만 담당자 이름 대조다.
"""
from collections.abc import Collection
from typing import Any

from foms.services.erp_display import manager_display_name
from foms.services.erp_policy import can_modify_domain, get_assignee_ids
from foms.services.orders.assignment import active_assignee_ids
from foms.services.orders.manager_names import order_manager_match_names
from foms.services.orders.order_mutation_policy import team_has_capability


def _manager_names(order: Any, s_data: Any) -> set:
    """이 주문의 영업 담당자로 볼 수 있는 이름 집합(소문자)."""
    names = set()
    parties = (s_data.get('parties') or {}) if isinstance(s_data, dict) else {}
    manager_name_sd = manager_display_name(parties)
    if manager_name_sd:
        names.add(manager_name_sd.lower())
    # MULTI-MGR-01: 담당자 여러 명.
    names.update(order_manager_match_names(s_data))

    manager_name_col = (getattr(order, 'manager_name', '') or '').strip()
    if manager_name_col:
        names.add(manager_name_col.lower())

    workflow = (s_data.get('workflow') or {}) if isinstance(s_data, dict) else {}
    current_quest = (workflow.get('current_quest') or {})
    owner_person = (current_quest.get('owner_person') or '').strip()
    if owner_person:
        names.add(owner_person.lower())
    return names


def is_drawing_team_user(user: Any) -> bool:
    """도면팀(별칭 팀 포함)인가 — 고객컨펌 완료 라우트의 문과 판정이 함께 쓴다."""
    return bool(user is not None and team_has_capability(getattr(user, 'team', None), ("DRAWING",)))


def can_confirm_drawing_receipt(
    db: Any, order: Any, user: Any, s_data: Any, *,
    emergency_override: Any = False, override_reason: Any = '',
    sales_assignee_ids: Collection[int] | None = None,
) -> bool:
    """이 사용자가 이 주문의 도면 고객컨펌 완료를 할 수 있는지 판정한다.

    Args:
        db: 활성 DB 세션(배정 행 조회용).
        order: 대상 주문.
        user: 요청 사용자.
        s_data: 주문 structured_data(읽기만 한다).
        emergency_override: 권한 소유 축 override 원값(MANAGER 의 도메인 넘기).
        override_reason: 그 사유.
        sales_assignee_ids: 미리 읽어 둔 SALES 배정 사용자 번호. 주면 배정 행을 조회하지 않는다.

    Returns:
        확정할 수 있으면 True.
    """
    # 도면팀은 담당이 아니어도 모든 주문의 고객컨펌 완료를 할 수 있다.
    if is_drawing_team_user(user):
        return True
    if can_modify_domain(user, order, 'SALES_DOMAIN', emergency_override, override_reason):
        return True

    # 주문 생성 시 owner 는 OrderAssignment(SALES) 행에만 남는다(ORDER-CREATE-01)
    # — 이름 대조보다 id 대조가 먼저다(F9: owner STAFF 가 403 받던 것).
    if sales_assignee_ids is None:
        sales_assignee_ids = active_assignee_ids(db, order.id, 'SALES')
    if user.id in sales_assignee_ids:
        return True

    # 배정 행이 하나도 없을 때만 이름 대조로 물러선다.
    if get_assignee_ids(order, 'SALES_DOMAIN'):
        return False
    names = _manager_names(order, s_data)
    user_name = (getattr(user, 'name', '') or '').strip().lower()
    user_username = (getattr(user, 'username', '') or '').strip().lower()
    return user_name in names or user_username in names


__all__ = ["can_confirm_drawing_receipt", "is_drawing_team_user"]
