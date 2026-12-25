"""날짜와 상태로 지도에 올릴 주문을 DB 에서 찾는다."""

from sqlalchemy import or_

from foms.areas.site_map.schemas.map_filters import _normalize_map_status_filter
from foms.services.erp_display import self_measurement_four_checks_done
from foms.services.measurement_read_model import apply_measurement_dashboard_order_scope
from models import Order, OrderScheduleDate


def _query_map_orders(db, *, date_filter=None, status_filter=None, dashboard=None, limit=100):
    query = db.query(Order).filter(Order.active_filter())

    # 자가실측 상태는 플래그 있는 주문만 포함. 지방주문(is_regional)도 실측 대시보드에 표시.
    if dashboard == 'measurement':
        query = apply_measurement_dashboard_order_scope(query)
    else:
        query = query.filter(
            Order.is_regional != True,
            ~Order.status.in_(['SELF_MEASUREMENT', 'SELF_MEASURED'])
        )

    normalized_status = _normalize_map_status_filter(status_filter)
    if dashboard == 'measurement':
        # 실측 대시보드 지도는 항상 실측 상태만 보여준다.
        normalized_status = 'MEASURE'
    if normalized_status and normalized_status != 'ALL':
        if normalized_status == 'MEASURE':
            query = query.filter(Order.status.in_(['MEASURE', 'MEASURED']))
        else:
            query = query.filter(Order.status == normalized_status)

    if date_filter:
        query = query.join(OrderScheduleDate, Order.id == OrderScheduleDate.order_id)
        if dashboard == 'measurement':
            query = query.filter(
                OrderScheduleDate.kind == 'measurement',
                OrderScheduleDate.date == date_filter
            )
        else:
            query = query.filter(
                or_(
                    OrderScheduleDate.date == date_filter,
                    Order.received_date == date_filter,
                    Order.as_received_date == date_filter,
                    Order.as_completed_date == date_filter
                )
            )
        query = query.distinct(Order.id)

    orders = query.order_by(Order.id.desc()).limit(limit).all()

    if dashboard == 'measurement':
        orders = [o for o in orders if not self_measurement_four_checks_done(o)]

    return orders
