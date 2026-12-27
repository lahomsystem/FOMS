"""지방인데 주문판에 안 올라온 주문을 사람이 볼 줄로 만든다."""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass

from sqlalchemy.orm import Session

from foms.areas.regional.queries.missing import TARGET_REGIONS, DISTRICT_NAME, recent_window, missing_regional_candidates
from foms.services.common.address_region import address_region
from foms.services.datetime_kst import format_datetime_kst, now_kst
from foms.services.geocode_helpers import resolve_order_site_address
from foms.services.orders.order_mutation_policy import user_can_read_order
from models import User

# 해시만 있는 이동은 이미 연 대시보드를 다시 조회하지 않으므로 쿼리로 목록을 연다.
MISSING_ORDERS_URL = "/regional_dashboard?missing=1"
MISSING_ORDERS_EDIT_RETURN_URL = f"{MISSING_ORDERS_URL}#regional-missing-orders"
MISSING_ORDERS_RETURN_TO = "regional_missing_orders"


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


def _locality(address: str) -> str | None:
    """대상 시·도 주소에서 시·군·구까지만 반환한다."""
    region = address_region(address)
    if region not in TARGET_REGIONS:
        return None
    _, *tokens = address.split(maxsplit=3)
    districts = []
    for token in tokens[:2]:
        if not DISTRICT_NAME.fullmatch(token):
            break
        districts.append(token)
        if not token.endswith("시"):
            break
    return " ".join([region, *districts])


def find_missing_regional_orders(db: Session, *, now: dt.datetime | None = None) -> MissingRegionalOrders:
    """현재 시각과 세션을 받아 기간 안의 누락 목록을 반환한다. 쓰기 작업은 없다."""
    start, end = recent_window(now or now_kst())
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
