"""설치 시공비 — 지사 거점에서 실측한 집까지 거리 재기(수당-002).

밤 일꾼(:func:`foms.areas.crew_pay.service.distance.run_nightly`)이 :func:`branch_runs` 를 부르고, 내역 창의 [거리 지금 재기]는
:mod:`branch_measure` 가 맡는다. 거점 주소를 달이 지난 뒤에 넣는 일이 많아서, 본사와 달리 지난달에 실측한 집도 잰다.
"""
from __future__ import annotations

from datetime import date
from typing import Any, Mapping, Optional

from foms.areas.crew_pay.schemas.month_names import shift_month
from foms.areas.crew_pay.service.branch_orders import branch_labels, branch_order_query, is_branch_order, measure_days
from foms.areas.crew_pay.service.branch_rules import branch_workers
from foms.areas.crew_pay.service.distance_keys import month_window, origin_key_for
from foms.services.geocode_helpers import STATUS_SUCCESS

__all__ = ["branch_runs", "origin_of"]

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
