"""웹훅 한 건을 받았다고 적은 뒤에 답한다."""

from __future__ import annotations

import logging
import uuid
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, scoped_session

from foms.areas.channel_inbound.queries.receipts import add_conflict, add_receipt, new_receipt, recent_receipt
from foms.areas.channel_inbound.service.envelope import (
    WEBHOOK_DEDUP_DAYS,
    WEBHOOK_SOURCE,
    encrypt_webhook_payload,
    webhook_content_hash,
)
from foms.core.clock import now_utc_naive
from foms.core.db import db_session
from models import ChannelWebhookJob, ChannelWebhookReceipt

logger = logging.getLogger("foms.services.channel_security")

#: (상태 번호, 답). 받은 글이나 손님 정보는 답에 싣지 않는다.
Answer = tuple[int, dict]
#: 받은 글을 넘겨받아 (상태 번호, 답)을 주는 다음 일.
Dispatch = Callable[[dict], tuple[int, dict]]


def accept_webhook(
    payload: Any,
    raw_body: bytes,
    *,
    dispatch: Dispatch,
    now: datetime | None = None,
    session: Session | scoped_session | None = None,
) -> Answer:
    """받은 기록과 할 일을 저장한 다음에만 성공(200)으로 답한다. 주문은 건드리지 않는다.

    30일 안에 같은 글을 받았으면 또 왔다고만 적는다. 저장하지 못하면 503 으로 답해 채널톡이 다시 보내게 한다.

    Args:
        payload: 받은 JSON. 묶음이 아니거나 비었으면 400 이다.
        dispatch: 저장한 뒤에 부를 다음 일. 실패해도 답은 바뀌지 않는다.
    """
    now = now or now_utc_naive()
    if not isinstance(payload, dict) or not payload:
        return 400, {"status": "invalid"}

    session = db_session if session is None else session
    content_hash = webhook_content_hash(payload)
    try:
        existing = recent_receipt(session, content_hash, now - timedelta(days=WEBHOOK_DEDUP_DAYS))
    except SQLAlchemyError:
        session.rollback()
        logger.warning("[ChannelWebhook] dedup lookup failed")
        return 503, {"status": "unavailable"}
    if existing is not None:
        return _answer_duplicate(session, existing, content_hash, now)

    try:
        envelope = encrypt_webhook_payload(raw_body, content_hash=content_hash, source=WEBHOOK_SOURCE)
    except RuntimeError:
        logger.error("[ChannelWebhook] envelope key unavailable")
        return 503, {"status": "unavailable"}

    receipt_id = str(uuid.uuid4())
    job = ChannelWebhookJob(id=str(uuid.uuid4()), receipt_id=receipt_id, status="pending", created_at=now, updated_at=now)
    receipt = new_receipt(receipt_id, source=WEBHOOK_SOURCE, content_hash=content_hash, envelope=envelope, now=now,
                          keep_days=WEBHOOK_DEDUP_DAYS)
    try:
        add_receipt(session, receipt, job, str(payload.get("type") or "unknown"))
    except SQLAlchemyError:
        session.rollback()
        logger.error("[ChannelWebhook] acceptance transaction failed")
        return 503, {"status": "unavailable"}

    _hand_over(session, job, payload, dispatch)
    return 200, {"status": "accepted", "receipt_id": receipt_id}


def _answer_duplicate(session: Session | scoped_session, existing: ChannelWebhookReceipt, content_hash: str,
                      now: datetime) -> Answer:
    """또 왔다고 적는다. 적지 못해도 이미 받은 글이니 성공으로 답한다."""
    try:
        add_conflict(session, existing, content_hash=content_hash, source=WEBHOOK_SOURCE, now=now)
    except SQLAlchemyError:
        session.rollback()
        logger.warning("[ChannelWebhook] conflict record failed")
    return 200, {"status": "duplicate", "receipt_id": str(existing.id)}


def _hand_over(session: Session | scoped_session, job: ChannelWebhookJob, payload: dict, dispatch: Dispatch) -> None:
    """다음 일에 넘기고 어떻게 됐는지 적는다. 실패하면 할 일이 '기다림'으로 남아 다시 할 수 있다."""
    try:
        status, body = dispatch(payload)
        job.status = "enqueued" if 200 <= int(status) < 300 else "pending"
        log_id = body.get("log_id") if isinstance(body, dict) else None
        if log_id is not None:
            job.legacy_log_id = int(log_id)
        job.updated_at = now_utc_naive()
        session.commit()
    except Exception:  # noqa: BLE001 — 받은 것은 이미 저장했으니 다음 일이 어떻게 실패하든 답은 성공이다
        session.rollback()
        logger.warning("[ChannelWebhook] downstream dispatch deferred")
