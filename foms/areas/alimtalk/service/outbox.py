"""뒤에서 도는 일이 꺼낸 알림톡 한 건을 보낸다."""

from __future__ import annotations

import logging

from sqlalchemy.orm import Session

from foms.areas.alimtalk.service.provider import is_alimtalk_retryable_error
from foms.areas.alimtalk.service.send import send_alimtalk_in_session
from foms.services.sidefx_outbox import payload_order_id as _order_id
from models import DomainSideEffectOutbox, Order

_LOGGER = logging.getLogger("sidefx_alimtalk")
ALIMTALK_EFFECT_TYPE = "ALIMTALK_SEND"


class AlimtalkDeliveryError(RuntimeError):
    """알림톡 배달을 이번에 끝내지 못한다(워커가 재시도/DEAD 처리)."""


def handle_alimtalk_send(row: DomainSideEffectOutbox) -> None:
    """``ALIMTALK_SEND`` 행 1개를 처리한다(이력 기록, commit 은 worker 소유).

    Args:
        row: PROCESSING 으로 claim 된 outbox 행(worker 세션 attach).

    Raises:
        AlimtalkDeliveryError: 세션 미attach, 또는 재시도할 발송 오류.
    """
    session = Session.object_session(row)
    if session is None:
        raise AlimtalkDeliveryError(f"outbox row {row.id} is not attached to a session")

    order_id = _order_id(row)
    if order_id is None:
        _LOGGER.info("[alimtalk] no order_id in payload (id=%s) — skip", row.id)
        return

    order = session.get(Order, order_id)
    if order is None:
        _LOGGER.info("[alimtalk] order %s already gone (id=%s) — skip", order_id, row.id)
        return

    result = send_alimtalk_in_session(
        session, order, dedupe_key=row.dedupe_key, event_id=row.order_event_id,
    )
    if result.get("sent"):
        return
    error = result.get("error")
    if is_alimtalk_retryable_error(error):
        raise AlimtalkDeliveryError(f"retryable alimtalk error {error!r} (order={order_id})")
    _LOGGER.warning(
        "[alimtalk] permanent skip order=%s error=%s id=%s", order_id, error, row.id)
