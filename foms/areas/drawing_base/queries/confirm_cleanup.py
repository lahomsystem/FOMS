"""도면 확정 때 지난 요청 정리에 쓸 자료를 DB 에서 읽는다."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from sqlalchemy import inspect as sa_inspect
from sqlalchemy.orm.util import identity_key

from models import Order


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
