"""내역 창의 [거리 지금 재기] — 고른 집을 지사 거점에서 바로 잰다."""

from __future__ import annotations

from typing import Any, Iterable, Mapping

from foms.services.installer_pay.branch_distance import origin_of
from foms.services.installer_pay.distance import measure_now

__all__ = ["measure_branch_now"]


def measure_branch_now(db: Any, orders: Iterable[Any], measure: Mapping[str, Any], converter: Any) -> dict[str, list[int]]:
    """고른 집을 그 자리에서 잰다(많아야 20곳 · 15초, 한 집마다 커밋). 못 잰 것은 밤에 다시 잰다."""
    place = origin_of(measure)
    orders = list(orders)
    if place is None:
        return {"ok": [], "later": sorted(int(o.id) for o in orders), "route_fail": []}
    return measure_now(db, orders, origin=place, converter=converter)
