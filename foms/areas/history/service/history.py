"""수정 이력 목록의 한 줄과 옆 창에 보일 값을 만든다."""

from copy import deepcopy
from typing import Any

from sqlalchemy.orm import Session

from foms.areas.history.queries.history import (
    HISTORY_DASHBOARD_PAGE_SIZE,
    compute_history_page_blob,
    fetch_history_orders_by_ids,
    history_orders,
)
from foms.areas.history.schemas.history import HistoryAsk, HistoryPage
from foms.core.money import balance, overpaid, won
from foms.core.order_doc import deposit_amount, read_doc, shipping_price
from foms.services.common.dashboard_cache import (
    KEY_VERSION,
    TTL_PANEL_ROWS,
    build_dashboard_cache_key,
    get_or_compute_dashboard_slice,
)
from foms.services.erp_display import _erp_get_stage, apply_erp_display_fields
from foms.services.erp_mobile_order_display import build_mobile_queue_batch_context, build_mobile_queue_order_row
from foms.services.erp_order_flags import is_erp_order_record
from foms.services.erp_permissions import is_order_related_to_user
from foms.services.erp_product_items import build_product_items_for_orders
from foms.services.orders.status_constants import STATUS
from models import Order, User

_QUEUE_BLANK = ("", "-", None)


def _fill_queue_row_column_fallbacks(row: dict[str, Any], order: Order) -> dict[str, Any]:
    """Fill queue-card blanks from Order columns when structured_data has no parties/site.

    History search includes legacy rows whose name/phone/address live on columns only.
    Mobile queue rows otherwise read structured_data and would render '-'.

    Args:
        row: Dict from ``build_mobile_queue_order_row``.
        order: ORM (or display) order used to fill blanks.

    Returns:
        The same ``row`` dict, mutated in place.
    """
    if row.get("customer_name") in _QUEUE_BLANK and getattr(order, "customer_name", None):
        row["customer_name"] = order.customer_name
    if row.get("phone") in _QUEUE_BLANK and getattr(order, "phone", None):
        row["phone"] = order.phone
    if row.get("address") in _QUEUE_BLANK and getattr(order, "address", None):
        row["address"] = order.address
    if row.get("manager_name") in _QUEUE_BLANK and getattr(order, "manager_name", None):
        row["manager_name"] = order.manager_name
    return row


def build_queue_rows(db, orders: list[Order], user) -> dict[int, dict[str, Any]]:
    """Build mobile v2 queue-card rows for history search (batch, no N+1).

    Args:
        db: SQLAlchemy session.
        orders: Page of Order rows already fetched for the history list.
        user: Current user (quest assignee / can-approve).

    Returns:
        Mapping of order id → queue-card view-model dict.
    """
    if not orders:
        return {}

    batch_ctx = build_mobile_queue_batch_context(db, orders)
    out: dict[int, dict[str, Any]] = {}
    for order in orders:
        row = build_mobile_queue_order_row(db, order, user, batch_ctx=batch_ctx)
        out[int(order.id)] = _fill_queue_row_column_fallbacks(row, order)
    return out


def load_page(db: Session, user: User, ask: HistoryAsk) -> HistoryPage:
    """목록 한 쪽을 읽는다. 주문 번호와 건수는 잠깐 담아 두고 다시 쓴다."""
    if not ask.has_filter and not ask.mine_only:
        return HistoryPage([], ask.page, 0, 0)
    query = history_orders(db, user, ask)
    found = get_or_compute_dashboard_slice(
        build_dashboard_cache_key("history", "page_rows", _cache_words(user, ask)),
        TTL_PANEL_ROWS,
        lambda: compute_history_page_blob(query, page=ask.page, per_page=HISTORY_DASHBOARD_PAGE_SIZE),
        page="history",
        slice_name="page_rows",
    )
    orders = fetch_history_orders_by_ids(query, [int(order_id) for order_id in found.get("order_ids") or []])
    if ask.mine_only:
        orders = [order for order in orders if is_order_related_to_user(order, user)]
    return HistoryPage(orders, int(found["page"]), int(found["total_pages"]), int(found["total_orders"]))


def _cache_words(user: User, ask: HistoryAsk) -> dict[str, Any]:
    """담아 둔 값을 가르는 열쇠. 옛 코드와 새 코드가 같은 값을 함께 쓰므로 글자 하나도 달라지면 안 된다."""
    words = {
        "v": KEY_VERSION,
        "uid": user.id,
        "role": user.role,
        "team": user.team,
        "mine": ask.mine_only,
        "partner_org": ask.partner_org,
        "scope": "active_all",
        "search": "visible_v5",  # 찾는 규칙을 바꾸면 숫자를 올려 옛 규칙으로 찾은 값을 버린다
        "q": ask.words,
        "stage": ask.stage,
        "from": ask.date_from,
        "to": ask.date_to,
        "page": ask.page,
        "auto_browse": ask.is_browsing_mine,
    }
    # 프리랜서로 지정하거나 푼 직후에 그 전에 담아 둔 값을 받지 않게 한다.
    return {**words, "freelancer": True} if ask.is_freelancer else words


def list_rows(db: Session, orders: list[Order], user: User) -> list[dict[str, Any]]:
    """목록에 올릴 줄."""
    rows = [_shown(order) for order in orders]
    build_product_items_for_orders(db, [row["display_o"] for row in rows])
    cards = build_queue_rows(db, orders, user)
    return [{**row, "queue_row": cards.get(int(row["_order"].id))} for row in rows]


def _shown(order: Order) -> dict[str, Any]:
    """주문 하나를 화면에 보일 값으로 바꾼다. `completed_date` 는 완료 화면처럼 시공일이다."""
    doc = read_doc(order.structured_data)
    is_erp = is_erp_order_record(order)
    shown = order
    if is_erp and order.structured_data:
        # 칸에는 'ERP Order' 같은 임시 값이 남아 있기도 해서, 사본을 떠 문서에 적힌 값으로 채운다.
        shown = deepcopy(order)
        apply_erp_display_fields(shown)
    return {
        "_order": order,
        "_sd": doc,
        "stage": _erp_get_stage(order, doc) if is_erp else STATUS.get(order.status, order.status or "-"),
        "display_o": shown,
        "completed_date": ((doc.get("schedule") or {}).get("construction") or {}).get("date") or None,
    }


def sheet_values(db: Session, order: Order) -> dict[str, Any]:
    """옆 창에 보일 주문 하나와 받을 돈."""
    row = _shown(order)
    build_product_items_for_orders(db, [row["display_o"]])
    price, deposit = shipping_price(row["_sd"]), deposit_amount(row["_sd"])
    # 받을 돈은 0 아래로 내려가지 않으므로, 더 받은 돈은 따로 보여 준다.
    extra = 0 if price is None else overpaid(price, deposit or 0)
    return {
        "o": order,
        "d": row["display_o"],
        "stage": row["stage"],
        "completed_date": row["completed_date"],
        "shipping_price_display": _krw(price),
        "deposit_display": _krw(deposit),
        "balance_display": _krw(None if price is None else balance(price, deposit or 0)),
        "overpaid_display": _krw(extra) if extra else "",
        "has_settlement": price is not None or deposit is not None,
    }


def _krw(value: int | None) -> str:
    return won(value) if value is None else f"{won(value)}원"
