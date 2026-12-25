"""못 보낸 알림톡과 그 주문을 DB 에서 읽는다."""

from __future__ import annotations

from typing import Any

from foms.areas.alimtalk.schemas.failures import _MEASURE_FAILED, _payload
from models import DomainSideEffectOutbox, Order, OrderEvent


def _outbox_status_by_key(db: Any, events: list[OrderEvent]) -> dict[str, str]:
    """실측 안내 이벤트들의 멱등키 → outbox 상태 map(N+1 금지 — 배치 1회).

    Args:
        db: 세션.
        events: 이 페이지에 그릴 이벤트들.

    Returns:
        ``{provider_idempotency_key: status}``.
    """
    keys = {
        str(_payload(e).get("dedupe_key") or "")
        for e in events
        if e.event_type == _MEASURE_FAILED
    }
    keys.discard("")
    if not keys:
        return {}
    rows = (
        db.query(
            DomainSideEffectOutbox.provider_idempotency_key,
            DomainSideEffectOutbox.status,
        )
        .filter(
            DomainSideEffectOutbox.effect_type == "ALIMTALK_SEND",
            DomainSideEffectOutbox.provider_idempotency_key.in_(sorted(keys)),
        )
        .all()  # perf-ok: 페이지당 최대 _PER_PAGE 개 키
    )
    return {key: status for key, status in rows if key}


def _orders_by_id(db: Any, events: list[OrderEvent]) -> dict[int, Order]:
    """이벤트가 가리키는 주문을 한 번에 읽는다(N+1 금지).

    Args:
        db: 세션.
        events: 이 페이지에 그릴 이벤트들.

    Returns:
        ``{order_id: Order}``.
    """
    order_ids = {int(e.order_id) for e in events if e.order_id}
    if not order_ids:
        return {}
    rows = db.query(Order).filter(Order.id.in_(sorted(order_ids))).all()  # perf-ok
    return {int(row.id): row for row in rows}
