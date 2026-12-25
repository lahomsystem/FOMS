"""찾은 주문을 검색 결과 줄로 만들고 차례를 매긴다."""

from __future__ import annotations

from typing import Any, Literal

from sqlalchemy.orm import Session

from foms.areas.search.queries.orders import _MAX_SQL_ROWS, _owner_scope
from foms.areas.search.schemas.terms import _compact
from foms.areas.search.service.candidates import _base_orders_query, _history_style_orders_query
from foms.areas.search.service.match import (
    _classify_order_hit,
    _format_contact_subtitle,
    _order_address,
    _order_customer_name,
    _order_phone,
)
from foms.services.erp_dashboard_search import search_query_tokens
from foms.services.erp_display import _ensure_dict, _erp_get_stage, _normalize_for_search
from foms.services.erp_mobile_order_display import format_queue_card_schedule_summary, resolve_queue_card_schedule
from foms.services.erp_order_deeplink import build_order_queue_focus_href, resolve_order_stage_code
from foms.services.erp_permissions import is_order_related_to_user
from foms.services.erp_policy import STAGE_LABELS
from models import Order

SearchGroup = Literal["all", "customer", "order", "drawing"]
#: 결과를 나눠 담는 묶음.
_GROUPS = ("customer", "order", "drawing")


def _order_stage_label(order: Order) -> str:
    """Human-readable workflow stage for search disambiguation."""
    code = resolve_order_stage_code(order)
    return STAGE_LABELS.get(code, code) or "-"


def _order_schedule_dates(order: Order) -> tuple[str | None, str | None]:
    """Measurement/construction dates from structured_data schedule."""
    sd = _ensure_dict(order.structured_data)
    schedule = sd.get("schedule") if isinstance(sd.get("schedule"), dict) else {}
    measurement = schedule.get("measurement") if isinstance(schedule.get("measurement"), dict) else {}
    construction = schedule.get("construction") if isinstance(schedule.get("construction"), dict) else {}
    return measurement.get("date"), construction.get("date")


def _order_schedule_summary(order: Order) -> str:
    """Compact schedule line for search overlay disambiguation."""
    sd = _ensure_dict(order.structured_data)
    meas, cons = _order_schedule_dates(order)
    schedule = resolve_queue_card_schedule(
        stage=_erp_get_stage(order, sd),
        stage_code=resolve_order_stage_code(order),
        measurement_date=meas,
        construction_date=cons,
    )
    return format_queue_card_schedule_summary(schedule)


def _order_search_href(order: Order, search_query: str) -> str:
    """Deep link: ERP queue focus when possible, otherwise order edit."""
    if getattr(order, "is_erp_order", False):
        return build_order_queue_focus_href(order, search_query=search_query)
    return f"/edit/{order.id}?open=erp-order"


def _hit_lines(order: Order, trimmed: str) -> dict[str, dict[str, Any]]:
    """주문 하나를 묶음마다 보여 줄 결과 줄로. 제목과 둘째 줄만 묶음마다 다르다."""
    customer = _order_customer_name(order)
    phone = _order_phone(order)
    address = _order_address(order)
    contact = _format_contact_subtitle(phone, address)
    base = {
        "order_id": order.id,
        "title": customer or f"주문 #{order.id}",
        "phone": phone,
        "address": address,
        "stage_label": _order_stage_label(order),
        "schedule_summary": _order_schedule_summary(order),
        "subtitle": contact or (order.product or ""),
    }
    href = _order_search_href(order, trimmed)
    return {
        "customer": {**base, "group": "customer", "href": href},
        "order": {
            **base,
            "group": "order",
            "title": f"#{order.id} · {customer or '주문'}",
            "subtitle": " · ".join(part for part in (order.product, contact) if part),
            "href": href,
        },
        "drawing": {
            **base,
            "group": "drawing",
            "title": f"도면 · #{order.id}",
            "subtitle": contact or customer,
            "href": href,
        },
    }


def _append_order_hits(
    buckets: dict[str, list[dict[str, Any]]],
    order: Order,
    matched: set[str],
    trimmed: str,
    *,
    limit_per_group: int,
) -> None:
    """걸린 묶음 가운데 자리가 남은 곳에 결과 줄을 더한다."""
    for group, line in _hit_lines(order, trimmed).items():
        if group in matched and len(buckets[group]) < limit_per_group:
            buckets[group].append(line)


def _relevance_rank(order: Order, trimmed: str) -> tuple[int, int]:
    """
    결과의 차례. 주문 번호가 같은 것, 이름이 같은 것, 이름 앞이 같은 것, 이름 가운데가 같은 것,
    다른 칸이 맞는 것 순서이고, 서로 같으면 최근 주문이 먼저다.

    묶음마다 여덟 자리뿐이라, 최근 주문부터 채우면 번호나 이름이 똑같은 옛 주문이 밀려 안 보인다.
    """
    try:
        recency = -int(order.id)
    except (TypeError, ValueError):
        recency = 0
    if trimmed.isdigit() and trimmed == str(order.id):
        return (-1, recency)
    cq = _compact(trimmed)
    name = _compact(_order_customer_name(order))
    if not cq or not name:
        return (3, recency)
    if name == cq:
        return (0, recency)
    if name.startswith(cq):
        return (1, recency)
    if cq in name:
        return (2, recency)
    return (3, recency)


def _empty_buckets() -> dict[str, list[dict[str, Any]]]:
    return {group: [] for group in _GROUPS}


def _matching(orders: list[Order], trimmed: str, owner: Any, seen_ids: set[int]) -> list[tuple[Order, set[str]]]:
    """처음 보는 주문 가운데 검색어에 맞는 것을 보여 줄 차례대로. 고른 번호는 ``seen_ids`` 에 더한다."""
    found: list[tuple[Order, set[str]]] = []
    for order in orders:
        if int(order.id) in seen_ids:
            continue
        # DB 조건은 이름을 넓게 잡으므로 이력 화면처럼 한 번 더 거른다.
        if owner is not None and not is_order_related_to_user(order, owner):
            continue
        matched = _classify_order_hit(order, trimmed)
        if matched:
            seen_ids.add(int(order.id))
            found.append((order, matched))
    return sorted(found, key=lambda pair: _relevance_rank(pair[0], trimmed))


def _collect_search_hits(
    db: Session,
    query: str,
    *,
    limit_per_group: int,
    owner: Any = None,
) -> dict[str, list[dict[str, Any]]]:
    """먼저 ERP 주문에서 찾고, 자리가 남으면 지난 주문까지 넓혀 찾는다.

    ``owner`` 가 있으면 그 사람이 맡은 주문만 나온다.
    """
    buckets = _empty_buckets()
    trimmed = _normalize_for_search(query)
    if not trimmed:
        return buckets

    scope = _owner_scope(owner)
    seen_ids: set[int] = set()
    rows, term_rows = _base_orders_query(db, trimmed, scope)
    for order, matched in _matching(rows, trimmed, owner, seen_ids):
        _append_order_hits(buckets, order, matched, trimmed, limit_per_group=limit_per_group)
    if all(len(lines) >= limit_per_group for lines in buckets.values()):
        return buckets

    # ERP 가 아닌 옛 주문은 위에서 읽지 않았다. ERP 주문을 이미 끝까지 읽었으면 그것은 다시 읽지 않는다.
    is_erp_read = term_rows is not None and len(term_rows) < _MAX_SQL_ROWS
    older = _history_style_orders_query(db, trimmed, scope, erp_rows=term_rows if is_erp_read else None)
    for order, matched in _matching(older, trimmed, owner, seen_ids):
        _append_order_hits(buckets, order, matched, trimmed, limit_per_group=limit_per_group)
    return buckets


def search_unified(
    db: Session,
    query: str,
    *,
    group: SearchGroup = "all",
    limit_per_group: int = 8,
    restrict_to_user: Any = None,
) -> dict[str, list[dict[str, Any]]]:
    """
    주문을 찾아 고객 · 주문 · 도면 세 묶음으로 나눠 준다.

    Args:
        db: DB 세션.
        query: 사람이 친 검색어. 초성만 쳐도 되고, 주문 번호 앞에 ``#`` 을 붙여도 된다.
        group: 볼 묶음 하나, 또는 모두(``all``).
        limit_per_group: 묶음마다 담을 줄 수.
        restrict_to_user: 이 사람이 맡은 주문만 찾는다(``construction_scope_user``).

    Returns:
        묶음 이름마다 결과 줄의 목록. 검색어가 비면 ``group`` 과 상관없이 빈 묶음 셋이다.
    """
    trimmed = " ".join(search_query_tokens(query))
    if not trimmed:
        return _empty_buckets()

    buckets = _collect_search_hits(
        db, trimmed, limit_per_group=limit_per_group, owner=restrict_to_user
    )

    if group == "all":
        return buckets
    return {group: buckets.get(group, [])}
