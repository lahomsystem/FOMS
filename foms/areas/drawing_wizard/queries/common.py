"""도면 마법사에 쓸 자료를 DB 에서 읽는다."""

from models import Order


def _load_order(db, order_id):
    """활성 ERP 주문을 로드한다(soft-delete·draft 제외). 없으면 None."""
    return db.query(Order).filter(
        Order.id == order_id,
        Order.active_filter(),
        Order.is_erp_order.is_(True),
    ).first()
