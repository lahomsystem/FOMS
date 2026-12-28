"""못 보낸 알림톡과 그 주문을 DB 에서 읽는다."""

from __future__ import annotations

import datetime
from typing import Any

from foms.areas.alimtalk.schemas.failures import _MEASURE_FAILED, _payload
from models import DomainSideEffectOutbox, Order, OrderEvent, User


def _recent_events(db: Any, types: list[str], since: datetime.datetime, limit: int) -> list[OrderEvent]:
    """``since`` 부터 적힌 ``types`` 종류의 이력을 새것부터 ``limit`` 개까지 읽는다.

    실패 판정은 payload 안(JSONB)이라 부르는 쪽이 파이썬으로 한다. 인덱스 없는 JSONB 술어를 SQL 에
    넣지 않는 대신, 인덱스가 있는 event_type·created_at 으로 좁힌다.
    """
    return (
        db.query(OrderEvent)
        .filter(OrderEvent.event_type.in_(types), OrderEvent.created_at >= since)
        .order_by(OrderEvent.created_at.desc(), OrderEvent.id.desc())
        .limit(limit)
        .all()  # perf-ok: event_type·created_at 인덱스 + 기간 창 + 상한
    )


def _senders_by_id(db: Any, events: list[OrderEvent]) -> dict[int, User]:
    """이벤트를 남긴 사람들을 한 번에 읽는다. 아무도 없으면 읽지 않는다."""
    actor_ids = {e.created_by_user_id for e in events if e.created_by_user_id}
    if not actor_ids:
        return {}
    return {int(u.id): u for u in db.query(User).filter(User.id.in_(sorted(actor_ids))).all()}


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
