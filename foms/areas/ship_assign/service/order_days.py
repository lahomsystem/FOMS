"""출고에 올릴 주문을 고르고, 주문에서 시공일 · AS 방문일 · 그날 품목을 읽는다."""

from __future__ import annotations

import logging
import re
from typing import Any

from sqlalchemy import and_, func, not_, or_

from foms.services.erp_order_flags import is_erp_order_record
from foms.services.erp_template_filters import item_spec_w300_value
from foms.services.order_date_sync import _normalize_date_str
from foms.services.orders.drawing_confirm_partial import active_items, drop_cancelled
from foms.services.shipment.remake_board import remake_visit_dates, remake_visit_items
from models import Order

logger = logging.getLogger("foms.services.shipment_dashboard_helpers")
AS_SHIPMENT_STATUSES = ('AS', 'AS_RECEIVED', 'AS_COMPLETED')


def shipment_dashboard_order_scope():
    """출고 화면에 올릴 주문을 고르는 SQL 조건. 휴대폰 달력의 남은 자수도 같이 쓴다."""

    return or_(
        Order.is_erp_order == True,  # noqa: E712 — SQL 조건이라 is 를 쓸 수 없다
        Order.status.in_(AS_SHIPMENT_STATUSES),
        and_(
            Order.is_erp_order == False,  # noqa: E712 — SQL 조건이라 is 를 쓸 수 없다
            Order.scheduled_date != None,  # noqa: E711 — SQL 조건이라 is 를 쓸 수 없다
            Order.scheduled_date != '',
        ),
    )


def shipment_as_visit_condition(kind_column, order_entity=None):
    """출고 스케줄에 AS 줄로 뜨는 일정 조건(SQL) — 출고 표 · 폰 · 지도 · 협력사 출고 탭 · 홈 달력 AS 수가 같이 쓴다.

    AS 상태 주문의 ``as_visit`` 일정이되, AS 탭 "영업/택배" 전달 건(``structured_data.shipment.sales_delivery``)은
    뺀다 — 영업팀이 고객에게 직접 전달하는 건이라 시공팀 출고 스케줄에 올라오면 안 된다.
    참 값 판정은 AS 탭 분류(``as_dashboard_helpers._sales_delivery_true_filter``)와 같은 true/1/yes 집합이다.

    Args:
        kind_column: 조인한 ``OrderScheduleDate.kind`` 칼럼.
        order_entity: 주문 테이블(별칭을 쓸 때). 없으면 ``Order``.

    Returns:
        SQLAlchemy 불리언 조건.
    """

    order = order_entity if order_entity is not None else Order
    sales_delivery = func.lower(
        func.coalesce(order.structured_data[('shipment', 'sales_delivery')].as_string(), 'false')
    )
    return and_(
        order.status.in_(AS_SHIPMENT_STATUSES),
        kind_column == 'as_visit',
        not_(sales_delivery.in_(SALES_DELIVERY_TRUE_VALUES)),
    )


#: 영업/택배 전달 참 값 — AS 탭 분류(``as_dashboard_helpers._sales_delivery_true_filter``)와 같은 집합.
SALES_DELIVERY_TRUE_VALUES = ('true', '1', 'yes')


def is_sales_delivery_order(order) -> bool:
    """AS 탭 "영업/택배" 전달 건인가(``structured_data.shipment.sales_delivery``) — :func:`shipment_as_visit_condition` 의 파이썬 짝."""
    return is_sales_delivery_sd(getattr(order, 'structured_data', None))


def is_sales_delivery_sd(sd) -> bool:
    """:func:`is_sales_delivery_order` 의 ``structured_data`` 판 — 시공비 정산이 영업 전달 AS 를 뺄 때 쓴다."""
    shipment = (sd.get('shipment') if isinstance(sd, dict) else None) or {}
    value = shipment.get('sales_delivery') if isinstance(shipment, dict) else None
    return str(value).strip().lower() in SALES_DELIVERY_TRUE_VALUES if value is not None else False


_ISO_DATE_RE = re.compile(r'^\d{4}-\d{2}-\d{2}$')


def _normalize_worker_name(name):
    return str(name or '').strip().lower()


def _get_order_construction_date(order):
    """주문의 시공일을 정한다."""
    date_value = None
    if order.is_erp_order and order.structured_data:
        sd = order.structured_data
        cons = (sd.get('schedule') or {}).get('construction') or {}
        cons_date = cons.get('date')
        if cons_date:
            date_value = str(cons_date)

    # 주문 문서에 날짜가 없으면 주문 칸의 날짜를 쓴다.
    if not date_value and order.scheduled_date:
        date_value = str(order.scheduled_date)
    return date_value


def is_as_order(order):
    return getattr(order, 'status', None) in AS_SHIPMENT_STATUSES


def extract_as_visit_dates(order):
    dates = set()
    if getattr(order, 'schedule_dates', None) is not None:
        for d in order.schedule_dates:
            if d.kind == 'as_visit' and d.date:
                dates.add(str(d.date))
        if dates:
            return dates

    structured_data = getattr(order, 'structured_data', None)
    if isinstance(structured_data, dict):
        schedule = structured_data.get('schedule')
        as_visit = schedule.get('as_visit') if isinstance(schedule, dict) else None
        visit = (as_visit.get('date') if isinstance(as_visit, dict) else None) or ''
        for d in str(visit).split(','):
            if d.strip():
                dates.add(d.strip())
    return dates


def extract_dashboard_target_dates(order):

    if is_as_order(order):
        dates = extract_as_visit_dates(order)
        dates.update(extract_all_construction_dates(order))
        return dates | remake_visit_dates(order)
    return extract_all_construction_dates(order) | remake_visit_dates(order)


def extract_all_construction_dates(order):
    """대표 시공일과 품목마다 적힌 시공일을 모두 모은다. 일정 줄이 있으면 그것만, 없으면 주문 칸을 읽는다."""
    if getattr(order, 'schedule_dates', None) is not None:
        return {d.date for d in order.schedule_dates if d.kind == 'construction' and d.date}
    dates = _comma_parts(_get_order_construction_date(order))
    if is_erp_order_record(order) and getattr(order, 'structured_data', None):
        sd = order.structured_data if isinstance(order.structured_data, dict) else {}
        for it in active_items(sd):
            dates |= _comma_parts(it.get('construction_date'))
    return dates


def _comma_parts(raw: Any) -> set[str]:
    """콤마로 이어 적은 날짜 글을 적힌 그대로 나눈다. 빈 값이면 빈 집합."""
    return {part.strip() for part in str(raw or '').split(',') if part.strip()}


def _split_date_set(raw: Any) -> set[str]:
    """콤마로 이어 적은 날짜 글을 ``YYYY-MM-DD`` 집합으로 바꾼다. 빈 값이면 빈 집합이다."""
    dates: set[str] = set()
    for part in str(raw or '').split(','):
        part = part.strip()
        if not part:
            continue
        nd = str(_normalize_date_str(part))
        if not _ISO_DATE_RE.match(nd):
            # 날짜 글이 잘못 적혔으면 로그로 알리고, 견주기는 글자 그대로 한다.
            logger.debug("shipment item date: malformed construction date %r", part)
        dates.add(nd)
    return dates


def visible_items_for_dates(
    order: Any,
    target_date: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
) -> list[dict]:
    """고른 날(또는 기간)에 나가는 품목만 준다.

    품목에 날짜가 없으면 주문의 대표 시공일을 따른다. 날짜를 안 넘겼거나 맞는 품목이 없으면 전 품목을
    준다. 그래야 제품 칸이 비지 않는다.

    Args:
        order: 주문.
        target_date: 고른 날(``YYYY-MM-DD``).
        date_from: 기간의 첫날. ``date_to`` 와 함께 넘겨야 한다.
        date_to: 기간의 끝날.
    """
    sd = order.structured_data if isinstance(getattr(order, 'structured_data', None), dict) else {}
    items = drop_cancelled(sd.get('items') or [])  # 취소 품목은 출고 대상 아님
    use_range = bool(date_from and date_to)
    if not items or not (target_date or use_range):
        return list(items)

    td = str(_normalize_date_str(target_date)) if target_date else None
    df = str(_normalize_date_str(date_from)) if use_range else None
    dt = str(_normalize_date_str(date_to)) if use_range else None
    order_dates = _split_date_set(_get_order_construction_date(order))

    visible: list[dict] = []
    for it in items:
        if not isinstance(it, dict):
            continue
        item_dates = _split_date_set(it.get('construction_date')) or order_dates
        if td is not None:
            match = td in item_dates
        else:
            match = any(df <= d <= dt for d in item_dates)
        if match:
            visible.append(it)
    # 그날이 열린 재시공의 재방문 날이면 그 줄은 다시 만들 장만(나눠 시공 줄의 '그날 몫만'과 같은 길 — 쿼리 0).
    remade = remake_visit_items(sd, items, sd.get('items'), (td,) if td is not None else (df, dt))
    if remade:
        keep = {id(it) for it in visible} | {id(it) for it in remade}
        visible = [it for it in items if id(it) in keep] if visible else remade
    return visible or list(items)


def order_spec_units(
    order: Any,
    target_date: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
) -> float:
    """고른 날에 나가는 품목의 자수 합(폭 ÷ 300). 날짜를 안 넘기면 전 품목의 합이다."""
    if not order.is_erp_order or not order.structured_data:
        return 0.0
    total = 0.0
    for it in visible_items_for_dates(order, target_date, date_from, date_to):
        if isinstance(it, dict):
            total += item_spec_w300_value(it)
    return total


def visible_spec_units(order: Any) -> float:
    """주문에 미리 붙여 둔 ``shipment_visible_items`` 의 자수 합. 안 붙어 있으면 전 품목이다.

    날짜를 다시 따지지 않으므로 화면에 보이는 품목과 합계가 어긋나지 않는다.
    """
    if not order.is_erp_order or not order.structured_data:
        return 0.0
    items = getattr(order, 'shipment_visible_items', None)
    if items is None:
        items = drop_cancelled((order.structured_data or {}).get('items') or [])
    return sum(item_spec_w300_value(it) for it in items if isinstance(it, dict))
