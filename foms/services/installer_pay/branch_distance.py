"""설치 시공비 — 지사 거점에서 실측한 집까지 거리 재기(수당-002).

밤 일꾼(:func:`foms.services.installer_pay.distance.run_nightly`)이 :func:`branch_runs` 를 부르고, 내역 창의 [거리 지금 재기]가
:func:`measure_branch_now` 를 부른다. 거점 주소를 달이 지난 뒤에 넣는 일이 많아서, 본사와 달리 지난달에 실측한 집도 잰다.
"""
from __future__ import annotations

from datetime import date
from typing import Any, Iterable, Mapping, Optional

from foms.services.geocode_helpers import STATUS_SUCCESS
from foms.services.installer_pay.adjust import shift_month
from foms.services.installer_pay.branch_orders import branch_labels, branch_order_query, is_branch_order, measure_days
from foms.services.installer_pay.branch_rules import branch_workers
from foms.services.installer_pay.distance import measure_now, month_window, origin_key_for

__all__ = ["branch_runs", "measure_branch_now", "origin_of"]

Place = tuple[str, float, float]


def origin_of(measure: Optional[Mapping[str, Any]]) -> Optional[Place]:
    """실측비 기준의 거점 → ``(origin_key, lat, lng)``. 좌표가 없으면 None."""
    origin = (measure or {}).get("origin") or {}
    key = origin_key_for(origin.get("lat"), origin.get("lng"))
    return (key, float(origin["lat"]), float(origin["lng"])) if key else None


def branch_runs(db: Any, settings: Any, today: date) -> list[tuple[Place, list[Any]]]:
    """거점마다 ``(거점, 잴 만한 주문들)``. 지난달 ~ 다음 달에 실측일이 있는 집만."""
    this = today.strftime("%Y-%m")
    wanted: dict[Place, list[tuple[str, list[str]]]] = {}
    for month in (shift_month(this, -1), this, shift_month(this, 1)):
        for worker, rules in branch_workers(settings or {}, month):
            if place := origin_of(rules["measure"]):
                wanted.setdefault(place, []).append((month, branch_labels(worker)))
    if not wanted:
        return []
    first, last = month_window(today)
    labels = [x for rows in wanted.values() for _m, names in rows for x in names]
    orders = [o for o in branch_order_query(db, labels, first, last)
              if o.geocode_status == STATUS_SUCCESS and o.lat is not None and o.lng is not None and o.address_hash]
    return [(place, [o for o in orders if any(is_branch_order(o, names) and measure_days(o, m) for m, names in rows)])
            for place, rows in wanted.items()]


def measure_branch_now(db: Any, orders: Iterable[Any], measure: Mapping[str, Any], converter: Any) -> dict[str, list[int]]:
    """고른 집을 그 자리에서 잰다(많아야 20곳 · 15초, 한 집마다 커밋). 못 잰 것은 밤에 다시 잰다."""
    place = origin_of(measure)
    orders = list(orders)
    if place is None:
        return {"ok": [], "later": sorted(int(o.id) for o in orders), "route_fail": []}
    return measure_now(db, orders, origin=place, converter=converter)
