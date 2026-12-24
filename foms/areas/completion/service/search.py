"""완료 목록에 보여 줄 주문을 찾는다.

주문 하나만 보기, 찾는 말, 기간의 차례로 살펴 앞의 것이 있으면 뒤의 것은 보지 않는다.
어느 길로 읽든 거래처와 '내 것만' 조건을 먼저 건다.
"""

from __future__ import annotations

import datetime
from itertools import islice
from typing import TYPE_CHECKING, Any

from sqlalchemy.orm import Query, Session, scoped_session

from foms.areas.completion import queries
from foms.areas.completion.service import feed
from foms.core.clock import get_today_kst
from foms.services.erp_dashboard_search import search_query_tokens
from foms.services.erp_order_deeplink import load_focus_order_only
from foms.services.erp_permissions import is_order_related_to_user
from foms.services.foms_unified_search import (
    _matches_phone,
    _order_customer_name,
    _order_phone,
    is_chosung_query,
    matches_query,
)

if TYPE_CHECKING:
    from models import Order, User

__all__ = [
    "BROWSE_LIMIT",
    "CHOSUNG_SCAN_LIMIT",
    "RECENT_LIMIT",
    "SEARCH_LIMIT",
    "completion_query",
    "load_chosung_matches",
    "load_completion_orders",
    "order_matches",
]

#: 찾는 말 없이 볼 때 읽는 주문 수.
BROWSE_LIMIT = 200
#: 최근 한 달을 볼 때 읽는 주문 수.
RECENT_LIMIT = 1000
#: 찾은 주문을 몇 건까지 보여 줄지.
SEARCH_LIMIT = 500
#: 초성을 맞춰 보려고 읽는 주문 수.
CHOSUNG_SCAN_LIMIT = 2000


def completion_query(db: Session | scoped_session) -> Query:
    """완료 목록에 나올 수 있는 주문을 모두 고른다. 보는 사람은 아직 가리지 않는다."""
    return queries.completion_orders(db, feed.remake_open_clause())


def order_matches(order: Any, words: str) -> bool:
    """이름 · 전화 · 주문 번호 · 제품 · 주소 · 담당 가운데 하나라도 찾는 말과 맞는지 본다."""
    if matches_query(_order_customer_name(order), words):
        return True
    if _matches_phone(_order_phone(order), order.erp_phone_digits, words):
        return True
    return any(matches_query(text, words) for text in (str(order.id), order.product, order.address, order.manager_name))


def load_chosung_matches(base: Query, words: str) -> list[Order]:
    """초성으로 찾는다. 가볍게 훑어 맞는 번호를 고른 다음 그 주문만 통째로 읽는다."""
    candidates = queries.first_chosung_candidates(base, CHOSUNG_SCAN_LIMIT)
    found = (order.id for order in candidates if order_matches(order, words))
    return queries.orders_in_sequence(base, list(islice(found, SEARCH_LIMIT)))


def _search(base: Query, words: str) -> list[Order]:
    if is_chosung_query(words):
        return load_chosung_matches(base, words)
    tokens = search_query_tokens(words)
    if not tokens:
        return []
    return queries.latest_numbered(queries.with_every_word(base, tokens), SEARCH_LIMIT)


def _browse(base: Query, period: str, today: datetime.date | None) -> list[Order]:
    if period not in ("recent", "older"):
        return queries.latest_numbered(base, BROWSE_LIMIT)
    in_period = feed.apply_period(base, older=period == "older", today=today or get_today_kst())
    return queries.latest_built(in_period, RECENT_LIMIT if period == "recent" else BROWSE_LIMIT)


def load_completion_orders(
    db: Session | scoped_session,
    *,
    search_q: str = "",
    focus_order_id: int | None = None,
    current_user: User | None = None,
    mine_only: bool = False,
    partner_org: str = "",
    period: str = "",
    today: datetime.date | None = None,
) -> list[Order]:
    """완료 목록에 보여 줄 주문을 읽는다.

    Args:
        db: DB 세션.
        search_q: 찾는 말. 빈칸뿐이면 찾지 않는 것으로 본다.
        focus_order_id: 이 주문 하나만 읽는다. 찾는 말과 기간은 보지 않는다.
        current_user: 보는 사람.
        mine_only: 이 사람이 맡은 주문만 준다.
        partner_org: 이 거래처 주문만 준다. 비어 있으면 모두 준다.
        period: `recent` 는 최근 한 달, `older` 는 그보다 지난 것. 찾을 때는 보지 않는다.
        today: 기간을 셀 오늘. 비우면 한국 날짜로 오늘을 쓴다.
    """
    base = queries.in_partner(completion_query(db), partner_org)
    base = queries.only_mine(base, current_user, mine_only=mine_only)
    words = (search_q or "").strip()
    if focus_order_id:
        orders = load_focus_order_only(base, focus_order_id)
    elif words:
        orders = _search(base, words)
    else:
        orders = _browse(base, period, today)
    if not mine_only:
        return orders
    return [order for order in orders if is_order_related_to_user(order, current_user)]
