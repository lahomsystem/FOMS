"""웹훅 한 건을 받았다고 적은 뒤에 답한다."""

from __future__ import annotations

import logging
import uuid
from datetime import timedelta
from typing import Any, Callable

from sqlalchemy.exc import SQLAlchemyError

from foms.areas.channel_inbound.service.envelope import (
    WEBHOOK_DEDUP_DAYS,
    WEBHOOK_SOURCE,
    encrypt_webhook_payload,
    webhook_content_hash,
)
from foms.core.clock import now_utc_naive
from models import ChannelWebhookConflict, ChannelWebhookIntent, ChannelWebhookJob, ChannelWebhookReceipt

logger = logging.getLogger("foms.services.channel_security")


def accept_webhook(
    payload: Any,
    raw_body: bytes,
    *,
    dispatch: Callable[[dict], tuple[int, dict]],
    now: Any = None,
    session: Any = None,
) -> tuple[int, dict]:
    """Webhook acceptance transaction — 2xx 는 durable receipt/intent/job 커밋 뒤에만.

    흐름(transactional outbox): (1) JCS ``content_hash``, (2) 30d dedup window 조회 →
    중복이면 masked conflict 만 append 하고 새 receipt/downstream 없이 2xx duplicate,
    (3) raw payload → versioned AES-256-GCM envelope, (4) receipt+intent+job 를 **한
    트랜잭션**에 커밋(durable ID-job), (5) 커밋 성공 뒤에만 best-effort 로 downstream
    dispatch(RQ 파이프라인)를 트리거하고 2xx. DB/job insert 실패는 롤백 → non-2xx 이며
    부분 수용이 없다. 이 함수는 실 Order 를 건드리지 않는다(Order mutation 은 downstream).

    :param payload: 파싱된 webhook JSON(dict 기대).
    :param raw_body: 요청 원본 body bytes(envelope 암호화 대상).
    :param dispatch: 수용 후 downstream 트리거(``receive_webhook``); ``(status, body)`` 반환.
    :param now: 기준 시각(테스트 주입). 기본 :func:`now_utc_naive`.
    :param session: DB 세션(주입 없으면 앱 ``db_session``). PG/SQLite 양 lane 테스트용.
    :returns: ``(http_status, response_body)`` — body 는 masked(payload/PII/token 0).
    """
    now = now or now_utc_naive()
    if not isinstance(payload, dict) or not payload:
        return 400, {"status": "invalid"}

    if session is None:
        from db import db_session as session

    source = WEBHOOK_SOURCE
    content_hash = webhook_content_hash(payload)
    window_start = now - timedelta(days=WEBHOOK_DEDUP_DAYS)

    # (2) 30d dedup window.
    try:
        existing = (
            session.query(ChannelWebhookReceipt)
            .filter(
                ChannelWebhookReceipt.content_hash == content_hash,
                ChannelWebhookReceipt.accepted_at >= window_start,
            )
            .order_by(ChannelWebhookReceipt.accepted_at.desc())
            .first()
        )
    except SQLAlchemyError:
        session.rollback()
        logger.warning("[ChannelWebhook] dedup lookup failed")  # redacted: no payload
        return 503, {"status": "unavailable"}

    if existing is not None:
        # soak(중복 재전송): masked conflict 만 기록, 새 receipt/downstream 없음.
        try:
            session.add(
                ChannelWebhookConflict(
                    receipt_id=existing.id, content_hash=content_hash,
                    source=source, observed_at=now,
                )
            )
            session.commit()
        except SQLAlchemyError:
            session.rollback()
            logger.warning("[ChannelWebhook] conflict record failed")
        return 200, {"status": "duplicate", "receipt_id": str(existing.id)}

    # (3) versioned envelope(평문 미저장). key 미가용은 fail-closed → non-2xx.
    try:
        envelope = encrypt_webhook_payload(raw_body, content_hash=content_hash, source=source)
    except RuntimeError:
        logger.error("[ChannelWebhook] envelope key unavailable")  # no payload
        return 503, {"status": "unavailable"}

    # (4) receipt + intent + job 를 한 트랜잭션에 — durable ID-job 커밋 뒤에만 2xx.
    receipt_id = str(uuid.uuid4())
    job = ChannelWebhookJob(
        id=str(uuid.uuid4()), receipt_id=receipt_id, status="pending",
        created_at=now, updated_at=now,
    )
    try:
        session.add(
            ChannelWebhookReceipt(
                id=receipt_id, source=source, content_hash=content_hash,
                accepted_at=now, dedup_expires_at=now + timedelta(days=WEBHOOK_DEDUP_DAYS),
                envelope=envelope,
            )
        )
        # 부모 receipt 를 먼저 flush 해 child(intent/job)의 FK 를 같은 tx 안에서 만족시킨다
        # (relationship 없이 add 순서만으로는 PG unit-of-work 가 자식을 먼저 넣어 FK 위반).
        session.flush()
        session.add(
            ChannelWebhookIntent(
                id=str(uuid.uuid4()), receipt_id=receipt_id,
                intent_type=str(payload.get("type") or "unknown"), created_at=now,
            )
        )
        session.add(job)
        session.commit()
    except SQLAlchemyError:
        session.rollback()
        logger.error("[ChannelWebhook] acceptance transaction failed")  # no payload
        return 503, {"status": "unavailable"}  # non-2xx · 부분 수용 0(atomic)

    # (5) 커밋 성공 → 2xx 확정. downstream dispatch 는 best-effort(실패해도 job durable).
    try:
        disp_status, disp_body = dispatch(payload)
        job.status = "enqueued" if 200 <= int(disp_status) < 300 else "pending"
        legacy_log_id = disp_body.get("log_id") if isinstance(disp_body, dict) else None
        if legacy_log_id is not None:
            job.legacy_log_id = int(legacy_log_id)
        job.updated_at = now_utc_naive()
        session.commit()
    except Exception:  # noqa: BLE001 - downstream 실패는 2xx 취소가 아니다(job 재구동 가능)
        session.rollback()
        logger.warning("[ChannelWebhook] downstream dispatch deferred")  # no payload

    return 200, {"status": "accepted", "receipt_id": receipt_id}
