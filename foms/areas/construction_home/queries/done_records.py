"""끝낸 시공 · AS 방문의 증빙과 사진, 오늘 시공 못 한 집을 DB 에서 읽는다."""

from __future__ import annotations

import datetime
from typing import Any

from sqlalchemy import and_, or_, select

from foms.services.orders.as_log import current_reception_entry
from foms.services.orders.construction_visit import VISITED_STATUS
from models import Order, OrderAttachment, OrderConstructionAttempt, OrderEvent, User

_PHOTO_ORDER = (OrderAttachment.sort_order.asc().nulls_last(), OrderAttachment.id.asc())


def fetch_sealed_evidences(db: Any, order_id: int) -> list[Any]:
    """지난 방문에 봉인된 증빙 — 쿼리 1번."""
    return list(db.execute(select(OrderConstructionAttempt.evidence)
                           .where(OrderConstructionAttempt.order_id == order_id)).scalars())


def fetch_visit_evidences(db: Any, order_ids: list[int]) -> list[tuple[int, dict[str, Any]]]:
    """여러 주문에서 제품 일부만 끝낸 방문의 증빙을 (주문 번호, 증빙)으로 — 쿼리 1번."""
    rows = db.execute(select(OrderConstructionAttempt.order_id, OrderConstructionAttempt.evidence)
                      .where(OrderConstructionAttempt.order_id.in_(order_ids), OrderConstructionAttempt.status == VISITED_STATUS))
    return [(order_id, evidence) for order_id, evidence in rows if isinstance(evidence, dict)]


def fetch_done_photos(db: Any, order_id: int, as_log_id: str) -> list[Any]:
    """시공 첨부와, ``as_log_id`` 가 있으면 그 AS 완료 줄에 묶인 첨부까지 — 쿼리 1번."""
    wanted = OrderAttachment.category == "construction"
    if as_log_id:
        wanted = or_(wanted, and_(OrderAttachment.category == "as", OrderAttachment.as_log_id == as_log_id))
    return list(db.execute(select(OrderAttachment).where(OrderAttachment.order_id == order_id, wanted)
                           .order_by(*_PHOTO_ORDER)).scalars())


def load_by_user(db: Any, sd: dict) -> Any:
    """접수한 사람(팀 표기용) — 접수 줄의 ``by_id`` 로 1건만 읽는다. 없으면 None."""
    by_id = (current_reception_entry(sd) or {}).get("by_id")
    return db.get(User, by_id) if db is not None and isinstance(by_id, int) else None


def load_attachments(db: Any, order_id: int, log_id: str) -> list[Any]:
    """그 AS 완료 줄에 묶인 첨부 — 쿼리 1번."""
    stmt = (select(OrderAttachment)
            .where(OrderAttachment.order_id == order_id, OrderAttachment.category == "as",
                   OrderAttachment.as_log_id == log_id)
            .order_by(*_PHOTO_ORDER))
    return list(db.execute(stmt).scalars())


def fetch_failed_orders(db: Any, user_id: int, since: datetime.datetime, shown: list[int], limit: int) -> list[Any]:
    """그 사람이 ``since`` 뒤에 [시공 불가]를 누른 주문 가운데 ``shown`` 에 없는 것(주문 번호 순) — 쿼리 1번."""
    pressed = (db.query(OrderEvent.order_id)
               .filter(OrderEvent.event_type == "CONSTRUCTION_REWORKED",
                       OrderEvent.created_by_user_id == user_id, OrderEvent.created_at >= since))
    query = db.query(Order).filter(Order.active_filter(), Order.id.in_(pressed))
    if shown:
        query = query.filter(Order.id.notin_(shown))
    return query.order_by(Order.id.asc()).limit(limit).all()
