"""휴지통 목록의 한 줄을 만들고 되살린다."""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy import inspect as sa_inspect
from sqlalchemy.orm import Session

from foms.areas.order_rules.service.display_fields import apply_erp_display_fields
from foms.areas.order_rules.service.display_utils import format_options_for_display
from foms.areas.order_rules.service.draft_guard import is_unrestorable_trashed_draft
from foms.areas.order_rules.service.order_flags import is_erp_order_record
from foms.areas.order_rules.service.shared import ensure_dict
from foms.areas.order_trash.queries.orders import list_trash
from foms.areas.order_trash.service.soft_delete import restore_order
from foms.core.cache import invalidate_dashboard_caches_after_delete_transition
from models import Order

logger = logging.getLogger("foms.web.orders.trash")


def _build_erp_order_options_summary(structured_data: Any) -> str:
    """첫 품목의 규격 · 색 · 손잡이 같은 옵션을 한 줄로 적는다."""
    sd = ensure_dict(structured_data)
    raw_items = sd.get("items") or []
    if isinstance(raw_items, dict):
        raw_items = [raw_items]
    if not isinstance(raw_items, list) or not raw_items:
        return ""

    first_item = raw_items[0]
    if not isinstance(first_item, dict):
        return ""

    label_map = {
        "standard": "Spec",
        "internal": "Internal",
        "color": "Color",
        "option_detail": "Option",
        "handle": "Handle",
        "misc": "Misc",
    }
    summary_parts = []
    for key, label in label_map.items():
        value = first_item.get(key)
        if isinstance(value, str):
            value = value.strip()
        if value:
            summary_parts.append(f"{label}: {value}")
    return ", ".join(summary_parts)


#: 휴지통 목록이 읽는 칸. 화면은 칸이 빠져도 오류 없이 빈칸을 그리므로 고르지 않고 주문의 칸을 모두 읽는다.
_TRASH_ROW_KEYS = tuple(attr.key for attr in sa_inspect(Order).column_attrs)
TRASH_COLUMNS = tuple(getattr(Order, key) for key in _TRASH_ROW_KEYS)


class TrashDisplayRow:
    """휴지통 목록의 한 줄. DB 와 이어지지 않은 사본이라 화면용으로 고쳐도 주문이 바뀌지 않는다."""

    def __init__(self, values: dict[str, Any]) -> None:
        self.__dict__.update(values)


def _trash_display_row(order: Any) -> TrashDisplayRow:
    """읽어 온 주문을 목록의 한 줄로 옮긴다."""
    return TrashDisplayRow({key: getattr(order, key) for key in _TRASH_ROW_KEYS})


def build_trash_display_orders(orders: list[Any]) -> list[TrashDisplayRow]:
    """읽어 온 주문들을 화면에 보일 줄로 만든다. 받은 주문은 고치지 않는다."""
    display_orders = []
    for order in orders:
        order_display = _trash_display_row(order)
        order_display.display_options = format_options_for_display(order.options)
        # 되살릴 때와 같은 기준으로 가려, 되살릴 수 없는 주문은 화면에서 미리 막고 까닭을 보여 준다.
        order_display.is_unrestorable_draft = is_unrestorable_trashed_draft(order)

        if is_erp_order_record(order) and getattr(order, "structured_data", None):
            order_display.structured_data = ensure_dict(order.structured_data)
            apply_erp_display_fields(order_display)

            options_summary = _build_erp_order_options_summary(order_display.structured_data)
            if options_summary:
                order_display.display_options = options_summary
                order_display.options = options_summary
            elif str(getattr(order_display, "options", "") or "").strip() in {"''", '""', "-", "ERP Order"}:
                order_display.options = ""
        elif getattr(order_display, "display_options", None):
            order_display.options = order_display.display_options

        display_orders.append(order_display)
    return display_orders


def read_trash(db: Session, search_term: str) -> list[TrashDisplayRow]:
    """휴지통 화면의 목록. 찾는 글이 있으면 그 글이 든 주문만 준다."""
    return build_trash_display_orders(list_trash(db, TRASH_COLUMNS, search_term))


def invalidate_dashboard_caches_after_delete(reason: str) -> None:
    """지우거나 되살린 주문이 현황판에 바로 드러나게 캐시를 비운다. 못 비우면 기록만 남긴다."""
    try:
        invalidate_dashboard_caches_after_delete_transition(reason)
    except Exception:  # noqa: BLE001 — 주문은 이미 저장됐으니 캐시를 못 비워도 실패로 답하지 않는다
        logger.warning("post %s dashboard cache invalidate failed", reason, exc_info=True)


def restore_trashed_order(db: Session, order: Order, actor_user_id: Any) -> dict[str, Any]:
    """휴지통의 주문 하나를 되살리고 감사 줄에 적을 앞뒤 상태를 준다. 커밋은 부르는 쪽이 한다."""
    from_status = str(order.status or "")
    original_status = order.original_status
    if from_status == "DELETED":
        # 여러 건 지우기나 밤 작업이 지운 주문은 상태까지 DELETED 로 바뀌어 있다. 상태도 되돌려야 목록에 다시 나온다.
        order.status = order.original_status or "RECEIVED"
        order.original_status = None
        order.deleted_at = None
    else:
        # 상태를 그대로 둔 채 지운 주문이라 지운 때와 까닭만 비운다.
        restore_order(db, order_id=order.id, actor_user_id=actor_user_id)
    return {
        "from_status": from_status,
        "to_status": str(order.status or ""),
        "original_status": original_status,
    }
