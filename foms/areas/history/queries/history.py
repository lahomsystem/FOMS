"""과거 이력 목록에 올릴 주문을 DB 에서 찾는다."""

from __future__ import annotations

from typing import Any

from sqlalchemy import and_, or_
from sqlalchemy.orm import Query, Session

from foms.areas.history.schemas.history import HistoryAsk
from foms.services.auth.freelancer_lists import freelancer_mine_sql_filter
from foms.services.common.partner_order_filter import partner_order_clause
from foms.services.erp_dashboard_search import search_query_tokens, visible_order_search_clause
from foms.services.erp_permissions import build_mine_sql_filter, mine_membership_clause
from foms.services.foms_unified_search import chosung_matching_order_ids, is_chosung_query
from foms.services.shipment.search_list import trashed_only
from models import Order, User

HISTORY_DASHBOARD_PAGE_SIZE = 50


def paginate_history_order_ids(
    list_query: Query,
    *,
    page: int,
    per_page: int = HISTORY_DASHBOARD_PAGE_SIZE,
) -> tuple[int, int, int, list[int]]:
    """쪽 번호 · 모두 몇 쪽 · 모두 몇 건 · 이 쪽의 주문 번호. 주문은 읽지 않고 번호만 읽는다."""
    if page < 1:
        page = 1
    total_orders = int(list_query.order_by(None).count())
    total_pages = (total_orders + per_page - 1) // per_page if total_orders else 0
    if total_pages and page > total_pages:
        page = total_pages
    offset = (page - 1) * per_page
    id_rows = (
        list_query.order_by(Order.created_at.desc())
        .with_entities(Order.id)
        .offset(offset)
        .limit(per_page)
        .all()
    )
    order_ids = [int(row[0]) for row in id_rows]
    return page, total_pages, total_orders, order_ids


def compute_history_page_blob(list_query: Query, *, page: int, per_page: int) -> dict[str, Any]:
    """잠깐 담아 둘 목록 한 쪽. 주문 번호와 건수만 담는다."""
    page, total_pages, total_orders, order_ids = paginate_history_order_ids(
        list_query,
        page=page,
        per_page=per_page,
    )
    return {
        "page": page,
        "total_pages": total_pages,
        "total_orders": total_orders,
        "order_ids": order_ids,
    }


def fetch_history_orders_by_ids(list_query: Query, order_ids: list[int]) -> list[Order]:
    """번호로 주문을 한꺼번에 읽는다. 담아 둔 번호라도 이 사람이 볼 수 있는 주문만 나오게 같은 조건을 다시 건다."""
    if not order_ids:
        return []
    rows = (
        list_query.order_by(None)
        .filter(Order.id.in_(order_ids))
        .all()
    )
    by_id = {int(o.id): o for o in rows}
    return [by_id[i] for i in order_ids if i in by_id]


def history_orders(db: Session, user: User, ask: HistoryAsk, *, trashed: bool = False) -> Query[Order]:
    """고른 것에 맞는 주문. 끝난 지 오래된 주문도 넣는다. `trashed` 면 휴지통에 버린 주문만 준다.

    주문 화면이 쓰는 `dashboard_active_filter` 는 끝난 지 60일이 넘은 주문을 빼므로 여기서 쓰면 안 된다.
    """
    query = db.query(Order).filter(partner_order_clause(ask.partner_org))
    if ask.mine_only:
        mine = mine_membership_clause(build_mine_sql_filter(user))
        query = query.filter(Order.id == -1 if mine is None else mine)
    if ask.words:
        query = query.filter(_has_words(db, user, ask))
    if ask.stage:
        query = query.filter(_at_stage(ask.stage))
    if ask.date_from:
        query = query.filter(Order.created_at >= f"{ask.date_from} 00:00:00")
    if ask.date_to:
        query = query.filter(Order.created_at <= f"{ask.date_to} 23:59:59")
    return query.filter(trashed_only() if trashed else Order.active_filter())


def _has_words(db: Session, user: User, ask: HistoryAsk) -> Any:
    """찾는 말이 들어 있는 주문. 낱말을 가르는 법과 초성으로 찾는 법은 통합 검색 미리보기와 같다."""
    if not is_chosung_query(ask.words):
        return and_(*[visible_order_search_clause(word) for word in search_query_tokens(ask.words)])
    # 초성 검색은 정해진 건수까지만 찾는다. 남의 주문이 그 건수를 채워 프리랜서의 주문이 빠지지 않게 먼저 좁힌다.
    scope = and_(*freelancer_mine_sql_filter(user)) if ask.is_freelancer else None
    return Order.id.in_(chosung_matching_order_ids(db, ask.words, scope=scope) or [-1])


def _at_stage(stage: str) -> Any:
    """이 단계에 있는 주문. 옛 주문은 `status` 에 단계를 적었고, 실측은 이름이 셋이다."""
    choices = [Order.erp_stage_code == stage, Order.status == stage]
    if stage == "MEASURE":
        choices.append(Order.status.in_(("MEASURE", "MEASURED", "REGIONAL_MEASURED")))
    return or_(*choices)
