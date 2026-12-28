"""출고 화면 '잔금 완료' 배지 판정(사장님 2026-12-24) — 시안 ``docs/design/mockups/pc-shipment-balance-paid-badge.html`` 안 2.

출고 담당은 특별한 예외가 없으면 잔금을 다 받은 주문에만 시공자를 배정한다. 배정하는 자리에서 바로 보이게 이름 옆 배지와
시공자 이름판 안내로 알린다. 배정을 막지는 않는다.

- 주문 화면에서 '잔금 확인'을 누른 주문만 '잔금 완료'다. 받을 잔금이 0원이어도 누르지 않았으면 붙이지 않는다.
- 사무실 직원에게만 보인다. 시공 기사님 · 프리랜서 · 협력사 계정에는 아무것도 내보내지 않는다.

순수 함수만 둔다(쿼리 0 — 화면이 이미 읽은 ``structured_data`` 만 본다).
"""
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
