"""도면 마법사에 쓸 자료를 DB 에서 읽는다."""

from models import Order


def _load_order(db, order_id):
    """살아 있는 ERP 주문을 읽는다. 지운 주문과 임시 저장한 주문은 빼고, 없으면 None 을 준다."""
    return db.query(Order).filter(
        Order.id == order_id,
        Order.active_filter(),
        Order.is_erp_order.is_(True),
    ).first()
