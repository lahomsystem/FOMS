"""도면 확정 때 지난 요청 정리에 쓸 자료를 DB 에서 읽는다."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from sqlalchemy import and_, func, or_
from sqlalchemy import inspect as sa_inspect
from sqlalchemy.orm.util import identity_key

from models import Order, OrderAttachment

_DRAWING_CATEGORY = "drawing"


def load_structured_data_by_order(db: Any, order_ids: Iterable[int]) -> dict[int, Any]:
    """주문들의 ``structured_data`` — 이 세션에 이미 올라온 주문은 다시 읽지 않는다.

    대시보드 호출자는 같은 요청에서 주문을 이미 읽었다. identity map 의 행을 그대로 쓰고,
    없거나 structured_data 가 아직 안 읽힌 주문만 ``in_`` 한 번으로 읽는다(N+1 없음).

    Args:
        db: SQLAlchemy 세션.
        order_ids: 대상 주문 id.

    Returns:
        ``{order_id: structured_data}`` — 없는 주문은 빠진다.
    """
    out: dict[int, Any] = {}
    missing: list[int] = []
    for oid in sorted({int(o) for o in order_ids if o}):
        loaded = db.identity_map.get(identity_key(Order, oid))
        if isinstance(loaded, Order) and "structured_data" not in sa_inspect(loaded).unloaded:
            out[oid] = loaded.structured_data
        else:
            missing.append(oid)
    if missing:
        rows = (
            db.query(Order.id, Order.structured_data)
            .filter(Order.id.in_(missing))
            .all()
        )
        out.update({int(oid): sd for oid, sd in rows})
    return out


def _superseded_clause(keys_by_order: Mapping[int, list[str]]) -> Any:
    """``도면 AND 주문별 옛 key`` 조건."""
    per_order = [
        and_(OrderAttachment.order_id == oid, OrderAttachment.storage_key.in_(keys))
        for oid, keys in keys_by_order.items()
    ]
    return and_(func.lower(OrderAttachment.category) == _DRAWING_CATEGORY, or_(*per_order))


def without_superseded_rows(query: Any, keys_by_order: Mapping[int, list[str]]) -> Any:
    """첨부 쿼리에서 주문별 옛 도면 행을 뺀다. ``keys_by_order`` 는 비어 있지 않아야 한다."""
    # category·storage_key 는 NOT NULL 이라 NOT(...) 이 NULL 로 새지 않는다.
    return query.filter(~_superseded_clause(keys_by_order))


def count_superseded_rows(db: Any, keys_by_order: Mapping[int, list[str]]) -> dict[int, int]:
    """주문별로 살아 있는 옛 도면 행 수(쿼리 1회). 지운 행은 전역 필터가 거른다."""
    rows = (
        db.query(OrderAttachment.order_id, func.count(OrderAttachment.id))
        .filter(_superseded_clause(keys_by_order))
        .group_by(OrderAttachment.order_id)
        .all()
    )
    return {int(oid): int(cnt or 0) for oid, cnt in rows}


def read_drawing_rows(db: Any, order_id: int) -> list[OrderAttachment]:
    """주문의 살아 있는 도면 첨부 행을 올린 때가 새것인 차례로 읽는다."""
    return (
        db.query(OrderAttachment)
        .filter(
            OrderAttachment.order_id == order_id,
            func.lower(OrderAttachment.category) == _DRAWING_CATEGORY,
        )
        .order_by(OrderAttachment.created_at.desc(), OrderAttachment.id.desc())
        .all()
    )
