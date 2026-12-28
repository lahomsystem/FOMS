"""주문 바뀐 내역 구역의 주소. 옛 주소마다 새 view 를 잇는다."""

from __future__ import annotations

from foms.areas.order_changes.routes import change_events, events, reasons, undo

__all__ = ["NEW_VIEWS"]

#: 옛 endpoint 이름 → 새 view.
NEW_VIEWS = {
    "events.api_order_events": events.api_order_events,
    "events.api_order_field_changes": events.api_order_field_changes,
    "events.api_change_reason_stats": reasons.api_change_reason_stats,
    "events.api_change_reason_codes": reasons.api_change_reason_codes,
    "events.api_set_order_change_reason": reasons.api_set_order_change_reason,
    "events.api_order_change_events": change_events.api_order_change_events,
    "events.api_my_change_events": change_events.api_my_change_events,
    "events.api_compensate_change_event": undo.api_compensate_change_event,
    "events.api_restore_field_change": undo.api_restore_field_change,
}
