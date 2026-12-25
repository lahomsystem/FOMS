"""출고 바뀜 알림에 담을 글과, 누르면 열 주소."""

from __future__ import annotations

import logging
import re
from typing import Any, Optional

from foms.services.erp_display import _normalize_date_to_yyyymmdd
from foms.services.notifications.date_change import date_change_fields
from foms.services.notifications.facts import safe_facts
from foms.services.orders.drawing_confirm_partial import active_items
from foms.services.shipment_change_alerts import _chip_customer_name
from models import Order

logger = logging.getLogger("foms.services.notifications.shipment_change")

#: 본문 canonical 포맷. merge 시 최초 ``from`` 을 되읽는 유일한 근거이므로 함께 유지한다.
_MESSAGE_TEMPLATE = "주문 #{order_id} — 시공일 {from_md} → {to_md}"
_MESSAGE_RE = re.compile(r"^주문 #\d+ — 시공일 (?P<from_md>.+?) → (?P<to_md>.+)$")


# --------------------------------------------------------------------------- #
# 본문 조립
# --------------------------------------------------------------------------- #
def _customer_name(order: Order) -> str:
    """제목에 쓸 고객명(flat 컬럼 → ``structured_data`` 폴백). 없으면 ``'-'``.

    Args:
        order: 대상 주문.

    Returns:
        고객명 문자열(항상 비어 있지 않다).
    """
    return _chip_customer_name(order) or "-"


def _format_message(order_id: int, from_md: str, to_md: str) -> str:
    """본문 canonical 1줄(``주문 #12 — 시공일 8/5 → 8/12``).

    Args:
        order_id: 주문 id.
        from_md: 이전 시공일 표기(``M/D``, 다중값 가능).
        to_md: 이후 시공일 표기.

    Returns:
        알림 본문 문자열.
    """
    return _MESSAGE_TEMPLATE.format(order_id=int(order_id), from_md=from_md, to_md=to_md)


def _shipment_facts(
    from_dates: Any,
    to_dates: Any,
    previous: Optional[dict] = None,
    item_move: Optional[tuple[Optional[str], Optional[str]]] = None,
) -> Optional[dict]:
    """``shipment_date_changed`` 사실 칸(:func:`date_change_fields`). 옮김을 합칠 때는 처음 ``date_from`` 을 지킨다."""
    old = previous if isinstance(previous, dict) else {}
    fields = date_change_fields(from_dates, to_dates, item_move)
    if "date_to" in fields and old.get("date_from") and "date_to" in old:
        fields["date_from"] = old["date_from"]
    return safe_facts("shipment_date_changed", **fields)


def _original_from(previous_message: Optional[str], fallback_from_md: str) -> str:
    """merge 대상 본문에서 **최초 ``from``** 을 되읽는다.

    Args:
        previous_message: 기존 알림 본문(손상·구형이어도 예외를 던지지 않는다).
        fallback_from_md: 파싱 실패 시 사용할 이번 변경의 ``from``.

    Returns:
        보존할 ``from`` 표기.
    """
    match = _MESSAGE_RE.match((previous_message or "").strip())
    if match is None:
        logger.debug("[SHIPMENT_BELL] 이전 본문 파싱 실패 — 이번 from 사용: %r", previous_message)
        return fallback_from_md
    return match.group("from_md")


# --------------------------------------------------------------------------- #
# 딥링크 (모델에 링크 컬럼이 없어 읽는 시점 파생)
# --------------------------------------------------------------------------- #
def _current_construction_date(order_structured_data: Any) -> str:
    """주문의 현재 시공일 1개를 ``YYYY-MM-DD`` 로 뽑는다(못 읽으면 빈 문자열).

    ``schedule.construction.date`` 를 우선하고, 비어 있으면 품목별 ``construction_date`` 를
    순서대로 훑는다(출고 대시보드가 실제로 날짜 필터에 쓰는 두 표현형).

    Args:
        order_structured_data: 주문 ``structured_data``(dict 가 아니어도 죽지 않는다).

    Returns:
        정규화된 날짜 문자열 또는 빈 문자열.
    """
    sd = order_structured_data if isinstance(order_structured_data, dict) else {}
    schedule = sd.get("schedule") if isinstance(sd.get("schedule"), dict) else {}
    construction = schedule.get("construction") if isinstance(schedule.get("construction"), dict) else {}
    candidates = [construction.get("date")]
    for item in active_items(sd):  # 취소 품목 시공일은 후보에서 뺀다
        candidates.append(item.get("construction_date"))
    for raw in candidates:
        for token in str(raw or "").split(","):
            normalized = _normalize_date_to_yyyymmdd(token.strip())
            if normalized:
                return str(normalized)
    return ""


def shipment_change_deep_link(order_structured_data: Any) -> str:
    """벨 항목 → **옮겨간 시공일의 출고 대시보드** same-origin 딥링크.

    ``Notification`` 모델에는 링크/날짜 컬럼이 **없다**. 그래서 링크는 목록 API 가 이미 로드하는 주문 ``structured_data`` 에서
    **읽는 시점에** 파생한다. 변경 직후의 현재 시공일이 곧 "옮겨간 날짜"다. 날짜를 못 읽으면
    날짜 없는 대시보드로 보낸다(오늘 기준으로 열린다).

    Args:
        order_structured_data: 알림이 가리키는 주문의 ``structured_data``.

    Returns:
        ``/erp/shipment?date=YYYY-MM-DD`` 또는 ``/erp/shipment``.
    """
    date = _current_construction_date(order_structured_data)
    return f"/erp/shipment?date={date}" if date else "/erp/shipment"
