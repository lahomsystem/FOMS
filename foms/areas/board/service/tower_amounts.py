"""달력 한 칸에 보일 시공 금액을 셈한다."""

from __future__ import annotations

from typing import Any, Iterable

from foms.areas.board.queries.tower import _construction_dates_of
from foms.services.erp_display import _ensure_dict, erp_shipping_price_from_structured
from foms.services.partners.schedule_request import pending_request_rows
from foms.services.settlement_source import ARRAY_ITEMS, fetch_settlement_rows
from models import Order, OrderScheduleDate


def split_price_by_day(price: int, dates: list[str], date_str: str) -> int:
    """출고가를 시공일 수로 나눈 그날 몫(원). 나머지 원은 첫 시공일에 — 날짜별 몫을 더하면 출고가와 같다.

    사용자 결정(2026-10-15): 시공일이 여러 날이면 날짜 칸에는 그날 몫만 싣는다(1,000만 · 이틀 = 500만씩).
    달력 위 이달 합계는 이 몫의 합이 아니다. 발주 PUSH 주문의 출고가를 주문당 한 번 더한다.
    """
    n = len(dates)
    if price <= 0 or n <= 1:
        return price
    share, rest = divmod(price, n)
    return share + (rest if date_str == dates[0] else 0)


def _construction_amounts(base: Any, date_strs: list[str]) -> tuple[dict[str, int], int]:
    """날짜별 시공 출고가 합과 기간 합계(:func:`_construction_amount_parts` 의 앞 두 값)."""
    by_date, total, _pushed_by, _drawing_total = _construction_amount_parts(base, date_strs)
    return by_date, total


def _push_done(sd: Any, key: str) -> bool:
    """채널톡 PUSH 이력이 성공 전송인지."""
    push = _ensure_dict(sd).get(key)
    return isinstance(push, dict) and bool(push.get("pushed"))


def construction_amount_basis(sd: Any) -> str | None:
    """달력 칸 출고가에 이 주문을 넣는 기준.

    발주 PUSH 가 있으면 발주(영발을 먼저 보내고 나중에 발주를 보낸 주문도 발주 한 번).
    영발만 있으면 영발. 둘 다 없으면 None. 시공일은 호출부가 건다.

    Args:
        sd: 주문 structured_data.

    Returns:
        ``"drawing"`` | ``"measurement"`` | None.
    """
    if _push_done(sd, "channeltalk_push_drawing"):
        return "drawing"
    if _push_done(sd, "channeltalk_push"):
        return "measurement"
    return None


def _record_construction_price(
    sd: Any,
    price_of: dict[int, int],
    pushed_ids: set[int],
    drawing_ids: set[int],
    order_id: int,
) -> None:
    """주문 출고가와 칸·이달 합계 대상을 한 번만 기록한다."""
    if order_id in price_of:
        return
    price_of[order_id] = erp_shipping_price_from_structured(_ensure_dict(sd)) or 0
    if construction_amount_basis(sd):
        pushed_ids.add(order_id)
    if _push_done(sd, "channeltalk_push_drawing"):
        drawing_ids.add(order_id)


#: 달력 금액이 읽는 칸만 남긴 얇은 문서의 나무(정산 얇은 문서와 같은 규칙).
#: 읽는 곳: 품목합 · 품목 단가 폴백(`erp_payment_amount_from_structured` — totals · items[].price),
#: 자유 입력 · 할인(`estimate_service._extract_free_input_amount` · `_extract_discount_amount` — totals · payment · payments),
#: 발주 · 영발 보냄 표시(`_push_done`). 이 목록을 줄이면 금액이 조용히 달라진다 — 추적 시험이 지킨다
#: (`tests/domains/test_tower_price_projection.py`).
TOWER_PRICE_SD_SPEC: dict[str, Any] = {
    "items": {ARRAY_ITEMS: {"price": None}},
    "totals": None,
    "payment": None,
    "payments": None,
    "channeltalk_push": {"pushed": None},
    "channeltalk_push_drawing": {"pushed": None},
}


def _thin_price_documents(base: Any, order_ids: Iterable[int]) -> dict[int, Any]:
    """주문 번호별 금액 계산용 얇은 문서(:data:`TOWER_PRICE_SD_SPEC`) — 한 번에 읽는다.

    볼 수 있는 주문 범위는 호출부가 ``base`` 로 이미 걸렀다. 여기서는 번호만 받아 읽는다.
    """
    ids = sorted({int(i) for i in order_ids})
    if not ids:
        return {}
    rows = fetch_settlement_rows(base.session, (Order.id,), (Order.id.in_(ids),),
                                 spec=TOWER_PRICE_SD_SPEC)
    return {int(row.id): row.structured_data for row in rows}


def _construction_amount_parts(
    base: Any, date_strs: list[str],
) -> tuple[dict[str, int], int, dict[str, int], int]:
    """날짜별 시공 출고가, 기간 합계, 달력 칸 합, 이달 발주 출고가 합.

    출고가는 정산 '예상 매출'·모바일 상세와 같은 식(`erp_shipping_price_from_structured`).
    산출 불가(None) 주문은 금액에서만 빠진다. 시공일이 여러 날인 주문은 출고가를 시공일 수로 나눠
    날짜마다 몫만 싣는다(:func:`split_price_by_day`) — 앞의 기간 합계는 날짜 칸 합(중복 없음).
    확정 대기 협력사 희망 시공일은 그 하루에 출고가 전부를 싣는다(사용자 결정 2026-10-29 — 건수와 같이 우리 시공).

    달력 칸: 영발 또는 발주 PUSH. 둘 다면 발주 한 번. 희망 시공일은 뺀다.
    이달 합계: 발주 PUSH 이고 시공일이 이 기간에 있는 주문의 출고가. 주문당 한 번(칸 금액과 다름).

    읽기: (날짜, 주문 번호) 짝만 먼저 읽고, 그 주문들의 얇은 문서를 한 번에 읽는다(주문 수와
    상관없이 쿼리 수가 일정). 짝이 없으면 DB 연결을 건드리지 않고 돌아간다.

    Returns:
        ({날짜: 원}, 기간 합계 원, {날짜: 칸 출고가 원}, 이달 발주 출고가 원).
    """
    if not date_strs:
        return {}, 0, {}, 0
    pairs = (
        base.join(OrderScheduleDate, OrderScheduleDate.order_id == Order.id)
        .filter(OrderScheduleDate.kind == 'construction', OrderScheduleDate.date.in_(date_strs))
        .with_entities(OrderScheduleDate.date, Order.id)
        .all()
    )
    seen: set[tuple[str, int]] = {(str(date_str), int(order_id)) for date_str, order_id in pairs}
    docs = _thin_price_documents(base, {order_id for _date, order_id in seen}) if seen else {}
    price_of: dict[int, int] = {}
    pushed_ids: set[int] = set()
    drawing_ids: set[int] = set()
    by_date: dict[str, int] = {}
    for _date_str, order_id in seen:
        _record_construction_price(docs.get(order_id), price_of, pushed_ids, drawing_ids, order_id)
    dates_of = _construction_dates_of(base, price_of)
    pushed_by: dict[str, int] = {}
    for date_str, order_id in seen:
        share = split_price_by_day(price_of[order_id], dates_of.get(order_id, [date_str]), date_str)
        by_date[date_str] = by_date.get(date_str, 0) + share
        if order_id in pushed_ids:
            pushed_by[date_str] = pushed_by.get(date_str, 0) + share
    for _order_id, date_str, sd in pending_request_rows(base, date_strs):
        by_date[date_str] = by_date.get(date_str, 0) + (erp_shipping_price_from_structured(_ensure_dict(sd)) or 0)
    drawing_total = sum(price_of[order_id] for order_id in drawing_ids)
    return by_date, sum(by_date.values()), pushed_by, drawing_total
