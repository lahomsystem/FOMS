"""달력에 올릴 주문을 만든다."""

from __future__ import annotations

from foms.areas.order_lookup.queries.calendar import load_calendar_orders
from foms.core.db import get_db
from foms.services.erp_order_flags import is_erp_order_record

_STATUS_COLORS = {
    "RECEIVED": "#3788d8",
    "MEASURED": "#f39c12",
    "SCHEDULED": "#e74c3c",
    "SHIPPED_PENDING": "#ff6b35",
    "COMPLETED": "#2ecc71",
    "AS_RECEIVED": "#9b59b6",
    "AS_COMPLETED": "#1abc9c",
}


def _erp_product(items, product):
    """첫 품목 이름을 쓰고 더 있으면 몇 개인지 붙인다."""
    if not items:
        return product
    first_item = items[0]
    product_name = first_item.get("product_name") or first_item.get("name")
    if not product_name:
        return product
    return f"{product_name} 외 {len(items) - 1}개" if len(items) > 1 else product_name


def _erp_schedule_value(structured_data, kind, key):
    """일정 칸의 값 하나."""
    return ((structured_data.get("schedule") or {}).get(kind) or {}).get(key)


def _apply_erp_order_display_overrides(
    order,
    *,
    customer_name: str,
    phone: str,
    address: str,
    product: str,
    measurement_date,
    measurement_time,
    scheduled_date,
):
    """Overlay ERP Order structured-data fields on top of the flat legacy columns."""
    structured_data = getattr(order, "structured_data", None)
    if not (is_erp_order_record(order) and isinstance(structured_data, dict)):
        return customer_name, phone, address, product, measurement_date, measurement_time, scheduled_date

    customer_name = (
        ((structured_data.get("parties") or {}).get("customer") or {}).get("name") or customer_name
    )
    phone = ((structured_data.get("parties") or {}).get("customer") or {}).get("phone") or phone
    site = structured_data.get("site") or {}
    address = site.get("address_full") or site.get("address_main") or address
    product = _erp_product(structured_data.get("items") or [], product)
    measurement_date = _erp_schedule_value(structured_data, "measurement", "date") or measurement_date
    measurement_time = _erp_schedule_value(structured_data, "measurement", "time") or measurement_time
    scheduled_date = _erp_schedule_value(structured_data, "construction", "date") or scheduled_date

    return customer_name, phone, address, product, measurement_date, measurement_time, scheduled_date


def _build_start_date_value(order, measurement_date, scheduled_date):
    """Choose the date field that backs the calendar event start date."""
    if is_erp_order_record(order) and measurement_date:
        return measurement_date

    status = getattr(order, "status", None) or ""
    status_date_map = {
        "RECEIVED": getattr(order, "received_date", None),
        "MEASURED": measurement_date,
        "SCHEDULED": scheduled_date,
        "SHIPPED_PENDING": scheduled_date,
        "COMPLETED": getattr(order, "completion_date", None),
        "AS_RECEIVED": getattr(order, "as_received_date", None),
        "AS_COMPLETED": getattr(order, "as_completed_date", None),
    }
    return status_date_map.get(status)


def _build_status_time_map(order, measurement_time):
    """Return the time-map that mirrors the legacy calendar surface."""
    return {
        "RECEIVED": getattr(order, "received_time", None),
        "MEASURED": measurement_time,
        "SCHEDULED": None,
        "SHIPPED_PENDING": None,
        "COMPLETED": None,
        "AS_RECEIVED": None,
        "AS_COMPLETED": None,
    }


def _calendar_fields(order) -> dict:
    """옛 칸 값을 읽고 그 위에 ERP 주문 값을 덮는다."""
    names = ("customer_name", "phone", "address", "product", "measurement_date", "measurement_time", "scheduled_date")
    flat = {name: getattr(order, name, None) or "" for name in names[:4]}
    flat.update({name: getattr(order, name, None) for name in names[4:]})
    return dict(zip(names, _apply_erp_order_display_overrides(order, **flat)))


def _split_start_dates(start_date_value) -> list:
    """쉼표로 이은 날짜를 나눈다. 날짜 꼴이 하나도 없으면 적힌 값을 그대로 쓴다."""
    start_dates_list = [
        value.strip()
        for value in str(start_date_value).split(",")
        if value.strip() and len(value.strip()) == 10
    ]
    if not start_dates_list:
        raw_value = str(start_date_value).strip()
        start_dates_list = [raw_value] if raw_value else []
    return start_dates_list


def _extended_props(order, fields: dict, status: str) -> dict:
    """달력에서 눌렀을 때 보여 줄 값."""
    return {
        "customer_name": fields["customer_name"],
        "phone": fields["phone"],
        "address": fields["address"],
        "product": fields["product"],
        "options": getattr(order, "options", None),
        "notes": getattr(order, "notes", None),
        "status": status,
        "received_date": getattr(order, "received_date", None),
        "received_time": getattr(order, "received_time", None),
        "measurement_date": fields["measurement_date"],
        "measurement_time": fields["measurement_time"],
        "completion_date": getattr(order, "completion_date", None),
        "scheduled_date": fields["scheduled_date"],
        "as_received_date": getattr(order, "as_received_date", None),
        "as_completed_date": getattr(order, "as_completed_date", None),
        "manager_name": getattr(order, "manager_name", None),
    }


def _event_start(one_date: str, status: str, measurement_time, time_str):
    """일정이 시작하는 때와 하루 종일인지."""
    if status == "MEASURED" and measurement_time in ["종일", "오전", "오후"]:
        return one_date, True
    if time_str:
        return f"{one_date}T{time_str}:00", False
    return one_date, True


def _order_events(order) -> list:
    """주문 한 건이 달력에 올리는 일정들. 날짜가 없으면 빈 목록이다."""
    fields = _calendar_fields(order)
    start_date_value = _build_start_date_value(order, fields["measurement_date"], fields["scheduled_date"])
    if not start_date_value:
        return []
    start_dates_list = _split_start_dates(start_date_value)

    status = getattr(order, "status", None) or ""
    time_str = _build_status_time_map(order, fields["measurement_time"]).get(status)
    color = _STATUS_COLORS.get(status, "#3788d8")
    title = f"{fields['customer_name']} | {fields['phone']} | {fields['product']}"
    extended_props = _extended_props(order, fields, status)

    events = []
    for index, one_date in enumerate(start_dates_list):
        start_datetime, all_day = _event_start(one_date, status, fields["measurement_time"], time_str)
        events.append(
            {
                "id": f"{order.id}-{index}-{one_date}"
                if len(start_dates_list) > 1
                else order.id,
                "title": title,
                "start": start_datetime,
                "allDay": all_day,
                "backgroundColor": color,
                "borderColor": color,
                "extendedProps": extended_props,
            }
        )
    return events


def _date_range(start_date, end_date):
    """달력이 보낸 기간에서 날짜만 떼어 낸다. 한쪽이라도 없으면 기간을 걸지 않는다."""
    if not (start_date and end_date):
        return None
    if "T" in str(start_date):
        return str(start_date).split("T")[0], str(end_date).split("T")[0]
    return start_date, end_date


def _parse_limit(limit_raw) -> int:
    """건수 제한은 100 에서 5000 사이, 읽지 못하면 2000 이다."""
    try:
        limit = int(limit_raw)
    except (TypeError, ValueError):
        limit = 2000
    return max(100, min(limit, 5000))


def calendar_orders_response(args) -> list:
    """Build the `/api/orders` FullCalendar payload from the query ``args``."""
    start_date = args.get("start")
    end_date = args.get("end")
    status_filter = args.get("status")
    limit_raw = args.get("limit", "2000")

    orders = load_calendar_orders(
        get_db(),
        status_filter=status_filter,
        date_range=_date_range(start_date, end_date),
        limit=_parse_limit(limit_raw),
    )

    events = []
    for order in orders:
        events.extend(_order_events(order))
    return events
