"""잔금 표시를 만든다."""

from __future__ import annotations

from typing import Any, Optional

from foms.services.auth.freelancer_lists import is_list_freelancer
from foms.services.erp_display import _ensure_dict
from foms.services.erp_template_filters import payment_confirmed_bool
from foms.services.orders.order_mutation_policy import normalize_team


def sees_balance(user: Any) -> bool:
    """잔금 표기를 볼 사람인가 — 사무실 직원(관리자 포함)만. 시공팀 · 프리랜서 · 협력사 계정은 아니다."""
    if user is None or getattr(user, 'partner_org_id', None) is not None or is_list_freelancer(user):
        return False
    return getattr(user, 'role', None) == 'ADMIN' or normalize_team(getattr(user, 'team', None)) != 'CONSTRUCTION'


def balance_confirmed(order: Any) -> bool:
    """주문의 '잔금 확인'을 눌렀는가(보는 사람과 상관없는 값)."""
    payment = _ensure_dict(_ensure_dict(getattr(order, 'structured_data', None)).get('payment'))
    return payment_confirmed_bool(payment.get('balance_confirmed'))


def balance_paid(order: Any, user: Any) -> Optional[bool]:
    """'잔금 확인'을 눌렀는가. 볼 수 없는 사람이면 None(화면에 아무 표시도 싣지 않는다)."""
    return balance_confirmed(order) if sees_balance(user) else None


__all__ = ['balance_confirmed', 'balance_paid', 'sees_balance']
