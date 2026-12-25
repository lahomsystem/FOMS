"""영업 직접 배송을 지도에 올릴 값."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from foms.areas.order_rules.queries.sales_delivery_map import sales_delivery_orders
from foms.areas.order_rules.service.sales_delivery_link import derive_display_state, read_link
from foms.services.as_content_safety import as_content_html_to_text
from foms.services.schedule_recommendations import get_order_display_address, get_order_display_customer_name
from models import Order

# 카드 한 줄에 들어가는 길이. 넘으면 말줄임한다.
_ITEM_TEXT_MAX = 60
_INCLUDED_STATES = ("assigned", "delivered")


def _item_text_of(sd: dict[str, Any] | None) -> str:
    """AS 내용(`shipment.as_content`) 을 카드 한 줄짜리 평문으로 줄인다.

    Args:
        sd: 전달 건 주문의 structured_data(None 허용).

    Returns:
        개행을 공백으로 접고 `_ITEM_TEXT_MAX` 자에서 말줄임한 평문. 내용이 없으면 ''.
    """
    shipment = (sd or {}).get("shipment")
    if not isinstance(shipment, dict):
        return ""
    text = as_content_html_to_text(shipment.get("as_content")).replace("\n", " ").strip()
    if len(text) <= _ITEM_TEXT_MAX:
        return text
    return text[: _ITEM_TEXT_MAX - 1].rstrip() + "…"


def _row_to_item(order: Order, link: dict[str, Any], state: str) -> dict[str, Any]:
    """AS 전달 주문 1건 + 그 링크 + 표시 상태 -> 실측 대시보드 item dict(스펙 §4.2).

    Args:
        order: 전달 건 Order(id/customer_name/address/structured_data 만 로드됨).
        link: `read_link(order.structured_data)` 결과(None 아님이 호출부 전제).
        state: `derive_display_state` 결과("assigned" 또는 "delivered").

    Returns:
        `{order_id, customer_name, address, item_text, state, ref_date, ref_manager,
        assigned_by, assigned_at}`.
    """
    return {
        "order_id": order.id,
        "customer_name": get_order_display_customer_name(order),
        "address": get_order_display_address(order),
        "phone": order.phone or "",
        "item_text": _item_text_of(order.structured_data),
        "state": state,
        "ref_date": link.get("ref_date"),
        "ref_manager": link.get("ref_manager"),
        "assigned_by": link.get("assigned_by"),
        "assigned_at": link.get("assigned_at"),
    }


def _group_by_ref(orders: list[Order]) -> dict[int, list[dict[str, Any]]]:
    """배정 링크가 있고 택배가 아닌 건만 실측 주문 번호로 묶는다."""
    by_ref: dict[int, list[dict[str, Any]]] = {}
    for order in orders:
        sd = order.structured_data if isinstance(order.structured_data, dict) else None
        link = read_link(sd)
        if link is None:
            continue
        state = derive_display_state(sd)
        ref_id = link.get("ref_order_id")
        if state not in _INCLUDED_STATES or ref_id is None:
            continue
        by_ref.setdefault(ref_id, []).append(_row_to_item(order, link, state))
    return by_ref


def build_sales_delivery_by_ref(db: Session, *, cap: int = 300, partner_org: str = '') -> dict[str, Any]:
    """끝나지 않은 AS 가운데 영업이 전달할 건을 실측 주문 번호(ref_order_id)로 묶는다.

    아직 배정하지 않았거나 택배로 바꾼 건은 실측 화면에 보여 줄 배정 정보가 없어 뺀다.

    Args:
        db: SQLAlchemy 세션.
        cap: 한 번에 읽는 최대 건수. 넘으면 뒤쪽을 자르고 `truncated=True` 로 알린다.
        partner_org: 협력사 번호를 적은 글자. "all" 이면 협력사 주문만, 비어 있으면 거르지 않는다.

    Returns:
        `{"by_ref": {ref_order_id: [item, ...]}, "total": int, "truncated": bool}`.
        `total` 은 `by_ref` 에 실제로 담긴 건수다.
    """
    rows = sales_delivery_orders(db, limit=cap + 1, partner_org=partner_org)
    by_ref = _group_by_ref(rows[:cap])
    total = sum(len(items) for items in by_ref.values())
    return {"by_ref": by_ref, "total": total, "truncated": len(rows) > cap}
