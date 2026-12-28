"""자재 통계에 쓸 자료를 읽는다. 지운 주문과 시험 주문은 뺀다."""

from __future__ import annotations

import datetime
from typing import Any

from sqlalchemy import func, or_, select, union
from sqlalchemy.orm import Session

from foms.areas.production_materials.schemas.materials_stats import DONE_EVENT, U
from foms.services.drawing_wizard_part_memory import TEST_ORDER_PREFIX
from models import Order, OrderEvent, ProductionMaterial, ProductionMaterialNone


def _real_orders() -> tuple[Any, ...]:
    return (Order.not_deleted_filter(), ~Order.customer_name.startswith(TEST_ORDER_PREFIX))


def _uses_in(lo: datetime.datetime, hi: datetime.datetime, factory: int) -> list[Any]:
    where = [U.created_at >= lo, U.created_at < hi, *_real_orders()]
    if factory:
        where.append(U.factory == factory)
    return where


def materials_with_prev(db: Session, lo: datetime.datetime, hi: datetime.datetime, factory: int) -> list[Any]:
    """쿼리 1 — 자재 목록 + 자재마다 앞 기간 합계."""
    prev = (select(U.material_id.label("mid"), func.sum(U.qty).label("q"))
            .join(Order, Order.id == U.order_id)
            .where(U.material_id.isnot(None), *_uses_in(lo, hi, factory))
            .group_by(U.material_id).subquery())
    M = ProductionMaterial
    return db.execute(
        select(M.id, M.name, M.unit, M.category, M.pinned, M.active, prev.c.q)
        .outerjoin(prev, prev.c.mid == M.id)
        .order_by(M.active.desc(), M.sort_order, M.id)).all()


def period_rows(db: Session, lo: datetime.datetime, hi: datetime.datetime, factory: int) -> list[Any]:
    """쿼리 2 — 기간 기록 줄."""
    return db.execute(
        select(U.order_id, U.drawing_ident, U.material_id, U.material_name, U.category, U.unit, U.model_no, U.qty,
               U.created_at, U.updated_at, U.created_by_name, U.updated_by_name)
        .join(Order, Order.id == U.order_id)
        .where(*_uses_in(lo, hi, factory))).all()


def _done_ids(lo: datetime.datetime, hi: datetime.datetime) -> Any:
    return (select(OrderEvent.order_id)
            .where(OrderEvent.event_type == DONE_EVENT, OrderEvent.created_at >= lo, OrderEvent.created_at < hi)
            .distinct())


def orders_in_period(db: Session, lo: datetime.datetime, hi: datetime.datetime, factory: int) -> list[Any]:
    """쿼리 3 — 기록이 있거나 기간 안에 생산이 끝난 주문의 ``structured_data``."""
    done = _done_ids(lo, hi)
    rec = select(U.order_id).where(U.created_at >= lo, U.created_at < hi, *([U.factory == factory] if factory else []))
    return db.execute(
        select(Order.id, Order.customer_name, Order.structured_data, Order.id.in_(done).label("done"))
        .where(or_(Order.id.in_(rec), Order.id.in_(done)), *_real_orders())).all()


def entered_pairs(db: Session, order_ids: list[int]) -> set[tuple[int, str]]:
    """쿼리 4 — 대상 주문에서 기록이나 "자재 없음" 표지가 있는 장(언제 넣었든)."""
    if not order_ids:
        return set()
    N = ProductionMaterialNone
    rows = db.execute(union(
        select(U.order_id, U.drawing_ident).where(U.order_id.in_(order_ids)),
        select(N.order_id, N.drawing_ident).where(N.order_id.in_(order_ids)))).all()
    return {(int(r[0]), str(r[1])) for r in rows}
