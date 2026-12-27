"""대기열에서 꺼낸 접수 한 건을 처리한다."""

from __future__ import annotations

import logging
import os
from datetime import datetime
from typing import Any

from foms.areas.channel_inbound.service.order_text import parse_order_text
from foms.areas.channel_inbound.service.receive import _is_user_chat_message
from foms.core.channeltalk import is_configured, send_group_message
from foms.core.db import db_session
from foms.persistence.main.models import ChannelInboundEventLog
from foms.services.notifications.haud_consult_alert import alert_after_user_chat
from foms.services.share_consult import handle_user_chat_message

logger = logging.getLogger("foms.services.channel_inbound")


def _notify_parse_failure(log: Any, missing: list) -> None:
    """
    Surface an inbound parse failure to the sender and to the operator log.

    지금까지 파싱 실패는 ``parse_failed`` 행 하나만 남기고 끝났다 — 보낸 사람은 접수된 줄
    알고, 운영자에게는 볼 표면이 없었다(CH-LATENT-02). 최소한 로그에는 남기고, 그룹 채팅이면
    같은 방으로 실패 사유를 회신한다.

    **그룹 채팅에만 회신한다.** 고객 1:1 대화(userChat)에 자동 실패 안내가 나가면 안 되고,
    ``channel_client`` 도 그룹 메시지 전송만 지원한다.

    안내 전송 실패가 수신 처리를 깨뜨려선 안 되므로 ``send_group_message`` 의 fail-open
    (내부 로깅 후 ``success=False`` 반환)을 그대로 쓴다.

    Args:
        log: ``ChannelInboundEventLog`` 행. ``chat_type``·``source_chat_id`` 를 읽는다.
        missing: 빠진 필수 항목 이름 목록.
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


def process_inbound_job(log_id: int):
    """
    Worker에서 실행되는 실제 처리 로직 (CT-E-03)
    """
    db = db_session
    log = db.get(ChannelInboundEventLog, log_id)
    if not log:
        logger.error(f"[Inbound] Log {log_id} not found.")
        return

    if log.status not in ["received", "queue_enqueue_failed"]:
        logger.warning(f"[Inbound] Log {log_id} is already in terminal state: {log.status}")
        return

    log.status = "worker_processing"
    log.processed_at = datetime.now()  # '처리 중'이 된 시각 — 멈춘 접수 판정용(끝나면 끝난 시각으로 덮인다)
    db.commit()

    try:
        payload = log.raw_payload or {}
        # UserChat / Message 텍스트 추출 (채널톡 웹훅 스키마에 따라 변동 가능)
        entity = payload.get("entity", {})

        # 고객 상담(userChat) 메시지는 주문 접수 파싱에 절대 넣지 않는다 — 고객이 쓴 글로
        # 주문이 만들어지면 안 된다. '상담 먼저' 알림톡의 [문서 받기] 전달만 처리한다(설계서 2026-10-20).
        if _is_user_chat_message(entity):
            outcome = handle_user_chat_message(db, payload)
            # 하우드 지방 주문 고객의 일반 상담 글이면 ERP 알림 — 위 처리가 끝난 뒤라 실패해도 아래 결과는 그대로다.
            alert_after_user_chat(db, payload)
            log.status = "user_chat_handled"
            log.error_reason = outcome
            log.processed_at = datetime.now()
            db.commit()
            return

        text = entity.get("plainText") or entity.get("message") or ""

        if not text:
            # 텍스트가 없는 이벤트는 무시
            log.status = "ignored_duplicate"  # 의미상 ignored
            log.error_reason = "No text content to parse."
            log.processed_at = datetime.now()
            db.commit()
            return

        # 1. 파싱
        success, parsed_data, missing, masked_data = parse_order_text(text)
        log.parsed_result = masked_data

        if not success:
            log.status = "parse_failed"
            log.error_reason = f"Missing fields: {', '.join(missing)}"
            log.processed_at = datetime.now()
            db.commit()

            _notify_parse_failure(log, missing)
            return

        # 2. 생성 모드 판단
        create_enabled = os.environ.get("CHANNEL_INBOUND_CREATE_ENABLED", "false").lower() == "true"

        if not create_enabled or not log.creation_key:
            log.status = "dry_run_completed"
            log.processed_at = datetime.now()
            db.commit()
            return

        # 3. Handoff to the dedicated create worker (CHANNEL-INBOUND-ORDER-01).
        #    레거시 raw ``Order(...)`` 인라인 생성(2 commit)을 제거한다. 파싱에 성공한 receipt 를
        #    ACCEPTED 로 표시만 하고, 실제 주문 생성은 canonical ``create_order`` 를 쓰는 dedicated
        #    worker 가 전역 create flag·활성 SALES owner 정책·멱등(receipt 1개=주문 1개) 하에서
        #    수행한다(two commit 0·exact conservation·owner 부재 시 pause).
        log.receipt_state = "ACCEPTED"
        log.status = "accepted"
        log.processed_at = datetime.now()
        db.commit()

    except Exception as e:
        db.rollback()
        logger.error(f"[Inbound] Error processing log {log_id}: {e}", exc_info=True)
        log.status = "worker_processing_failed"
        log.error_reason = str(e)
        log.processed_at = datetime.now()
        db.commit()
