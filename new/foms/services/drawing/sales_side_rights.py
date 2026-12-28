"""도면에서 '영업 쪽'인 사람인지 가리는 판정(읽기만 한다).

도면 작업실의 수정 요청 · 요청 취소 단추와 다른 구역이 같은 잣대를 쓰도록 여기에 둔다.
"""
from typing import Any

from foms.services.erp_display import _can_modify_sales_domain


def is_sales_side(user: Any, order: Any, s_data: Any) -> bool:
    """관리자이거나, 영업 쪽 권한이 있으면서 도면팀이 아닌 사람인가.

    Args:
        user: 요청 사용자. 로그인하지 않았으면 None.
        order: 대상 주문.
        s_data: 주문 structured_data(읽기만 한다).

    Returns:
        영업 쪽이면 True.
    """
    if not user:
        return False
    if user.role == 'ADMIN':
        return True
    if (getattr(user, 'team', None) or '').strip() == 'DRAWING':
        return False
    return bool(_can_modify_sales_domain(user, order, s_data, False, None))


__all__ = ["is_sales_side"]
