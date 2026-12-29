"""출고 화면의 전체 검색 — 기준 날짜와 상관없이 찾고, 휴지통에 버린 주문은 '취소' 줄로 따로 준다."""

from __future__ import annotations

import datetime
from typing import Any, Callable, Iterable, Optional

from sqlalchemy import and_, case, exists, func, not_, or_
from sqlalchemy.orm import Query, load_only, selectinload

from foms.services.common.partner_order_filter import partner_order_clause
from foms.services.erp_dashboard_search import search_query_tokens, visible_order_search_clause
from foms.services.erp_display import _ensure_dict, get_today_kst
from foms.services.erp_permissions import is_order_related_to_user
from foms.services.foms_unified_search import is_chosung_query
from foms.services.partners.schedule_request import request_text, wish_day_request
from foms.services.shipment.remake_board import kind_condition as remake_kind_condition
from foms.services.shipment.remake_board import remake_visit_dates
from foms.services.shipment_dashboard_helpers import (
    extract_all_construction_dates,
    extract_as_visit_dates,
    is_as_order,
)
from models import Order, OrderScheduleDate

#: 한 화면에 보이는 검색 결과의 끝.
FOUND_LIMIT = 100
#: '취소' 줄의 끝. 안내 글(search_marks.html)도 이 수를 읽으니 함께 고친다.
CANCELLED_LIMIT = 50
#: '취소' 줄만 만들 때 읽는 주문 칼럼. 하나라도 빠지면 주문마다 DB 를 한 번 더 읽는다.
CANCELLED_COLUMNS = (
    Order.id, Order.status, Order.is_erp_order, Order.erp_stage_code, Order.partner_org_id, Order.customer_name,
    Order.manager_name, Order.phone, Order.address, Order.product, Order.scheduled_date, Order.as_received_date,
    Order.as_completed_date,
)
#: '내 주문'만 볼 때 거르기 전에 읽는 주문의 끝.
_MINE_SCAN_LIMIT = 500
_WEEK = "월화수목금토일"


def trashed_only() -> Any:
    """휴지통에 버린 주문만(쓰다 만 초안은 뺀다)."""
    return and_(not_(Order.not_deleted_filter()), Order.active_including_trashed_filter())


def found_orders(query: Query, *, today: datetime.date, columns: tuple,
                 mine: Optional[Callable[[Any], bool]] = None) -> tuple[list[Any], bool]:
    """검색어에 맞는 주문을 날짜와 상관없이 읽는다.

    차례는 오늘부터 가까운 날, 그다음 가까운 지난날, 맨 끝이 날짜 없는 주문이다.

    Args:
        query: 볼 수 있는 범위와 검색어까지 건 주문 쿼리.
        today: 한국 시각의 오늘.
        columns: 줄이 읽는 주문 칼럼.
        mine: '내 주문'만 볼 때 거르는 함수.

    Returns:
        ``(주문, 더 있나)``.
    """
    day, today_text = OrderScheduleDate.date, today.isoformat()
    coming = func.min(case((day >= today_text, day)))
    past = func.max(case((day < today_text, day)))
    limit = _MINE_SCAN_LIMIT if mine else FOUND_LIMIT + 1
    ids = [row[0] for row in (
        query.outerjoin(OrderScheduleDate, and_(
            Order.id == OrderScheduleDate.order_id, _going_out()))
        .with_entities(Order.id).group_by(Order.id)
        .order_by(case((coming.isnot(None), 0), (past.isnot(None), 1), else_=2), coming.asc(), past.desc(), Order.id.desc())
        .limit(limit).all())]
    if not ids:
        return [], False
    by_id = {order.id: order for order in (
        query.session.query(Order).filter(Order.id.in_(ids))
        .options(load_only(*columns, Order.structured_data), selectinload(Order.schedule_dates)).all())}
    orders = [by_id[order_id] for order_id in ids if order_id in by_id]
    if mine:
        orders = [order for order in orders if mine(order)]
    return orders[:FOUND_LIMIT], len(orders) > FOUND_LIMIT or len(ids) >= _MINE_SCAN_LIMIT


def undated_pairs(query: Query, *, columns: tuple, limit: int) -> list[tuple[Any, str]]:
    """휴대폰 검색에 붙일, 나갈 날이 없는 주문의 ``(주문, '')`` 짝. 늦게 받은 주문부터다."""
    if limit <= 0:
        return []
    dated = exists().where(OrderScheduleDate.order_id == Order.id, _going_out())
    orders = (query.filter(~dated).options(load_only(*columns, Order.structured_data))
              .order_by(Order.id.desc()).limit(limit).all())
    return [(order, "") for order in orders]


def attach_search_days(orders: Iterable[Any], today: datetime.date) -> None:
    """줄마다 언제 나가는 주문인지(``search_days``) 붙인다. 협력사 희망일도 하루 보기와 같은 글로 붙인다."""
    for order in orders:
        order.search_days = _order_days(order, today)
        if order.partner_org_id and not order.search_days:
            hope = wish_day_request(_ensure_dict(order.structured_data), order.erp_stage_code or "")
            order.partner_request_text = request_text(hope)


def cancelled_rows(query: Query, *, today: datetime.date, columns: tuple,
                   mine: Optional[Callable[[Any], bool]] = None) -> list[dict[str, Any]]:
    """검색어에 맞는 휴지통 주문을 읽기만 하는 '취소' 줄로 만든다. 늦게 받은 주문부터다.

    Args:
        query: 볼 수 있는 범위 · 검색어 · :func:`trashed_only` 까지 건 주문 쿼리.
        today: 한국 시각의 오늘.
        columns: 줄이 읽는 주문 칼럼.
        mine: '내 주문'만 볼 때 거르는 함수.
    """
    orders = (query.options(load_only(*columns, Order.structured_data), selectinload(Order.schedule_dates))
              .order_by(Order.id.desc()).limit(_MINE_SCAN_LIMIT if mine else CANCELLED_LIMIT).all())
    if mine:
        orders = [order for order in orders if mine(order)][:CANCELLED_LIMIT]
    return [_cancelled_row(order, today) for order in orders]


def cancelled_on_board(db: Any, user: Any, words: str, *, partner_org: str, mine_only: bool) -> list[dict[str, Any]]:
    """ERP 대시보드에서 찾은 말에 맞는 휴지통 주문의 '취소' 줄. 초성으로 찾을 때는 휴지통을 찾지 않는다."""
    if is_chosung_query(words):
        return []
    query = db.query(Order).filter(
        *(visible_order_search_clause(word) for word in search_query_tokens(words)), partner_order_clause(partner_org), trashed_only())
    mine = (lambda order: is_order_related_to_user(order, user)) if mine_only else None
    return cancelled_rows(query, today=get_today_kst(), columns=CANCELLED_COLUMNS, mine=mine)


def _going_out() -> Any:
    """나가는 날(시공 · AS 방문 · 재시공 방문)로 치는 일정 줄."""
    kind = OrderScheduleDate.kind
    return or_(kind.in_(("construction", "as_visit")), remake_kind_condition(kind))


def _order_days(order: Any, today: datetime.date) -> list[dict[str, str]]:
    """``[{day, text}]`` — 오늘부터 가까운 날, 그다음 가까운 지난날."""
    days = [(str(day), "시공") for day in extract_all_construction_dates(order)]
    if is_as_order(order):
        days += [(str(day), "AS 방문") for day in extract_as_visit_dates(order)]
    days += [(str(day), "재시공 방문") for day in remake_visit_dates(order)]
    today_text = today.isoformat()
    coming = sorted(pair for pair in days if pair[0] >= today_text)
    past = sorted((pair for pair in days if pair[0] < today_text), reverse=True)
    return [{"day": day, "text": f"{word} {_day_text(day, today)}"} for day, word in coming + past]


def _day_text(day: str, today: datetime.date) -> str:
    """'12/28 (월)', 올해가 아니면 '2027/1/17 (일)'. 짧게 적어야 태블릿의 좁은 칸에서도 날짜가 잘리지 않는다. 날짜로 안 읽히면 적힌 그대로."""
    try:
        date = datetime.date.fromisoformat(day)
    except ValueError:
        return day
    year = "" if date.year == today.year else f"{date.year}/"
    return f"{year}{date.month}/{date.day} ({_WEEK[date.weekday()]})"


def _cancelled_row(order: Any, today: datetime.date) -> dict[str, Any]:
    """'취소' 줄 하나."""
    document = _ensure_dict(order.structured_data)
    parties = _ensure_dict(document.get("parties"))
    site = _ensure_dict(document.get("site"))
    items = [item for item in document.get("items") or [] if isinstance(item, dict)]
    names = [str(item.get("product_name") or item.get("name") or "").strip() for item in items]
    workers = _ensure_dict(document.get("shipment")).get("construction_workers") or []
    return {
        "id": order.id,
        "customer": _ensure_dict(parties.get("customer")).get("name") or order.customer_name or "-",
        "phone": _ensure_dict(parties.get("customer")).get("phone") or order.phone or "",
        "orderer": _ensure_dict(parties.get("orderer")).get("name") or "-",
        "products": [name for name in names if name] or [order.product or "-"],
        "address": site.get("address_full") or site.get("address_main") or order.address or "-",
        "workers": [str(name).strip() for name in workers if str(name or "").strip()],
        "manager": _ensure_dict(parties.get("manager")).get("name") or order.manager_name or "-",
        "days": [day["text"] for day in _order_days(order, today)],
    }
