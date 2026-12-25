"""시공일이 바뀐 주문과 아직 확인하지 않은 변경을 읽는다."""

from __future__ import annotations

import datetime
import logging
from typing import Any

from foms.areas.ship_assign.queries.change_events import events_of_orders
from foms.services.erp_display import _ensure_dict, _normalize_date_to_yyyymmdd
from models import Order, OrderEvent

logger = logging.getLogger("foms.services.shipment_change_alerts")

__all__ = [
    "SHIPMENT_ACK_EVENT",
    "SHIPMENT_CHANGE_EVENT",
    "SHIPMENT_RELEVANT_EVENT_TYPES",
    "build_shipment_change_banner",
    "collect_shipment_change_alerts",
    "compute_shipment_ack_window",
]

#: 출고에서 확인했다는 기록의 이름. 생산의 ``PRODUCTION_CHANGE_ACK`` 과 따로 센다.
SHIPMENT_ACK_EVENT = "SHIPMENT_CHANGE_ACK"

#: 시공일이 바뀌었다는 기록의 이름. 생산 화면도 같은 기록을 읽는다.
SHIPMENT_CHANGE_EVENT = "CONSTRUCTION_DATE_CHANGED"

#: 한 번에 읽는 기록의 종류.
SHIPMENT_RELEVANT_EVENT_TYPES: tuple[str, str] = (SHIPMENT_ACK_EVENT, SHIPMENT_CHANGE_EVENT)

#: 배너에 이름을 보일 주문 수. 넘는 것은 ``overflow`` 로 센다. AS 배너와 같은 값이다.
BANNER_CHIP_LIMIT = 5

#: 시공일이 여럿일 때 그대로 적을 수. 나머지는 ``외 N`` 으로 적는다.
_MULTI_DATE_DISPLAY_CAP = 3

#: 날짜를 하나도 못 읽었을 때 보일 글.
_UNKNOWN_DATE = "미정"


def _split_date_tokens(value: Any) -> list[str]:
    """기록에 적힌 날짜를 하나씩 나눈다. 콤마로 이은 글 · 목록 · 값 하나를 모두 받고, 없으면 빈 목록이다."""
    if value is None:
        return []
    if isinstance(value, (list, tuple, set)):
        raw_tokens = [str(v) for v in value]
    else:
        raw_tokens = str(value).split(",")
    return [tok.strip() for tok in raw_tokens if str(tok).strip()]


def _token_to_md(token: str) -> str | None:
    """날짜 하나를 ``7/20`` 꼴로 바꾼다. 못 읽으면 None 이다.

    오래된 기록에는 빗금으로 나눈 날짜가 있어, 나눈 글자만 바꿔 한 번 더 읽는다.
    """
    normalized = _normalize_date_to_yyyymmdd(token)
    if not normalized:
        normalized = _normalize_date_to_yyyymmdd(token.replace("/", "-").replace(".", "-"))
    if not normalized:
        return None
    try:
        parsed = datetime.datetime.strptime(normalized, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None
    return f"{parsed.month}/{parsed.day}"


def _is_initial_date_assignment(from_value: Any) -> bool:
    """시공일을 처음 정한 기록인가. 처음 정한 것은 바뀐 것으로 알리지 않는다.

    앞 날짜가 비었거나 못 읽으면 처음으로 본다. 잡힌 날짜를 지운 기록은 앞 날짜가 읽히므로 바뀐 것이다.
    """
    return _dates_to_md(from_value) == _UNKNOWN_DATE


def _dates_to_md(value: Any) -> str:
    """시공일 여럿을 ``"7/20, 7/22, 7/25 외 1"`` 처럼 적는다. 하나도 못 읽으면 ``"미정"`` 이다.

    모양이 틀린 값을 받아도 오류를 내지 않는다.
    """
    labels: list[str] = []
    for token in _split_date_tokens(value):
        md = _token_to_md(token)
        if md is None:
            logger.debug("[SHIPMENT_ALERT] 시공일 토큰 파싱 실패(건너뜀): %r", token)
            continue
        labels.append(md)
    if not labels:
        return _UNKNOWN_DATE
    if len(labels) <= _MULTI_DATE_DISPLAY_CAP:
        return ", ".join(labels)
    head = ", ".join(labels[:_MULTI_DATE_DISPLAY_CAP])
    return f"{head} 외 {len(labels) - _MULTI_DATE_DISPLAY_CAP}"


def _build_change_item(payload: Any) -> dict[str, str] | None:
    """시공일이 바뀐 기록을 화면에 보일 한 줄로 바꾼다.

    Returns:
        ``{"kind", "label", "from_md", "to_md", "detail"}``. 처음 정한 기록이거나 앞 날짜를 못 읽으면 None 이다.
    """
    if payload is not None and not isinstance(payload, dict):
        logger.debug("[SHIPMENT_ALERT] dict 아닌 payload 무시: %s", type(payload).__name__)
    data = payload if isinstance(payload, dict) else {}
    from_raw = data.get("from")
    if _is_initial_date_assignment(from_raw):
        logger.debug("[SHIPMENT_ALERT] 최초 시공일 지정(또는 날짜 없음) 제외: %r", data)
        return None
    from_md = _dates_to_md(from_raw)
    to_md = _dates_to_md(data.get("to"))
    return {
        "kind": "construction_date",
        "label": "시공일 변경",
        "from_md": from_md,
        "to_md": to_md,
        # 생산과 함께 쓰는 템플릿이 이 글을 그대로 보인다.
        "detail": f"{from_md} → {to_md}",
    }


def compute_shipment_ack_window(
    events: list[OrderEvent], user_id: int | None
) -> datetime.datetime | None:
    """이 사람이 이 주문을 마지막으로 확인한 때. 확인한 적이 없거나 ``user_id`` 가 None 이면 None 이다.

    생산과 달리 기한이 없다. 확인하지 않은 변경은 아무리 오래되어도 계속 남는다.
    """
    if user_id is None:
        return None
    ack_times = [
        e.created_at
        for e in events
        if e.event_type == SHIPMENT_ACK_EVENT
        and e.created_at is not None
        and e.created_by_user_id == user_id
    ]
    return max(ack_times) if ack_times else None


def _split_alerts_history(
    events: list[OrderEvent], ack_window: datetime.datetime | None
) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    """주문 하나의 변경을 ``(확인하지 않은 것, 전부)`` 로 나눈다. 둘 다 오래된 것이 앞이다.

    두 목록이 같은 사전을 함께 쓰므로 받은 쪽에서 고치면 안 된다.

    Args:
        events: 이 주문의 기록.
        ack_window: 이 사람이 마지막으로 확인한 때. None 이면 모두 확인하지 않은 것이다.
    """
    alerts: list[dict[str, str]] = []
    history: list[dict[str, str]] = []
    changes = [
        e for e in events if e.event_type == SHIPMENT_CHANGE_EVENT and e.created_at is not None
    ]
    for event in sorted(changes, key=lambda e: (e.created_at, e.id or 0)):
        item = _build_change_item(event.payload)
        if item is None:
            continue
        history.append(item)
        if ack_window is None or event.created_at > ack_window:
            alerts.append(item)
    return alerts, history


def collect_shipment_change_alerts(
    db: Any, orders: list[Order], user_id: int | None
) -> dict[int, dict[str, list[dict[str, str]]]]:
    """주문마다 시공일이 바뀐 기록을 한 번에 읽어 이 사람 기준으로 나눈다.

    사람마다 다르므로 출고 화면 캐시에 담지 않는다. 담으면 이미 확인한 알림이 한동안 남는다.

    Args:
        orders: 주문 목록.
        user_id: 보는 사람. None 이면 확인한 적이 없는 것으로 본다.

    Returns:
        ``{주문 번호: {'alerts': [...], 'history': [...]}}``.
    """
    result: dict[int, dict[str, list[dict[str, str]]]] = {}
    ids = [o.id for o in orders if getattr(o, "id", None) is not None]
    if not ids:
        return result

    events_by_order = events_of_orders(db, ids, SHIPMENT_RELEVANT_EVENT_TYPES)
    for order in orders:
        order_id = getattr(order, "id", None)
        if order_id is None:
            continue
        events = events_by_order.get(order_id, [])
        alerts, history = _split_alerts_history(
            events, compute_shipment_ack_window(events, user_id)
        )
        result[order_id] = {"alerts": alerts, "history": history}
    return result


def _chip_customer_name(order: Order) -> str:
    """칩에 쓸 손님 이름. 주문 칸을 먼저 보고 비었으면 주문 문서에서 읽는다. 없으면 빈 글자다."""
    name = str(getattr(order, "customer_name", "") or "").strip()
    if name:
        return name
    sd = _ensure_dict(getattr(order, "structured_data", None))
    customer = (sd.get("parties") or {}).get("customer") if isinstance(sd, dict) else None
    if isinstance(customer, dict):
        return str(customer.get("name") or "").strip()
    return ""


def _banner_chip(order: Order, alerts: list[dict[str, str]]) -> dict[str, Any]:
    """배너에서 주문으로 건너뛰는 칩 하나(손님 이름 · 번호 · ``8/5 → 8/12``).

    여러 번 바뀌었으면 맨 처음 날짜와 마지막 날짜만 적는다.
    """
    return {
        "order_id": int(order.id),
        "customer_name": _chip_customer_name(order),
        "from_md": alerts[0]["from_md"],
        "to_md": alerts[-1]["to_md"],
        "count": len(alerts),
    }


def build_shipment_change_banner(
    orders: list[Order], alerts_by_order: dict[int, dict[str, list[dict[str, str]]]]
) -> dict[str, Any]:
    """배너에 보일 것. 이미 읽은 결과로만 만들고 DB 를 다시 읽지 않는다.

    Args:
        orders: 지금 화면의 주문. 칩도 이 차례다.
        alerts_by_order: :func:`collect_shipment_change_alerts` 가 준 것.

    Returns:
        ``{"count", "chips", "overflow"}``. ``count`` 는 바뀐 횟수가 아니라 확인할 것이 있는 주문 수다.
    """
    chips: list[dict[str, Any]] = []
    for order in orders:
        order_id = getattr(order, "id", None)
        if order_id is None:
            continue
        alerts = (alerts_by_order.get(order_id) or {}).get("alerts") or []
        if alerts:
            chips.append(_banner_chip(order, alerts))
    return {
        "count": len(chips),
        "chips": chips[:BANNER_CHIP_LIMIT],
        "overflow": max(len(chips) - BANNER_CHIP_LIMIT, 0),
    }
