"""휴대폰 실측 목록의 줄을 만든다."""

from __future__ import annotations

from typing import Any

from foms.areas.measure.queries.people import load_same_day_marks
from foms.areas.measure.schemas.visit_marks import is_visit_marked
from foms.areas.measure.service.glance import build_site_memo
from foms.services.erp_display import normalize_manager_name
from foms.services.erp_mobile_order_display import build_mobile_queue_batch_context, build_mobile_queue_order_row


def build_phone_rows(db, rows: list, user, visit_date: str | None) -> list[dict[str, Any]]:
    """표의 줄 순서 그대로 휴대폰 줄을 만든다.

    Args:
        visit_date: '다녀옴'과 당일 표시의 기준 날짜. 기간을 볼 때는 None 이고 두 표시를 모두 끈다.
    """
    # 줄마다 따로 읽지 않게 첨부 · 담당 이름을 한 번에 읽어 둔다.
    batch = build_mobile_queue_batch_context(db, rows)
    phone_rows = [_phone_row(db, order, user, batch, visit_date) for order in rows]
    if visit_date and phone_rows:
        marks = load_same_day_marks(db, (row.get('id') for row in phone_rows), visit_date)
        for row in phone_rows:
            row['same_day_mark'] = marks.get(row.get('id'))
    return phone_rows


def _phone_row(db, order, user, batch, visit_date: str | None) -> dict[str, Any]:
    row = build_mobile_queue_order_row(db, order, user, batch_ctx=batch)
    # 담당이 사람 번호로 저장된 주문이 있어 이름으로 바꾼다.
    manager = normalize_manager_name(
        ((order.structured_data or {}).get('parties') or {}).get('manager'),
        getattr(order, 'manager_name', None),
    )
    if manager:
        row['manager_name'] = manager
    row['channel_source'] = getattr(order, 'channel_source', None)
    row['partner_name'] = getattr(order, 'partner_name', None)
    row.update(build_site_memo(order))
    row['sales_delivery_items'] = getattr(order, 'sales_delivery_items', None) or []
    row['measurement_visit_done'] = bool(visit_date) and is_visit_marked(order.structured_data, visit_date)
    return row
