"""대기열에서 꺼낸 접수 한 건을 처리한다."""

from __future__ import annotations

import logging
from datetime import datetime

from sqlalchemy.orm import Session, scoped_session

from foms.areas.channel_inbound.service.order_text import parse_order_text
from foms.areas.channel_inbound.service.receive import is_user_chat_message
from foms.core.channeltalk import is_configured, send_group_message
from foms.core.db import db_session
from foms.core.settings import env_text
from foms.persistence.main.models import ChannelInboundEventLog
from foms.services.notifications.haud_consult_alert import alert_after_user_chat
from foms.services.share_consult import handle_user_chat_message

logger = logging.getLogger("foms.services.channel_inbound")


def _notify_parse_failure(log: ChannelInboundEventLog, missing: list[str]) -> None:
    """글에서 주문을 읽어 내지 못했다고 기록하고, 직원방이면 그 방에도 알려 준다.

    손님과 하는 상담에는 답하지 않는다. 보내지 못해도 접수 처리는 그대로 끝난다.
    """
    chat_type = str(getattr(log, "chat_type", "") or "").strip().lower()
    chat_id = str(getattr(log, "source_chat_id", "") or "").strip()
    logger.warning(
        "[Inbound] parse_failed log=%s chat_type=%s chat_id=%s missing=%s",
        getattr(log, "id", None),
        chat_type or "-",
        chat_id or "-",
        ",".join(missing) or "-",
    )

    if chat_type != "group" or not chat_id:
        return

    if not is_configured():
        logger.warning("[Inbound] 실패 안내 미전송 — 채널톡 환경변수 미설정")
        return

    missing_text = ", ".join(missing) or "알 수 없음"
    send_group_message(
        group_id=chat_id,
        plain_text=(
            "[FOMS] 주문 자동 접수 실패\n"
            f"필수 항목이 없어 접수하지 못했습니다: {missing_text}\n"
            "내용을 채워 다시 보내주세요."
        ),
        bot_name="FOMS",
    )


def process_inbound_job(log_id: int) -> None:
    """접수 한 건을 처리하고 끝난 상태를 적는다. 이미 처리했거나 처리하는 중이면 아무것도 하지 않는다."""
    db = db_session
    log = db.get(ChannelInboundEventLog, log_id)
    if not log:
        logger.error(f"[Inbound] Log {log_id} not found.")
        return

    if log.status not in ["received", "queue_enqueue_failed"]:
        logger.warning(f"[Inbound] Log {log_id} is already in terminal state: {log.status}")
        return

    _close(db, log, "worker_processing")  # 이때 적는 시각으로 처리하다 멈춘 접수를 가려낸다
    try:
        _process(db, log)
    except Exception as e:  # noqa: BLE001 — 무엇이 잘못됐든 접수에 실패라고 적어야 '처리 중'으로 남지 않는다
        db.rollback()
        logger.error(f"[Inbound] Error processing log {log_id}: {e}", exc_info=True)
        log.error_reason = str(e)
        _close(db, log, "worker_processing_failed")


def _close(db: Session | scoped_session, log: ChannelInboundEventLog, status: str) -> None:
    """접수의 상태와 시각을 적고 저장한다."""
    log.status = status
    log.processed_at = datetime.now()
    db.commit()


def _process(db: Session | scoped_session, log: ChannelInboundEventLog) -> None:
    """손님 상담 글은 상담 쪽에 넘기고, 직원방 글은 주문으로 읽어 본다."""
    payload = log.raw_payload or {}
    entity = payload.get("entity", {})

    # 손님이 쓴 글로 주문이 만들어지면 안 되므로 주문 읽기보다 먼저 가른다
    if is_user_chat_message(entity):
        outcome = handle_user_chat_message(db, payload)
        alert_after_user_chat(db, payload)
        log.error_reason = outcome
        _close(db, log, "user_chat_handled")
        return

    text = entity.get("plainText") or entity.get("message") or ""
    if not text:
        log.error_reason = "No text content to parse."
        _close(db, log, "ignored_duplicate")
        return

    _read_order(db, log, text)


def _read_order(db: Session | scoped_session, log: ChannelInboundEventLog, text: str) -> None:
    """글을 주문으로 읽어, 주문을 만들어도 되면 받아들였다고 표시한다. 주문은 다른 워커가 만든다."""
    success, _, missing, masked_data = parse_order_text(text)
    log.parsed_result = masked_data
    if not success:
        log.error_reason = f"Missing fields: {', '.join(missing)}"
        _close(db, log, "parse_failed")
        _notify_parse_failure(log, missing)
        return

    create_enabled = env_text("CHANNEL_INBOUND_CREATE_ENABLED").lower() == "true"
    if not create_enabled or not log.creation_key:
        _close(db, log, "dry_run_completed")
        return

    log.receipt_state = "ACCEPTED"
    _close(db, log, "accepted")
