"""날마다 남은 시공 자리를 셈한다."""

from __future__ import annotations

import datetime
import hashlib
import json
from typing import Any

from foms.areas.board.queries.tower import remaining_units_by_day
from foms.services.auth.freelancer_lists import is_list_freelancer
from foms.services.common.dashboard_cache import (
    TTL_SUMMARY_COUNTS,
    build_dashboard_cache_key,
    get_or_compute_dashboard_slice,
)
from foms.services.erp_shipment_settings import (
    load_erp_shipment_settings,
    normalize_erp_shipment_workers,
)
from foms.services.shipment.separate_install import separate_map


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
