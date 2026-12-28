"""AI 도면팀원이 읽는 그림 기억과 주문의 조회.

``Kept`` 는 시험 주문과 휴지통 주문의 줄을 빼는 규칙이다. 마법사 구역의 것이라 부르는 쪽이 건네준다.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Query, Session

from models import DrawingPartMemory, Order

Kept = Callable[[Query], Query]


def _picked_by_person(query: Query) -> Query:
    return query.filter(DrawingPartMemory.src == 'user', DrawingPartMemory.active.is_(True))


def picked_labels(db: Session, kept: Kept, start: datetime, end: datetime) -> list[Any]:
    """그 사이에 사람이 고른 그림의 (AI 짐작, 고른 이름표)."""
    return (_picked_by_person(kept(db.query(DrawingPartMemory.ai, DrawingPartMemory.label)))
            .filter(DrawingPartMemory.updated_at >= start, DrawingPartMemory.updated_at < end).all())


def count_new(db: Session, kept: Kept, start: datetime, end: datetime) -> int:
    """그 사이에 새로 생긴 기억 줄 수."""
    return kept(db.query(DrawingPartMemory.id)).filter(DrawingPartMemory.created_at >= start,
                                                       DrawingPartMemory.created_at < end).count()


def touched_orders(db: Session, kept: Kept, start: datetime, end: datetime, limit: int) -> list[int]:
    """그 사이에 그림을 다룬 주문 번호."""
    return [oid for (oid,) in kept(db.query(DrawingPartMemory.order_id))
            .filter(DrawingPartMemory.updated_at >= start, DrawingPartMemory.updated_at < end)
            .distinct().limit(limit).all()]


def order_docs(db: Session, order_ids: list[int]) -> list[Any]:
    """주문들의 저장된 문서."""
    return [sd for (sd,) in db.query(Order.structured_data).filter(Order.id.in_(order_ids)).all()]


def orders_with_product(db: Session, order_ids: list[int]) -> list[Any]:
    """주문들의 (번호, 저장된 문서, 제품 이름). 주문 번호 순이다."""
    return (db.query(Order.id, Order.structured_data, Order.product)
            .filter(Order.id.in_(order_ids)).order_by(Order.id).all())


def comparable_rows(db: Session, kept: Kept, since: datetime, limit: int) -> list[DrawingPartMemory]:
    """사람이 고른 줄 가운데 그림 특징이 있어 서로 견줄 수 있는 것. 최근 것부터다."""
    return (_picked_by_person(kept(db.query(DrawingPartMemory)))
            .filter(DrawingPartMemory.feat.isnot(None), DrawingPartMemory.updated_at >= since)
            .order_by(DrawingPartMemory.updated_at.desc()).limit(limit).all())


def rows_by_id(db: Session, ids: list[int]) -> dict[int, DrawingPartMemory]:
    """기억 줄을 번호로 찾는다."""
    return {r.id: r for r in db.query(DrawingPartMemory).filter(DrawingPartMemory.id.in_(ids)).all()}


def rows_after(db: Session, kept: Kept, *, since: datetime | None, after: int, limit: int) -> list[DrawingPartMemory]:
    """``after`` 다음 번호부터의 기억 줄. ``since`` 가 있으면 그 뒤에 바뀐 것만이다."""
    q = kept(db.query(DrawingPartMemory)).filter(DrawingPartMemory.id > after)
    if since is not None:
        q = q.filter(DrawingPartMemory.updated_at >= since)
    return q.order_by(DrawingPartMemory.id.asc()).limit(limit).all()


def orders_after(db: Session, kept: Kept, *, since: datetime | None, after: int, limit: int) -> list[int]:
    """그림 기억이 있는 주문 번호를 ``after`` 다음부터 차례로 준다."""
    q = kept(db.query(DrawingPartMemory.order_id)).filter(DrawingPartMemory.order_id > after)
    if since is not None:
        q = q.filter(DrawingPartMemory.updated_at >= since)
    return [oid for (oid,) in q.distinct().order_by(DrawingPartMemory.order_id.asc()).limit(limit).all()]


def label_rows(db: Session, kept: Kept) -> list[Any]:
    """기억 줄 모두의 이름표 · AI 짐작 · 누가 붙였는지 · 쓰는 중인지 · 특징 판."""
    return kept(db.query(DrawingPartMemory.label, DrawingPartMemory.ai, DrawingPartMemory.src,
                         DrawingPartMemory.active, DrawingPartMemory.feat_v)).all()
