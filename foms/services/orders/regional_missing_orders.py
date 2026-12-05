"""지방 주문 누락 판정과 대시보드·알림이 공유하는 조회."""

from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass

from sqlalchemy import Select, exists, select, true, union
from sqlalchemy.orm import Session

from foms.services.auth.freelancer_orders import DRAFT_CREATED_EVENT
from foms.services.common.address_region import address_region
from foms.services.datetime_kst import format_datetime_kst, now_kst, to_utc_naive
from foms.services.geocode_helpers import resolve_order_site_address
from foms.services.orders.order_create import CREATED_EVENT
from foms.services.orders.order_mutation_policy import user_can_read_order
from models import Order, OrderEvent, User

# 해시만 있는 이동은 이미 연 대시보드를 다시 조회하지 않으므로 쿼리로 목록을 연다.
MISSING_ORDERS_URL = "/regional_dashboard?missing=1"
MISSING_ORDERS_EDIT_RETURN_URL = f"{MISSING_ORDERS_URL}#regional-missing-orders"
MISSING_ORDERS_RETURN_TO = "regional_missing_orders"
TARGET_REGIONS = frozenset({"경남", "경북", "대구", "울산", "부산"})
_EXCLUDED_STATES = ("DRAFT", "AS_COMPLETED", "CANCELLED", "CANCELED")
_DISTRICT = re.compile(r"[가-힣]+[시군구]\Z")
_KST = dt.timezone(dt.timedelta(hours=9))


@dataclass(frozen=True)
class MissingRegionalOrder:
    """목록에 보여 줄 주문번호·행정구역·한국시간 등록일."""

    order_id: int
    locality: str
    registered_date: str
    customer_name: str
    is_erp_order: bool


@dataclass(frozen=True)
class MissingRegionalOrders:
    """누락 목록과 등록 시각이 불확실해 보류한 건수."""

    orders: tuple[MissingRegionalOrder, ...] = ()
    unknown_registration: int = 0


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


def _locality(address: str) -> str | None:
    """대상 시·도 주소에서 시·군·구까지만 반환한다."""
    region = address_region(address)
    if region not in TARGET_REGIONS:
        return None
    _, *tokens = address.split(maxsplit=3)
    districts = []
    for token in tokens[:2]:
        if not _DISTRICT.fullmatch(token):
            break
        districts.append(token)
        if not token.endswith("시"):
            break
    return " ".join([region, *districts])


def find_missing_regional_orders(db: Session, *, now: dt.datetime | None = None) -> MissingRegionalOrders:
    """현재 시각과 세션을 받아 기간 안의 누락 목록을 반환한다. 쓰기 작업은 없다."""
    start, end = _window(now or now_kst())
    found = []
    unknown = 0
    query = missing_regional_candidates(start, end, postgres=db.get_bind().dialect.name == "postgresql")
    for row in db.execute(query):
        address = resolve_order_site_address(
            row.address, row.address_full if row.is_erp_order else None,
            row.address_main if row.is_erp_order else None,
        )
        locality = _locality(address)
        if locality is None:
            continue
        if row.registered_at is None and row.was_draft:
            unknown += 1
            continue
        registered = row.registered_at or row.created_at
        if registered is not None and start <= registered <= end:
            erp_name = (row.erp_customer_name or "").strip() if row.is_erp_order else ""
            order = MissingRegionalOrder(
                row.id, locality, format_datetime_kst(registered, "%Y-%m-%d"),
                erp_name or (row.customer_name or "").strip(), bool(row.is_erp_order),
            )
            found.append((registered, order))
    found.sort(key=lambda item: (item[0], item[1].order_id), reverse=True)
    return MissingRegionalOrders(tuple(order for _, order in found), unknown)


def visible_missing_regional_orders(db: Session, user: User | None) -> tuple[MissingRegionalOrder, ...]:
    """지방 대시보드에 접근하는 전역 주문 조회 권한자의 누락 목록을 반환한다."""
    # 지방 대시보드는 협력사·프리랜서 허용 경로가 아니다. 새 상단 줄에도 그 범위를 적용한다.
    if not user_can_read_order(user):
        return ()
    return find_missing_regional_orders(db).orders
