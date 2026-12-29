"""주문 보류를 켰는지, 누가 바꿀 수 있는지."""

from __future__ import annotations

from typing import Any

from foms.services.erp_permissions import can_edit_erp
from foms.services.order_hold.scope import enabled, factory_badge, read_hold_doc
from foms.services.orders.order_mutation_policy import user_can
from foms.services.production.part_access import can_revert_completed


def staff_can_change(user: Any) -> bool:
    """직원이 보류를 걸고 풀 수 있는지. 주문을 고칠 수 있는 사람과 같다."""
    return can_edit_erp(user) and user_can("ERP_EDIT", user)


def can_change_hold(user: Any) -> bool:
    """보류를 걸고 풀 수 있는지. 주문을 고칠 수 있는 직원과 공장의 반장 · 관리자다. 시공일은 주문을 고칠 수 있는 직원만 바꾼다."""
    return staff_can_change(user) or can_revert_completed(user)


def is_owned_by_partner(sd: Any, partner_org_id: Any) -> bool:
    """지금 보류의 확인 담당이 그 협력사인지. 협력사는 이런 보류만 풀거나 바꾼다."""
    owner = read_hold_doc(sd).get("owner") or {}
    return owner.get("kind") == "partner" and owner.get("id") == partner_org_id


def can_release(user: Any, order: Any) -> bool:
    """주문을 넘기면서 보류까지 풀 수 있는지. 협력사는 자기 회사가 확인하는 보류만, 공장은 반장과 관리자만 푼다."""
    if user is None:
        return False
    if user.role == "PARTNER":
        return is_owned_by_partner(order.structured_data, user.partner_org_id)
    return can_change_hold(user)


def stops_work(sd: Any) -> bool:
    """공장의 보류가 카드와 공정 칸을 막는지. 주문 보류를 켜면 막지 않는다."""
    return bool(factory_badge(sd)) and not enabled()
