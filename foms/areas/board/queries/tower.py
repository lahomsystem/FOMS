"""휴대폰 홈 달력과 그날 현장에 쓸 주문 · 일정 · 남은 자리를 DB 에서 읽는다."""

from __future__ import annotations

import datetime
from typing import Any, Iterable

from sqlalchemy import and_
from sqlalchemy.orm import selectinload

from foms.services.auth.freelancer_lists import is_list_freelancer
from foms.services.erp_permissions import build_mine_sql_filter, mine_membership_clause
from foms.services.erp_shipment_settings import (
    load_erp_shipment_settings,
    normalize_erp_shipment_workers,
)
from foms.services.partners.schedule_request import pending_request_orders
from foms.services.shipment.separate_install import judge_order, separate_map
from foms.services.shipment_dashboard_helpers import (
    _normalize_worker_name,
    shipment_dashboard_order_scope,
)
from foms.services.shipment_read_model import (
    compute_shipment_derived_template_payloads,
    compute_shipment_panel_aggregates,
    our_spec_units,
)
from models import Order, OrderScheduleDate

# 자가실측 4체크 완료 = 실측 집계 제외/시공 집계 포함
# (erp_display.self_measurement_four_checks_done의 SQL판 — 실측 대시보드 패널과 동일 제외).
_SELF_MEASURE_DONE_SQL = and_(
    Order.is_self_measurement.is_(True),
    Order.measurement_completed.is_(True),
    Order.regional_sales_order_upload.is_(True),
    Order.regional_blueprint_sent.is_(True),
    Order.regional_order_upload.is_(True),
)


def _tower_base_query(db: Any, current_user: Any):
    """대시보드와 동일: 최근 60일 활성 ERP 주문. 시공팀 · 켜진 프리랜서(연결 표, FCOMM-01 §6.3 겹 3)는 본인 것만.

    프리랜서는 라우트가 ``tower_mine`` 을 강제로 켜지만, 이 base 를 쓰는 새 호출부가 생겨도 남의 주문 수 ·
    금액 · 고객명이 섞이지 않게 여기서도 막는다(달력 칸 합계 · 오늘 요약 · 위험 카드 · 그날 목록 모두 이 base).
    """
    q = db.query(Order).filter(Order.dashboard_active_filter(days=60), Order.is_erp_order.is_(True))
    if current_user and (
        (getattr(current_user, "team", None) or "") == "CONSTRUCTION" or is_list_freelancer(current_user)
    ):
        conds = build_mine_sql_filter(current_user)
        if conds:
            q = q.filter(mine_membership_clause(conds, scope_conds=[q.whereclause]))
    return q


def _construction_dates_of(base: Any, order_ids: Iterable[int]) -> dict[int, list[str]]:
    """주문별 시공일 전부(이 달 밖 포함, 날짜순). 출고가를 시공일 수로 나누는 데 쓴다."""
    ids = sorted({int(i) for i in order_ids})
    if not ids:
        return {}
    rows = (
        base.session.query(OrderScheduleDate.order_id, OrderScheduleDate.date)
        .filter(OrderScheduleDate.kind == 'construction', OrderScheduleDate.order_id.in_(ids))
        .distinct()
        .all()
    )
    out: dict[int, list[str]] = {}
    for order_id, date_str in rows:
        out.setdefault(int(order_id), []).append(str(date_str))
    return {k: sorted(set(v)) for k, v in out.items()}


def remaining_units_by_day(db: Any, first: datetime.date, last: datetime.date,
                           settings: dict[str, Any] | None = None) -> dict[str, dict[str, int]]:
    """``first`` ~ ``last`` 날짜별 ``{"left": 남은 자수, "workers": 남은 시공자 수}``. 시공팀 설정이 없는 날은 싣지 않는다.

    남은 시공자 수 = 그날 쉬지 않는 시공팀 수 − 그날 주문에 배정된 시공팀 수(출고 화면 "잔여(자수/인원)"과 같은 셈).
    별도 시공 줄은 자수 · 시공자에 넣지 않고, 같이 든 주문은 우리 품목 자수만 넣는다(출고 화면과 같은 판정).

    Args:
        db: DB 세션.
        first · last: 셀 날(포함).
        settings: 이미 읽은 출고 설정(없으면 여기서 읽는다 — 요청 안에서는 한 번만 읽힌다).
    """
    if first > last:
        return {}
    settings = settings if settings is not None else load_erp_shipment_settings()
    workers = normalize_erp_shipment_workers(settings.get("construction_workers", []))
    if not workers:
        return {}
    worker_map = {_normalize_worker_name(w["name"]): w for w in workers if w.get("name")}
    sep_map = separate_map(settings)
    dates = [(first + datetime.timedelta(days=i)).isoformat() for i in range((last - first).days + 1)]
    scoped = db.query(Order).filter(Order.active_filter(), shipment_dashboard_order_scope())
    ids = (scoped.join(OrderScheduleDate, OrderScheduleDate.order_id == Order.id)
           .filter(OrderScheduleDate.kind == "construction", OrderScheduleDate.date.in_(dates))
           .with_entities(Order.id).distinct())
    orders = db.query(Order).filter(Order.id.in_(ids)).options(selectinload(Order.schedule_dates)).all()
    agg = compute_shipment_panel_aggregates(orders, first, last, worker_map, separate_map=sep_map)
    used = dict(agg["spec_units_by_date"])
    assigned = {day: set(names) for day, names in agg["assigned_workers_by_date"].items()}
    for order, day in pending_request_orders(scoped, dates):
        view = judge_order(order, day, sep_map)
        if not view.counted:  # 별도 시공 — 우리 시공팀이 안 간다(출고 화면 희망일 더하기와 같은 갈래)
            continue
        used[day] = used.get(day, 0.0) + our_spec_units(order, day, view)
        sd = order.structured_data if isinstance(order.structured_data, dict) else {}
        for name in ((sd.get("shipment") or {}).get("construction_workers") or []):
            key = _normalize_worker_name(name)
            if key in worker_map:
                assigned.setdefault(day, set()).add(key)
    panel = compute_shipment_derived_template_payloads(first, last, set(), {}, "", workers, assigned, used)
    return {row["date"]: {"left": int(round(row["remaining_capacity"])), "workers": int(row["remaining_workers"])}
            for row in panel["remaining_panel_dates"] if row["total_workers"] > 0}
