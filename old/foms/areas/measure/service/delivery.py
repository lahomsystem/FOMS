"""AS 물건을 실측 가는 길에 함께 전하는 일(동행 전달)을 줄과 날짜 칸에 붙인다."""

from __future__ import annotations

from typing import Any

from foms.areas.measure.queries.board import measurement_days_of
from foms.areas.measure.schemas.look import Look
from foms.services.common.ept_b7_profile import phase
from foms.services.orders.sales_delivery_map import build_sales_delivery_by_ref
from foms.services.orders.sales_delivery_staff import assignable_manager_names

#: 한 번에 읽는 동행 전달의 상한. 넘으면 화면이 일부가 빠졌다고 알린다.
MEASUREMENT_SALES_DELIVERY_CAP = 300


def attach_deliveries(db, look: Look, rows: list, *, hidden: bool) -> dict[str, Any]:
    """줄마다 동행 전달을 붙이고, 화면 틀에 넘길 값을 준다.

    Args:
        hidden: 프리랜서가 볼 때 참. 전달은 다른 손님의 주문이라 보여 주지 않는다.
    """
    with phase("sales_delivery"):
        deliveries = (
            {"by_ref": {}, "total": 0, "truncated": False} if hidden
            else build_sales_delivery_by_ref(db, cap=MEASUREMENT_SALES_DELIVERY_CAP, partner_org=look.partner_org)
        )
    by_ref = deliveries["by_ref"]
    for order in rows:
        order.sales_delivery_items = by_ref.get(order.id, [])
    shown = sum(len(order.sales_delivery_items) for order in rows)
    filters = look.filters
    return {
        "sales_delivery_visible_total": shown,
        "sales_delivery_truncated": deliveries["truncated"],
        "sales_delivery_cap": MEASUREMENT_SALES_DELIVERY_CAP,
        "sales_delivery_staff_names": assignable_manager_names(db) if shown else [],
        "measurement_panel_delivery_counts": _build_panel_delivery_counts(
            db, by_ref, filters.range_start_str, filters.range_end_str, look.partner_org
        ),
    }


def _build_panel_delivery_counts(
    db, by_ref: dict, range_start_str: str, range_end_str: str, partner_org: str = ''
) -> dict[str, int]:
    """날짜마다 그날 실측할 주문에 딸린 전달 건수를 더한다.

    전달은 AS 탭에서 자주 바뀐다. 날짜 칸과 함께 담아 두면 한 번 바뀔 때마다 칸 전체를 다시 세므로
    화면을 그릴 때 따로 붙인다.
    """
    if not by_ref:
        return {}
    counts: dict[str, int] = {}
    pairs = measurement_days_of(db, by_ref.keys(), range_start_str, range_end_str, partner_org)
    for order_id, day in dict.fromkeys((order_id, day) for order_id, day in pairs if day):
        item_count = len(by_ref.get(order_id) or [])
        if item_count:
            counts[day] = counts.get(day, 0) + item_count
    return counts
