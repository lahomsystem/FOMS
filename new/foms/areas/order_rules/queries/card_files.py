"""주문 카드에 쓰는 첨부와 지나온 일을 읽는다 — DB 를 읽는 곳."""

from sqlalchemy import func
from sqlalchemy.orm import selectinload

from foms.services.drawing_confirm_cleanup import exclude_superseded_drawing_rows
from models import OrderAttachment, OrderEvent


def recent_events(db, order_id, limit):
    """한 주문에서 일어난 일을 새것부터 읽는다."""
    return (
        db.query(OrderEvent)
        .filter(OrderEvent.order_id == order_id)
        .order_by(OrderEvent.created_at.desc())
        .limit(limit)
        .all()
    )


def preview_attachments(db, order_ids, categories):
    """여러 주문의 첨부를 한 번에 읽는다(주문마다 새것부터). 갈래를 주면 그것만 읽는다."""
    q = db.query(OrderAttachment).filter(OrderAttachment.order_id.in_(order_ids))
    if categories is not None:
        q = q.filter(
            func.lower(OrderAttachment.category).in_(sorted(categories))
        )
    return q.order_by(
        OrderAttachment.order_id.asc(), OrderAttachment.created_at.desc()
    ).all()


def detail_attachments(db, order_id, structured_data, limit):
    """한 주문의 첨부를 새것부터 읽는다. 교체된 옛 도면 행은 SQL 에서 뺀다."""
    return (
        exclude_superseded_drawing_rows(
            db.query(OrderAttachment), {order_id: structured_data}
        )
        .filter(OrderAttachment.order_id == order_id)
        .order_by(OrderAttachment.created_at.desc())
        .limit(limit)
        .all()
    )


def count_attachments(db, order_id):
    """한 주문의 첨부 수를 센다."""
    return (
        db.query(func.count(OrderAttachment.id))
        .filter(OrderAttachment.order_id == order_id)
        .scalar()
    )


def attachment_counts(db, order_ids, categories, structured_data_by_order):
    """여러 주문의 첨부 수를 한 번에 센다. 교체된 옛 도면 행은 SQL 에서 빼고, 갈래를 주면 그것만 센다."""
    q = exclude_superseded_drawing_rows(
        db.query(OrderAttachment.order_id, func.count(OrderAttachment.id)),
        structured_data_by_order,
    ).filter(OrderAttachment.order_id.in_(order_ids))
    if categories is not None:
        q = q.filter(func.lower(OrderAttachment.category).in_(sorted(categories)))
    return q.group_by(OrderAttachment.order_id).all()


def events_of_orders(db, order_ids):
    """여러 주문에서 일어난 일을 한 번에 읽는다(주문마다 새것부터, 적은 사람까지)."""
    return (
        db.query(OrderEvent)
        .options(selectinload(OrderEvent.created_by))
        .filter(OrderEvent.order_id.in_(order_ids))
        .order_by(OrderEvent.order_id.asc(), OrderEvent.created_at.desc())
        .all()
    )
