"""가까운 일정 후보가 될 주문을 읽는다."""

from __future__ import annotations

from sqlalchemy import and_, func, or_
from sqlalchemy.orm import Query, Session, load_only, selectinload

from models import Order, OrderScheduleDate

#: 한 번에 읽는 후보 수. 번호가 큰 주문부터 읽는다.
_MOST_CANDIDATES = 2500


def construction_candidates(
    db: Session, ref_date: str, exclude_id: int | None, excluded_statuses: tuple[str, ...]
) -> list[Order]:
    """기준일이나 그 뒤에 시공이 잡힌 주문을 읽는다."""
    query = (
        db.query(Order)
        .options(
            load_only(
                Order.id,
                Order.address,
                Order.status,
                Order.shipping_scheduled_date,
                Order.scheduled_date,
                Order.is_erp_order,
                Order.structured_data,
                Order.customer_name,
                Order.lat,
                Order.lng,
                Order.geocode_status,
            ),
            selectinload(Order.schedule_dates),
        )
        .outerjoin(
            OrderScheduleDate,
            and_(Order.id == OrderScheduleDate.order_id, OrderScheduleDate.kind == "construction"),
        )
        .filter(
            Order.active_filter(),
            ~Order.status.in_(excluded_statuses),
            or_(
                Order.scheduled_date >= ref_date,
                and_(OrderScheduleDate.id.isnot(None), OrderScheduleDate.date >= ref_date),
                and_(
                    Order.is_erp_order.is_(True),
                    func.jsonb_extract_path_text(Order.structured_data, "schedule", "construction", "date")
                    >= ref_date,
                ),
            ),
        )
        .distinct()
    )
    return _newest_first(query, exclude_id)


def measurement_candidates(
    db: Session, ref_date: str, exclude_id: int | None, excluded_statuses: tuple[str, ...]
) -> list[Order]:
    """기준일이나 그 뒤에 실측이 잡힌 주문을 읽는다. 자가실측과 지방 주문은 뺀다."""
    query = (
        db.query(Order)
        .options(
            load_only(
                Order.id,
                Order.address,
                Order.status,
                Order.measurement_time,
                Order.manager_name,
                Order.is_erp_order,
                Order.is_regional,
                Order.is_self_measurement,
                Order.structured_data,
                Order.customer_name,
                Order.lat,
                Order.lng,
                Order.geocode_status,
            ),
            selectinload(Order.schedule_dates),
        )
        .join(
            OrderScheduleDate,
            and_(
                Order.id == OrderScheduleDate.order_id,
                OrderScheduleDate.kind == "measurement",
                OrderScheduleDate.date >= ref_date,
            ),
        )
        .filter(
            Order.active_filter(),
            ~Order.status.in_(excluded_statuses),
            Order.is_self_measurement.isnot(True),
            Order.is_regional.isnot(True),
        )
        .distinct()
    )
    return _newest_first(query, exclude_id)


def _newest_first(query: Query[Order], exclude_id: int | None) -> list[Order]:
    """기준 주문을 빼고 번호가 큰 것부터 정한 수만큼 읽는다."""
    if exclude_id:
        query = query.filter(Order.id != exclude_id)
    return query.order_by(Order.id.desc()).limit(_MOST_CANDIDATES).all()
