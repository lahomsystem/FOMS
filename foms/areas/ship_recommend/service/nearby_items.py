"""가까운 일정 후보가 될 시공 · 실측 주문을 고른다."""

from __future__ import annotations

import logging
import math
import re

from sqlalchemy.orm import Session

from foms.areas.ship_recommend.queries.nearby import (
    construction_candidates,
    measurement_candidates,
)
from foms.services.erp_display import normalize_manager_name
from foms.services.erp_order_flags import is_erp_order_record
from foms.services.geocode_helpers import get_order_display_address
from foms.services.orders.sales_delivery_staff import drop_freelancer_items

SEARCH_RADII_KM = [1.0, 3.0, 5.0, 10.0, 15.0, 20.0, 25.0, 30.0]
NEARBY_MAX_RESULTS = 5
GEOCODE_WORKERS = 10
_AS_NEARBY_EXCLUDED_STATUSES = ("AS_RECEIVED", "AS_COMPLETED", "DELETED")
_SELF_MEASUREMENT_STATUSES = ("SELF_MEASUREMENT", "SELF_MEASURED")
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_LOGGER = logging.getLogger("foms.services.schedule_recommendations")


def get_order_schedule_date(order, ref_date: str | None = None):
    """주문의 가장 이른 시공일."""
    if not order:
        return None

    def _valid(date_value):
        value = str(date_value).strip() if date_value else ""
        return value if value and (not ref_date or value >= ref_date) else None

    structured_data = getattr(order, "structured_data", None)
    if is_erp_order_record(order) and isinstance(structured_data, dict):
        construction_date = (
            ((structured_data.get("schedule") or {}).get("construction") or {}).get("date")
        )
        if valid_date := _valid(construction_date):
            return valid_date

    if valid_date := _valid(getattr(order, "scheduled_date", None)):
        return valid_date

    schedule_dates = getattr(order, "schedule_dates", None)
    if schedule_dates:
        dates = sorted(
            row.date
            for row in schedule_dates
            if row.kind == "construction" and _valid(row.date)
        )
        if dates:
            return dates[0]
    return None


def get_order_display_customer_name(order) -> str:
    """후보에 보일 손님 이름."""
    if not order:
        return ""
    structured_data = getattr(order, "structured_data", None)
    if isinstance(structured_data, dict):
        name = ((structured_data.get("parties") or {}).get("customer") or {}).get("name")
        if name and str(name).strip():
            return str(name).strip()
    return (getattr(order, "customer_name", None) or "").strip()


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """두 좌표의 직선거리(km)."""
    radius_km = 6371.0
    delta_lat = math.radians(lat2 - lat1)
    delta_lng = math.radians(lng2 - lng1)
    a_term = (
        math.sin(delta_lat / 2) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(delta_lng / 2) ** 2
    )
    return radius_km * 2 * math.asin(math.sqrt(a_term))


def build_construction_candidate_item(order, ref_date: str | None = None) -> dict:
    """시공 주문 하나를 후보 한 줄로 바꾼다."""
    item = {
        "id": order.id,
        "customer_name": get_order_display_customer_name(order),
        "address": get_order_display_address(order),
        "date": get_order_schedule_date(order, ref_date),
        "type": "시공",
    }

    db_lat = getattr(order, "lat", None)
    db_lng = getattr(order, "lng", None)
    db_geocode_status = getattr(order, "geocode_status", None)
    if db_lat and db_lng and db_geocode_status == "success":
        item["_db_lat"] = float(db_lat)
        item["_db_lng"] = float(db_lng)
    return item


def load_construction_nearby_valid_items(
    db: Session, ref_date: str, exclude_id: int | None
) -> list[dict]:
    """시공이 잡힌 주문을 날짜와 주소가 든 후보로 읽는다."""
    candidates = construction_candidates(db, ref_date, exclude_id, _AS_NEARBY_EXCLUDED_STATUSES)
    valid_items: list[dict] = []
    for order in candidates:
        order_address = get_order_display_address(order)
        if not order_address:
            continue
        if not get_order_schedule_date(order, ref_date):
            continue
        valid_items.append(build_construction_candidate_item(order, ref_date))
    return valid_items


def get_order_measurement_schedule_date(order, ref_date: str | None = None) -> str | None:
    """주문의 가장 이른 실측일. ``ref_date`` 를 주면 그날부터만 본다.

    주문의 실측일 칸에는 첫 날짜만 들어 있어 일정 줄(``order_schedule_dates``)을 읽는다. 날짜 칸이
    글자라 '미정' 같은 값도 견주면 미래로 보이므로, 날짜 꼴인 것만 쓴다.
    """
    if not order:
        return None
    schedule_dates = getattr(order, "schedule_dates", None) or []
    dates = sorted(
        value
        for value in (
            str(row.date).strip() if row.date else ""
            for row in schedule_dates
            if getattr(row, "kind", None) == "measurement"
        )
        if _ISO_DATE_RE.match(value) and (not ref_date or value >= ref_date)
    )
    return dates[0] if dates else None


def build_measurement_candidate_item(order, ref_date: str | None = None) -> dict:
    """실측 주문 하나를 후보 한 줄로 바꾼다.

    시공 후보와 같은 칸에 ``type`` · ``manager`` · ``time`` 을 더한다. 담당자 색과 배정 건수는 읽는
    쪽에서 붙인다.
    """
    structured_data = getattr(order, "structured_data", None)
    raw_manager = None
    if isinstance(structured_data, dict):
        raw_manager = (structured_data.get("parties") or {}).get("manager")
    manager = normalize_manager_name(
        raw_manager, getattr(order, "manager_name", "") or ""
    )

    item = {
        "id": order.id,
        "customer_name": get_order_display_customer_name(order),
        "address": get_order_display_address(order),
        "date": get_order_measurement_schedule_date(order, ref_date),
        "type": "실측",
        "manager": manager or "",
        "time": (getattr(order, "measurement_time", None) or "").strip(),
    }

    db_lat = getattr(order, "lat", None)
    db_lng = getattr(order, "lng", None)
    if db_lat and db_lng and getattr(order, "geocode_status", None) == "success":
        item["_db_lat"] = float(db_lat)
        item["_db_lng"] = float(db_lng)
    return item


def load_measurement_nearby_valid_items(
    db: Session, ref_date: str, exclude_id: int | None
) -> list[dict]:
    """``ref_date`` 부터 실측이 잡힌 주문을 후보로 읽는다.

    지운 주문 · 임시 저장한 주문 · 자가실측 · 지방 주문은 뺀다. 프리랜서가 담당하는 일정도 뺀다.

    Args:
        db: 세션.
        ref_date: 기준일 'YYYY-MM-DD'.
        exclude_id: 후보에서 뺄 기준 주문 번호. None 이면 빼지 않는다.
    """
    candidates = measurement_candidates(db, ref_date, exclude_id, _SELF_MEASUREMENT_STATUSES)
    valid_items: list[dict] = []
    for order in candidates:
        if not get_order_display_address(order):
            continue
        if not get_order_measurement_schedule_date(order, ref_date):
            continue
        valid_items.append(build_measurement_candidate_item(order, ref_date))
    # 프리랜서가 가는 실측에는 AS 물건을 함께 실어 보낼 수 없다.
    return drop_freelancer_items(db, valid_items)
