"""모바일 홈 달력 칸의 '회사 전체' 숫자 — 그날 전체 시공 건수 · 남은 시공자 수 · 남은 자수(프리랜서가 시공일 잡을 때 참고, 사장님 2026-12-02).

켜진 프리랜서의 달력은 내 주문만 센다(FCOMM-01 §6.3). 그래서 그날 회사가 얼마나 찼는지 알 수 없어 시공일을
고르기 어렵다 — 협력사 달력(``partners/construction_calendar``)처럼 **숫자만** 싣는다(고객 · 주소 · 금액은 없다).

* 전체 시공 건수 = 협력사 달력과 같은 셈(사람 거르기 없는 타워 모집단, ``shipment/separate_day_counts``).
  이 모듈은 받기만 한다(타워가 넘긴다 — 순환 import 를 피한다).
* 남은 자수 = 출고 화면 "날짜별 남은 자수" 띠와 같은 셈: 그날 쉬지 않는 시공팀 자수 합 − 그날 시공 주문 자수 합
  (확정 대기 협력사 희망 시공일 포함, 0 아래로는 안 내려간다). 집계 함수도 출고 화면 것을 그대로 쓴다.
  지난 날은 세지 않는다(시공일을 잡을 수 없는 날 — 주문 JSONB 를 덜 읽는다).
* 별도 시공(우리 시공팀이 가지 않는 시공 — 지방 상차 · 협력사 지방 시공 · 외주 시공)은 건수 · 자수 · 시공자에서 뺀다(사장님
  2026-12-03 답 "달력 둘만 빼기", 설계서 2026-12-03-separate-install-count §7 14 · 15번 줄). 판정은 출고 화면과 같은
  ``separate_install.judge_order``, 집계 함수에 설정 지도를 넘기고 희망일 줄도 같은 판정으로 가른다.
"""
from __future__ import annotations

import datetime
import hashlib
import json
from typing import Any

from sqlalchemy.orm import selectinload

from foms.services.auth.freelancer_lists import is_list_freelancer
from foms.services.common.dashboard_cache import (
    TTL_SUMMARY_COUNTS,
    build_dashboard_cache_key,
    get_or_compute_dashboard_slice,
)
from foms.services.erp_shipment_settings import load_erp_shipment_settings, normalize_erp_shipment_workers
from foms.services.partners.schedule_request import pending_request_orders
from foms.services.shipment.separate_install import judge_order, separate_map
from foms.services.shipment_dashboard_helpers import _normalize_worker_name, shipment_dashboard_order_scope
from foms.services.shipment_read_model import (
    compute_shipment_derived_template_payloads,
    compute_shipment_panel_aggregates,
    our_spec_units,
)
from models import Order, OrderScheduleDate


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


def shared_remaining_units_by_day(db: Any, first: datetime.date, last: datetime.date,
                                  settings: dict[str, Any] | None = None) -> dict[str, dict[str, int]]:
    """:func:`remaining_units_by_day` 결과를 모든 프리랜서 · 달 넘기기가 같이 쓴다(대시보드 캐시, family ``orders``, 300초).

    남은 자수 · 남은 시공자는 사람과 상관없는 회사 전체 값이다(주문 범위 ``shipment_dashboard_order_scope`` 와 시공팀 설정만
    본다). 그래서 열쇠에는 셀 날 범위(오늘 날짜는 ``first`` 에 이미 들어 있다)와 결과를 바꾸는 설정(시공팀 · 별도 상자)만 넣는다.
    주문 저장은 family ``orders`` 를 비우고, 설정이 바뀌면 열쇠가 달라져 바로 새 숫자가 나온다.
    AI 상담 일정 안내(``cs_agent.schedule_block``)는 :func:`remaining_units_by_day` 를 그대로 부른다 — 이 길을 타지 않는다.
    """
    if first > last:
        return {}
    settings = settings if settings is not None else load_erp_shipment_settings()
    workers = normalize_erp_shipment_workers(settings.get("construction_workers", []))
    if not workers:
        return {}
    fingerprint = {"v": 1, "first": first.isoformat(), "last": last.isoformat(), "workers": workers,
                   "separate": sorted(separate_map(settings).items())}
    return get_or_compute_dashboard_slice(
        build_dashboard_cache_key("orders", "company_remaining_units", fingerprint), TTL_SUMMARY_COUNTS,
        lambda: remaining_units_by_day(db, first, last, settings),
        page="orders", slice_name="company_remaining_units")


def company_load(db: Any, counts_by_day: dict[str, Any], first: datetime.date, last: datetime.date,
                 today: datetime.date, settings: dict[str, Any] | None = None) -> dict[str, dict[str, int | None]]:
    """달력 칸에 실을 ``{날짜: {"count": 전체 시공 건수, "left": 남은 자수 | None, "workers": 남은 시공자 수 | None}}``.

    ``counts_by_day`` 는 타워가 별도 시공을 뺀 값으로 넘긴다. ``settings`` = 타워가 이미 읽은 출고 설정(없으면 여기서 읽는다).
    남은 자수 · 시공자는 :func:`shared_remaining_units_by_day`(같이 쓰는 캐시)로 받는다.
    """
    left = shared_remaining_units_by_day(db, max(first, today), last, settings)
    days = [(first + datetime.timedelta(days=i)).isoformat() for i in range((last - first).days + 1)]
    return {day: {"count": int(counts_by_day.get(day, 0) or 0), "left": (left.get(day) or {}).get("left"),
                  "workers": (left.get(day) or {}).get("workers")} for day in days}


def company_separate_fingerprint(user: Any) -> str:
    """달력 캐시 지문에 넣을 별도 시공 상자 지문 — 켜진 프리랜서만(그 밖은 빈 글 · 설정을 안 읽는다).

    회사 전체 숫자는 별도 상자(이름 · 종류)에 따라 바뀐다. 출고 설정 저장은 주문 · 출고 캐시를 비우지만, 지문에도 넣어
    설정을 바꾼 바로 다음 요청부터 새 숫자를 받게 한다(출고 화면 ``_agg_fp`` 의 ``separate_fp`` 와 같은 꼴).
    """
    if not is_list_freelancer(user):
        return ""
    sep = separate_map(load_erp_shipment_settings())
    return hashlib.sha256(json.dumps(sorted(sep.items()), ensure_ascii=False).encode("utf-8")).hexdigest()[:20]
