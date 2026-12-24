"""도면 작업실의 보내기 창과 고객컨펌 창을 '내 할 일'에서 열 때 넘길 값."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session, scoped_session

from foms.areas.my_tasks.queries.mine import my_orders
from foms.areas.my_tasks.queries.order import whole_order
from foms.core.order_doc import read_doc
from foms.services.drawing.receipt_authz import can_confirm_drawing_receipt
from foms.services.drawing.sales_side_rights import is_sales_side
from foms.services.orders.confirm_drawing_gate import effective_drawing_status
from foms.services.orders.drawing_confirm_partial_view import build_ok_scope
from foms.services.orders.drawing_customer_send_view import build_customer_send_view
from models import Order

__all__ = ["AlreadyHandled", "NotMyOrder", "dialog_values"]

#: 여기서 여는 창의 열쇠. 넘기기 · 요청 고치기 · 전달 취소는 도면 작업실에서만 한다.
_OPENED_HERE = frozenset({"send", "resend", "ok", "ok_no_customer"})


class NotMyOrder(LookupError):
    """없는 주문이거나 내 주문이 아니다."""


class AlreadyHandled(ValueError):
    """고객 컨펌을 더 기다리지 않는 주문이다."""


def dialog_values(db: Session | scoped_session, user: Any, order_id: int) -> dict[str, Any]:
    """두 창의 틀이 받는 값. 도면 작업실이 같은 주문에 넘기는 값과 같다.

    Raises:
        NotMyOrder: 없는 주문이거나 내 주문이 아닐 때.
        AlreadyHandled: 고객 컨펌이 이미 끝났거나 도면이 되돌아갔을 때.
    """
    mine = my_orders(db, user, only=order_id)
    order = whole_order(db, order_id) if mine else None
    if order is None:
        raise NotMyOrder(order_id)
    if not mine[0].awaits_confirm:
        raise AlreadyHandled(order_id)

    doc = read_doc(order.structured_data)
    can_confirm = can_confirm_drawing_receipt(db, order, user, doc)
    return {
        "order": order,
        "customer_name": _customer_name(doc),
        "drawing_files": list(doc.get("drawing_current_files") or []),
        "ok_scope": build_ok_scope(doc),
        "customer_send": _customer_send(db, order, doc, user, can_confirm),
        "can_confirm_receipt": can_confirm,
        "can_cancel_transfer": False,
        "mobile_handoff_files": [],
    }


def _customer_name(doc: dict[str, Any]) -> str:
    customer = (doc.get("parties") or {}).get("customer") or {}
    return customer.get("name") or "-"


def _customer_send(
    db: Session | scoped_session, order: Order, doc: dict[str, Any], user: Any, can_confirm: bool
) -> dict[str, Any]:
    """도면 작업실의 값에서 여기서 열지 않는 창의 것을 뺀다."""
    view = build_customer_send_view(
        db,
        order,
        doc,
        user,
        drawing_status=effective_drawing_status(doc),
        sales_side=is_sales_side(user, order, doc),
        can_confirm_receipt=can_confirm,
        can_cancel_revision=False,
        is_admin=user.role == "ADMIN",
        is_drawing_participant=False,
        drawing_mobile_buttons=0,
    )
    bar = [button for button in view["bar"] if button["key"] in _OPENED_HERE]
    return {**view, "bar": bar, "handover": {}, "edit_revision": {}}
