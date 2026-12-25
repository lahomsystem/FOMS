"""home.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

from flask import abort

from foms.services.orders.order_mutation_policy import user_can_read_order
from models import Order


def _home_order_or_404(db, order_id: int, user) -> Order:
    """작업 시트가 여는 주문 하나 — 살아 있는 ERP 주문이고 이 사람이 읽을 수 있는 주문(``user_can_read_order``)만.

    회사 직원은 모든 주문을 읽으므로 지금과 같다. 켜진 프리랜서는 자기 주문(연결 표 · 내가 만든 초안)만 — 남의 주문은 없는
    주문과 같은 404 다(있는지 알리지 않는다, 2026-11-27 옛 생산 보드 없애기 §3-2). 프리랜서 문지기가 주소 번호를 먼저 보고, 여기가 둘째 겹.
    """
    order = (
        db.query(Order)
        .filter(Order.id == order_id, Order.active_filter(), Order.is_erp_order.is_(True))
        .first()
    )
    if order is None or not user_can_read_order(user, order):
        abort(404)
    return order
