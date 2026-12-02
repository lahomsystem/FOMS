"""모바일 홈 달력 칸의 '회사 전체' 숫자 — 그날 전체 시공 건수 · 남은 시공자 수 · 남은 자수(프리랜서가 시공일 잡을 때 참고, 사장님 2026-12-02).

켜진 프리랜서의 달력은 내 주문만 센다(FCOMM-01 §6.3). 그래서 그날 회사가 얼마나 찼는지 알 수 없어 시공일을
고르기 어렵다 — 협력사 달력(``partners/construction_calendar``)처럼 **숫자만** 싣는다(고객 · 주소 · 금액은 없다).

* 전체 시공 건수 = 협력사 달력과 같은 셈(``dashboard_control_tower._day_counts`` 를 사람 거르기 없는 모집단으로).
  이 모듈은 받기만 한다(타워가 넘긴다 — 순환 import 를 피한다).
* 남은 자수 = 출고 화면 "날짜별 남은 자수" 띠와 같은 셈: 그날 쉬지 않는 시공팀 자수 합 − 그날 시공 주문 자수 합
  (확정 대기 협력사 희망 시공일 포함, 0 아래로는 안 내려간다). 집계 함수도 출고 화면 것을 그대로 쓴다.
  지난 날은 세지 않는다(시공일을 잡을 수 없는 날 — 주문 JSONB 를 덜 읽는다).
"""
from __future__ import annotations

import datetime
from typing import Any

from sqlalchemy.orm import selectinload

from foms.services.erp_shipment_settings import load_erp_shipment_settings, normalize_erp_shipment_workers
from foms.services.partners.schedule_request import pending_request_orders
from foms.services.shipment_dashboard_helpers import (
    _normalize_worker_name,
    order_spec_units,
    shipment_dashboard_order_scope,
)
from foms.services.shipment_read_model import (
    compute_shipment_derived_template_payloads,
    compute_shipment_panel_aggregates,
)
from models import Order, OrderScheduleDate


def remaining_units_by_day(db: Any, first: datetime.date, last: datetime.date) -> dict[str, dict[str, int]]:
    """``first`` ~ ``last`` 날짜별 ``{"left": 남은 자수, "workers": 남은 시공자 수}``. 시공팀 설정이 없는 날은 싣지 않는다.

    남은 시공자 수 = 그날 쉬지 않는 시공팀 수 − 그날 주문에 배정된 시공팀 수(출고 화면 "잔여(자수/인원)"과 같은 셈).
    """
    if first > last:
        return {}
    workers = normalize_erp_shipment_workers(load_erp_shipment_settings().get("construction_workers", []))
    if not workers:
        return {}
    worker_map = {_normalize_worker_name(w["name"]): w for w in workers if w.get("name")}
    dates = [(first + datetime.timedelta(days=i)).isoformat() for i in range((last - first).days + 1)]
    scoped = db.query(Order).filter(Order.active_filter(), shipment_dashboard_order_scope())
    ids = (scoped.join(OrderScheduleDate, OrderScheduleDate.order_id == Order.id)
           .filter(OrderScheduleDate.kind == "construction", OrderScheduleDate.date.in_(dates))
           .with_entities(Order.id).distinct())
    orders = db.query(Order).filter(Order.id.in_(ids)).options(selectinload(Order.schedule_dates)).all()
    agg = compute_shipment_panel_aggregates(orders, first, last, worker_map)
    used = dict(agg["spec_units_by_date"])
    assigned = {day: set(names) for day, names in agg["assigned_workers_by_date"].items()}
    for order, day in pending_request_orders(scoped, dates):
        used[day] = used.get(day, 0.0) + order_spec_units(order, target_date=day)
        sd = order.structured_data if isinstance(order.structured_data, dict) else {}
        for name in ((sd.get("shipment") or {}).get("construction_workers") or []):
            key = _normalize_worker_name(name)
            if key in worker_map:
                assigned.setdefault(day, set()).add(key)
    panel = compute_shipment_derived_template_payloads(first, last, set(), {}, "", workers, assigned, used)
    return {row["date"]: {"left": int(round(row["remaining_capacity"])), "workers": int(row["remaining_workers"])}
            for row in panel["remaining_panel_dates"] if row["total_workers"] > 0}


def company_load(db: Any, counts_by_day: dict[str, Any], first: datetime.date, last: datetime.date,
                 today: datetime.date) -> dict[str, dict[str, int | None]]:
    """달력 칸에 실을 ``{날짜: {"count": 전체 시공 건수, "left": 남은 자수 | None, "workers": 남은 시공자 수 | None}}``."""
    left = remaining_units_by_day(db, max(first, today), last)
    days = [(first + datetime.timedelta(days=i)).isoformat() for i in range((last - first).days + 1)]
    return {day: {"count": int(counts_by_day.get(day, 0) or 0), "left": (left.get(day) or {}).get("left"),
                  "workers": (left.get(day) or {}).get("workers")} for day in days}
