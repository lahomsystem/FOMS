"""지방인데 주문판에 안 올라온 주문을 DB 에서 찾는다."""

from __future__ import annotations

import datetime as dt
import re

from sqlalchemy import Select, exists, select, true, union

from foms.services.auth.freelancer_orders import DRAFT_CREATED_EVENT
from foms.services.datetime_kst import to_utc_naive
from foms.services.orders.order_create import CREATED_EVENT
from models import Order, OrderEvent

TARGET_REGIONS = frozenset({"경남", "경북", "대구", "울산", "부산"})
_EXCLUDED_STATES = ("DRAFT", "AS_COMPLETED", "CANCELLED", "CANCELED")
_DISTRICT = re.compile(r"[가-힣]+[시군구]\Z")
_KST = dt.timezone(dt.timedelta(hours=9))


def _window(now: dt.datetime) -> tuple[dt.datetime, dt.datetime]:
    """기준 시각을 받아 20일 전 KST 자정과 현재의 UTC-naive 구간을 반환한다."""
    now_kst_value = now.astimezone(_KST)
    first_day = now_kst_value.date() - dt.timedelta(days=20)
    first_at = dt.datetime.combine(first_day, dt.time.min, _KST)
    return to_utc_naive(first_at), to_utc_naive(now_kst_value)


def missing_regional_candidates(start: dt.datetime, end: dt.datetime, *, postgres: bool = False) -> Select:
    """UTC 등록 범위로 후보 SQL을 만든다. 두 날짜 인덱스에서 후보 ID를 얻는다."""
    recent_events = select(OrderEvent.order_id).where(
        OrderEvent.created_at.between(start, end), OrderEvent.event_type == CREATED_EVENT,
    )
    recent_orders = select(Order.id).where(
        Order.created_at.between(start, end),
        Order.is_regional.is_not(True), Order.deleted_at.is_(None),
    )
    candidates = union(recent_events, recent_orders).subquery()
    first_event = (
        select(OrderEvent.created_at)
        .where(OrderEvent.order_id == Order.id, OrderEvent.event_type == CREATED_EVENT)
        .order_by(OrderEvent.created_at).limit(1).correlate(Order).scalar_subquery()
    )
    was_draft = exists().where(
        OrderEvent.order_id == Order.id, OrderEvent.event_type == DRAFT_CREATED_EVENT,
    ).correlate(Order)
    site = Order.structured_data["site"]
    by_id = (
        select(
            Order.id, Order.created_at, Order.address, Order.is_erp_order,
            Order.customer_name,
            Order.structured_data["parties"]["customer"]["name"].as_string().label("erp_customer_name"),
            site["address_full"].as_string().label("address_full"),
            site["address_main"].as_string().label("address_main"),
            first_event.label("registered_at"), was_draft.label("was_draft"),
        )
        .where(
            Order.id == candidates.c.order_id, Order.active_filter(),
            Order.is_regional.is_not(True), Order.status.not_in(_EXCLUDED_STATES),
        )
    )
    if postgres:
        # Keep the ordered-ID probes bounded by the two recent indexes. A flat join can
        # hash the candidate list and scan all historical orders despite the date index.
        matched = by_id.correlate(candidates).limit(1).lateral()
        return select(*matched.c).select_from(candidates.join(matched, true()))
    return by_id
