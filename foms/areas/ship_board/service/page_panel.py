"""출고 일정판 위쪽의 14일 패널(날짜 단추 · 남은 자수와 인원)."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, replace
from typing import Any

from sqlalchemy.orm import Query

from foms.areas.ship_assign.service.order_days import _normalize_worker_name
from foms.areas.ship_assign.service.separate_install import (
    judge_order,
    known_names,
    separate_map,
)
from foms.areas.ship_board.queries.page import board_orders, panel_orders
from foms.areas.ship_board.queries.panel import (
    _hydrate_structured_data,
    _partner_pending_orders,
)
from foms.areas.ship_board.service.page_parts import _pick_shipment_search_focus_date
from foms.areas.ship_board.service.page_scope import PageAsk
from foms.areas.ship_board.service.read_model import (
    compute_shipment_derived_template_payloads,
    compute_shipment_panel_aggregates,
    day_worker_names,
    our_spec_units,
)
from foms.core.cache import (
    TTL_PANEL_ROWS,
    build_dashboard_cache_key,
    get_or_compute_dashboard_slice,
)
from foms.services.auth.freelancer_lists import list_user_visibility_fingerprint
from foms.services.common.business_calendar import get_holidays_kr
from foms.services.erp_permissions import is_order_related_to_user
from foms.services.erp_shipment_settings import (
    load_erp_shipment_settings,
    normalize_erp_shipment_workers,
)

#: 담아 둔 값의 뜻이 바뀌면 올린다. 안 올리면 배포 뒤 옛 값이 캐시 시간만큼 남는다.
_COUNTS_VERSION = 11
_DATES_VERSION = 6


@dataclass(frozen=True)
class CrewSettings:
    """출고 설정에서 읽은 시공자.

    Attributes:
        raw: 출고 설정 그대로.
        workers: 설정의 시공자 목록.
        by_name: 이름을 맞춘 열쇠로 찾는 시공자.
        separate: 별도 시공 상자의 이름 지도.
        known: 설정이 아는 이름.
        separate_mark: ``separate`` 가 바뀌었는지 가리는 짧은 글(캐시 지문에 든다).
    """

    raw: dict[str, Any]
    workers: list[dict[str, Any]]
    by_name: dict[str, dict[str, Any]]
    separate: dict[str, Any]
    known: Any
    separate_mark: str


@dataclass(frozen=True)
class DayCounts:
    """패널의 날마다 센 수.

    Attributes:
        construction: 시공 건수.
        as_visits: AS 줄 수.
        separate: 별도 시공 줄 수.
        workers: 그날 잡힌 설정 시공자의 이름 열쇠.
        units: 그날 잡힌 우리 자수.
        hoped_separate: 협력사 희망일 줄 가운데 별도 시공인 ``(주문 번호, 날)``.
    """

    construction: dict[str, int]
    as_visits: dict[str, int]
    separate: dict[str, int]
    workers: dict[str, set[str]]
    units: dict[str, float]
    hoped_separate: set[tuple[int, str]]


@dataclass(frozen=True)
class PanelPart:
    """14일 패널과, 줄을 뽑을 때 다시 쓰는 자료.

    Attributes:
        scoped: 이 사람이 볼 수 있는 출고 주문 쿼리.
        orders: 패널에 드는 주문('내 주문' 이면 거른 뒤).
        crew: 출고 설정의 시공자.
        hoped: 확정을 기다리는 협력사 희망일 ``(주문, 날)``.
        construction_dates: 날짜 단추 칸.
        remaining_dates: 남은 자수와 인원 칸.
    """

    scoped: Query
    orders: list[Any]
    crew: CrewSettings
    hoped: list[tuple[Any, str]]
    construction_dates: list[dict[str, Any]]
    remaining_dates: list[dict[str, Any]]


def build_panel(db: Any, ask: PageAsk) -> tuple[PageAsk, PanelPart]:
    """14일 패널을 만든다.

    Returns:
        ``(볼 것, 패널)``. 검색 결과에 맞춰 볼 날을 골랐으면 볼 것의 ``selected_date`` 가 그날이다.
    """
    scoped = board_orders(db, partner_org=ask.partner_org, freelancer=ask.user if ask.freelancer else None,
                          search_q=ask.search_q)
    found = _pick_shipment_search_focus_date(scoped, ask.today) if ask.picks_search_day else None
    orders = _panel_orders(db, scoped, ask)
    crew = _read_crew()
    counts_key, counts = _count_days(db, ask, orders, crew)
    hoped = _partner_pending_orders(scoped, ask.panel_days, ask.user, ask.mine_only)
    counts = _add_hoped(counts, hoped, crew)
    if ask.picks_search_day:
        ask = replace(ask, selected_date=found or _first_busy_day(counts) or ask.selected_date)
    dates = _panel_dates(ask, crew, counts, hoped, counts_key)
    return ask, PanelPart(scoped=scoped, orders=orders, crew=crew, hoped=hoped,
                          construction_dates=dates["construction_panel_dates"],
                          remaining_dates=dates["remaining_panel_dates"])


def _panel_orders(db: Any, scoped: Query, ask: PageAsk) -> list[Any]:
    """패널에 드는 주문. '내 주문' 이면 문서를 채워 제 주문만 남긴다."""
    orders = panel_orders(scoped, ask.today_text, ask.panel_end)
    if not ask.mine_user:
        return orders
    _hydrate_structured_data(db, orders)
    return [order for order in orders if is_order_related_to_user(order, ask.user)]


def _read_crew() -> CrewSettings:
    """출고 설정을 한 번 읽어 시공자와 별도 시공 이름으로 나눈다."""
    raw = load_erp_shipment_settings()
    workers = normalize_erp_shipment_workers(raw.get('construction_workers', []))
    separate = separate_map(raw)
    return CrewSettings(
        raw=raw, workers=workers,
        by_name={_normalize_worker_name(w['name']): w for w in workers if w.get('name')},
        separate=separate, known=known_names(raw),
        separate_mark=_short_hash(json.dumps(sorted(separate.items()), ensure_ascii=False)))


def _short_hash(text: str) -> str:
    """캐시 지문에 넣을 짧은 글."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:20]


def _shared_marks(ask: PageAsk, crew: CrewSettings, version: int) -> dict[str, Any]:
    """두 캐시 지문이 같이 쓰는 값 — 누가 무엇을 걸러 보는지."""
    return {
        "v": version,
        "separate_fp": crew.separate_mark,
        "partner_org": ask.partner_org,
        "user": list_user_visibility_fingerprint(ask.user),
        "filters": {
            "q": ask.search_q,
            "mine_only": ask.mine_only,
            "is_construction": bool(ask.is_construction),
            "panel_range_start": ask.today_text,
            "panel_range_end": ask.panel_end,
        },
    }


def _count_days(db: Any, ask: PageAsk, orders: list[Any], crew: CrewSettings) -> tuple[str, DayCounts]:
    """날마다 시공 · AS · 별도 시공 · 인원 · 자수를 센다(담아 둔 값이 있으면 그것).

    Returns:
        ``(캐시 이름, 센 수)``.
    """
    def compute() -> dict[str, Any]:
        # 담아 둔 값이 없을 때만 패널 주문의 큰 문서를 읽는다.
        _hydrate_structured_data(db, orders)
        return compute_shipment_panel_aggregates(orders, ask.today, ask.panel_last, crew.by_name,
                                                 separate_map=crew.separate)

    marks = {**_shared_marks(ask, crew, _COUNTS_VERSION), "panel_order_ids": sorted(o.id for o in orders)}
    key = build_dashboard_cache_key("shipment", "panel_aggregates", marks)
    blob = get_or_compute_dashboard_slice(key, TTL_PANEL_ROWS, compute, page="shipment", slice_name="panel_aggregates")
    return key, DayCounts(
        construction=dict(blob["construction_counts"]), as_visits=blob["as_visit_counts"],
        separate=dict(blob.get("separate_counts") or {}),
        workers={day: set(names) for day, names in blob["assigned_workers_by_date"].items()},
        units=dict(blob["spec_units_by_date"]), hoped_separate=set())


def _add_hoped(counts: DayCounts, hoped: list[tuple[Any, str]], crew: CrewSettings) -> DayCounts:
    """확정을 기다리는 협력사 희망일도 우리 시공처럼 그날에 더한다.

    시공일이 없어 패널 주문에 들지 않으므로 캐시 밖에서 더한다. 별도 시공 줄은 별도로만 세고 자수와 인원에 넣지 않는다.
    받은 ``counts`` 에 바로 더해 돌려준다.
    """
    for order, day in hoped:
        view = judge_order(order, day, crew.separate)
        if not view.counted:
            counts.separate[day] = counts.separate.get(day, 0) + 1
            counts.hoped_separate.add((order.id, day))
            continue
        counts.construction[day] = counts.construction.get(day, 0) + 1
        counts.units[day] = counts.units.get(day, 0.0) + our_spec_units(order, day, view)
        names = {_normalize_worker_name(name) for name in day_worker_names(order, day, view)}
        counts.workers.setdefault(day, set()).update(names & crew.by_name.keys())
    return counts


def _first_busy_day(counts: DayCounts) -> str | None:
    """패널에서 시공이나 별도 시공이 있는 첫날. 패널은 오늘부터라 지난날은 없다."""
    return min(counts.construction.keys() | counts.separate.keys(), default=None)


def _panel_dates(ask: PageAsk, crew: CrewSettings, counts: DayCounts, hoped: list[tuple[Any, str]],
                 counts_key: str) -> dict[str, Any]:
    """날짜 단추 칸과 남은 자수 칸(담아 둔 값이 있으면 그것)."""
    marks = _shared_marks(ask, crew, _DATES_VERSION)
    marks["filters"].update({
        "selected_date": ask.selected_date,
        "date_from": ask.date_from,
        "date_to": ask.date_to,
        "use_range": ask.use_range,
        "use_single_day": not ask.use_range,
    })
    marks.update({
        "aggregates_key_suffix": counts_key.rsplit(":", 1)[-1],
        "partner_pending": sorted((day, order.id, round(counts.units.get(day, 0.0), 1),
                                   (order.id, day) in counts.hoped_separate) for order, day in hoped),
        "worker_settings_fp": _short_hash(json.dumps(crew.workers, sort_keys=True, ensure_ascii=False, default=str)),
    })
    name = "shipment_panel_derived_template_payloads"
    return get_or_compute_dashboard_slice(
        build_dashboard_cache_key("shipment", name, marks), TTL_PANEL_ROWS,
        lambda: compute_shipment_derived_template_payloads(
            ask.today, ask.panel_last, _holidays(ask), counts.construction, ask.selected_date, crew.workers,
            counts.workers, counts.units, as_visit_counts=counts.as_visits, separate_counts=counts.separate),
        page="shipment", slice_name=name)


def _holidays(ask: PageAsk) -> set[str]:
    """패널이 걸친 해(하나나 둘)의 쉬는 날."""
    return {day for year in {ask.today.year, ask.panel_last.year} for day in get_holidays_kr(year)}
