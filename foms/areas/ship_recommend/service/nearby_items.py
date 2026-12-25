"""가까운 일정 후보가 될 시공 · 실측 주문을 고른다."""

from __future__ import annotations

import logging
import math
import re

from sqlalchemy import and_, func, or_
from sqlalchemy.orm import Session, load_only, selectinload

from foms.services.erp_display import normalize_manager_name
from foms.services.erp_order_flags import is_erp_order_record
from foms.services.geocode_helpers import get_order_display_address
from foms.services.orders.sales_delivery_staff import drop_freelancer_items
from models import Order, OrderScheduleDate

SEARCH_RADII_KM = [1.0, 3.0, 5.0, 10.0, 15.0, 20.0, 25.0, 30.0]
NEARBY_MAX_RESULTS = 5
GEOCODE_WORKERS = 10
_AS_NEARBY_EXCLUDED_STATUSES = ("AS_RECEIVED", "AS_COMPLETED", "DELETED")
_SELF_MEASUREMENT_STATUSES = ("SELF_MEASUREMENT", "SELF_MEASURED")
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_LOGGER = logging.getLogger(__name__)


def get_order_schedule_date(order, ref_date: str | None = None):
    """Return the earliest valid construction date for nearby-order ranking."""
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
    """Return the canonical nearby-order customer name."""
    if not order:
        return ""
    structured_data = getattr(order, "structured_data", None)
    if isinstance(structured_data, dict):
        name = ((structured_data.get("parties") or {}).get("customer") or {}).get("name")
        if name and str(name).strip():
            return str(name).strip()
    return (getattr(order, "customer_name", None) or "").strip()


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Return the straight-line distance between two coordinates in kilometers."""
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
    """Convert an order ORM object into the nearby-order payload candidate."""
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
    """Load construction-schedule orders and return display items with dates/addresses."""
    query = (
        db.query(Order)
        .options(
            load_only(
                Order.id,
                Order.address,
                Order.status,
                Order.shipping_scheduled_date,
                Order.scheduled_date,
                Order.is_erp_order,
                Order.structured_data,
                Order.customer_name,
                Order.lat,
                Order.lng,
                Order.geocode_status,
            ),
            selectinload(Order.schedule_dates),
        )
        .outerjoin(
            OrderScheduleDate,
            and_(
                Order.id == OrderScheduleDate.order_id,
                OrderScheduleDate.kind == "construction",
            ),
        )
        .filter(
            Order.active_filter(),
            ~Order.status.in_(_AS_NEARBY_EXCLUDED_STATUSES),
            or_(
                Order.scheduled_date >= ref_date,
                and_(
                    OrderScheduleDate.id.isnot(None),
                    OrderScheduleDate.date >= ref_date,
                ),
                and_(
                    Order.is_erp_order.is_(True),
                    func.jsonb_extract_path_text(
                        Order.structured_data, "schedule", "construction", "date"
                    )
                    >= ref_date,
                ),
            ),
        )
        .distinct()
    )

    if exclude_id:
        query = query.filter(Order.id != exclude_id)

    candidates = query.order_by(Order.id.desc()).limit(2500).all()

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
    """Return the earliest measurement date (>= ``ref_date``) for nearby ranking.

    실측 일정 SSOT 는 ``order_schedule_dates`` 의 ``kind='measurement'`` 행이다
    (싱크 컬럼은 복수 일정 중 첫 날짜만 담으므로 신뢰하지 않는다). ``date`` 는 varchar 라
    '미정' 같은 비-ISO 오염값이 문자열 비교에서 미래일처럼 걸린다 — ISO 모양만 통과시킨다.

    Args:
        order: ``Order`` ORM 객체(``schedule_dates`` 가 이미 로드돼 있어야 한다).
        ref_date: 'YYYY-MM-DD' 기준일. 주면 그 날짜 이상만 유효로 본다.

    Returns:
        'YYYY-MM-DD' 문자열 또는 None.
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
    """Convert an order ORM object into a measurement nearby candidate item.

    시공 item 과 같은 키에 ``type``/``manager``/``time`` 을 더한다. 담당자 색·
    배정 건수는 이 계층의 책임이 아니다(읽기 모델에서 붙인다).

    Args:
        order: ``Order`` ORM 객체.
        ref_date: 'YYYY-MM-DD' 기준일.

    Returns:
        nearby payload candidate dict.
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
    """Load measurement-schedule orders and return nearby candidate items.

    후보 = ``OrderScheduleDate.kind='measurement'`` 이고 date >= ``ref_date``.
    제외 = soft-delete·ERP 초안(``active_filter``) / 자가실측(``is_self_measurement`` 또는 status
    SELF_MEASUREMENT·SELF_MEASURED) / 지방(``is_regional``) / 담당이 켜진 프리랜서인 일정.
    예산은 시공 로더와 같다: ``load_only`` + ``selectinload`` + DB 캡 2500.

    Args:
        db: SQLAlchemy 세션.
        ref_date: 'YYYY-MM-DD' 기준일.
        exclude_id: 기준 주문 id(후보에서 제외). None 이면 제외 없음.

    Returns:
        nearby candidate item 리스트.
    """
    query = (
        db.query(Order)
        .options(
            load_only(
                Order.id,
                Order.address,
                Order.status,
                Order.measurement_time,
                Order.manager_name,
                Order.is_erp_order,
                Order.is_regional,
                Order.is_self_measurement,
                Order.structured_data,
                Order.customer_name,
                Order.lat,
                Order.lng,
                Order.geocode_status,
            ),
            selectinload(Order.schedule_dates),
        )
        .join(
            OrderScheduleDate,
            and_(
                Order.id == OrderScheduleDate.order_id,
                OrderScheduleDate.kind == "measurement",
                OrderScheduleDate.date >= ref_date,
            ),
        )
        .filter(
            Order.active_filter(),
            ~Order.status.in_(_SELF_MEASUREMENT_STATUSES),
            Order.is_self_measurement.isnot(True),
            Order.is_regional.isnot(True),
        )
        .distinct()
    )

    if exclude_id:
        query = query.filter(Order.id != exclude_id)

    candidates = query.order_by(Order.id.desc()).limit(2500).all()

    valid_items: list[dict] = []
    for order in candidates:
        if not get_order_display_address(order):
            continue
        if not get_order_measurement_schedule_date(order, ref_date):
            continue
        valid_items.append(build_measurement_candidate_item(order, ref_date))
    # 담당이 켜진 프리랜서인 실측 일정은 AS 전달 건을 태울 후보가 아니다(AS 탭 [실측에 태우기]).
    return drop_freelancer_items(db, valid_items)
