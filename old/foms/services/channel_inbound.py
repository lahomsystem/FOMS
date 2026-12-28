"""
ChannelTalk Inbound Service (Phase E)
- 웹훅 수신, Dedupe/Creation Key 생성, 로그 저장 (CT-E-01)
- 텍스트 파싱 규칙 적용 및 마스킹 (CT-E-02)
- 실제 주문/태스크 생성 연동 (CT-E-03)
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
from datetime import datetime, timedelta
from typing import Any, Dict, Optional, Tuple

from sqlalchemy import func

from foms.persistence.main.db import db_session, get_db
from foms.persistence.main.models import ChannelInboundEventLog, Order  # noqa: F401
from foms.services.jobs.queue import enqueue_channeltalk_inbound
from foms.services.notifications.haud_consult_alert import alert_after_user_chat
from foms.services.share_consult import handle_user_chat_message

__all__ = [
    "generate_payload_hash",
    "extract_keys",
    "receive_webhook",
    "parse_order_text",
    "process_inbound_job",
]

logger = logging.getLogger(__name__)

#: '처리 중'(worker_processing)으로 이 시간 넘게 묵은 접수는 멈춘 것으로 보고, 같은 웹훅이 다시 오면 다시 처리한다.
#: 근거: 처리 작업의 제한 시간이 5분(``enqueue_channeltalk_inbound`` 의 ``job_timeout``)이라 5분이 지나면 원래
#: 작업은 이미 죽어 있다 — 그 두 배를 잡아 느린 정상 처리와 겹치지 않게 한다. 배포로 작업이 잘리면 '처리 중'
#: 으로 영영 남았고, 재수신은 끝난 것으로 보고 무시됐다.
WORKER_PROCESSING_STALE_MINUTES = 10


def generate_payload_hash(payload: dict) -> str:
    """Payload 전체 해시 (SHA-256)"""
    payload_str = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(payload_str.encode("utf-8")).hexdigest()


def extract_keys(payload: dict) -> Tuple[Optional[str], str, Optional[str]]:
    """
    payload에서 provider_event_id, dedupe_key, creation_key 추출 (CT-E-01)
    """
    # 1. provider_event_id 확인 (보통 채널톡 웹훅에는 event_id나 id가 최상위에 있을 수 있음)
    provider_event_id = payload.get("id") or payload.get("eventId")

    entity = payload.get("entity", {})

    # Stable message key: chat_id + message_id 또는 유사한 조합
    stable_id = None
    if entity and entity.get("id"):
        stable_id = f"{payload.get('type', 'unknown')}_{entity.get('id')}"

    # Dedupe key 결정 로직
    if provider_event_id:
        dedupe_key = f"evt_{provider_event_id}"
    elif stable_id:
        dedupe_key = f"msg_{stable_id}"
    else:
        # Fallback: replay-window hash (생성용으로는 금지됨)
        payload_hash = generate_payload_hash(payload)
        dedupe_key = f"hash_{payload_hash}"

    # Creation key 결정 로직 (Dedupe와 유사하나 Hash fallback은 None으로 처리)
    if provider_event_id:
        creation_key = f"crt_{provider_event_id}"
    elif stable_id:
        creation_key = f"crt_{stable_id}"
    else:
        creation_key = None

    return provider_event_id, dedupe_key, creation_key


def _is_user_chat_message(entity: Any) -> bool:
    """웹훅 entity 가 고객 상담(userChat) 메시지인지."""
    return isinstance(entity, dict) and str(entity.get("chatType") or "") == "userChat"


def _reclaim_stale_processing(db: Any, log_id: int) -> bool:
    """오래 멈춘 '처리 중' 접수를 다시 처리할 수 있게 ``received`` 로 되돌린다.

    '처리 중' 이 된 시각은 ``processed_at`` 에 적어 둔다(:func:`process_inbound_job` — 끝나면 끝난 시각으로 덮는다).
    적어 둔 시각이 없는 옛 행은 ``received_at`` 으로 잰다. 상태와 시각을 조건으로 건 한 번의 UPDATE 라 같은
    웹훅이 동시에 두 번 와도 한쪽만 되살린다.

    Args:
        db: DB 세션.
        log_id: 접수 행 id.

    Returns:
        이번 호출이 되살렸으면 True(제한 시간 안이거나 다른 호출이 먼저 되살렸으면 False).
    """
    cutoff = datetime.now() - timedelta(minutes=WORKER_PROCESSING_STALE_MINUTES)
    updated = (
        db.query(ChannelInboundEventLog)
        .filter(
            ChannelInboundEventLog.id == log_id,
            ChannelInboundEventLog.status == "worker_processing",
            func.coalesce(ChannelInboundEventLog.processed_at, ChannelInboundEventLog.received_at) < cutoff,
        )
        .update({"status": "received"}, synchronize_session=False)
    )
    db.commit()
    if updated:
        logger.warning(
            "[Inbound] Log %s 이 처리 중으로 %s분 넘게 멈춰 있어 다시 처리합니다.", log_id, WORKER_PROCESSING_STALE_MINUTES
        )
    return bool(updated)


def receive_webhook(payload: dict) -> Tuple[int, Dict[str, Any]]:
    """
    Webhook 수신 및 Receipt Log 저장, Enqueue 처리 (CT-E-01, CT-E-05)
    반환: (HTTP_STATUS_CODE, Response_JSON)
    """
    db = get_db()

    # 1. Key 추출
    provider_event_id, dedupe_key, creation_key = extract_keys(payload)
    payload_hash = generate_payload_hash(payload)

    # 2. 중복 검사 (Dedupe)
    existing_log = db.query(ChannelInboundEventLog).filter_by(dedupe_key=dedupe_key).first()
    if existing_log:
        terminal_statuses = [
            "worker_processing",
            "created",
            "accepted",
            "parse_failed",
            "rejected_signature",
            "rejected_replay",
            "rejected_group",
            "ignored_duplicate",
            "user_chat_handled",
        ]
        reclaimed = existing_log.status == "worker_processing" and _reclaim_stale_processing(db, existing_log.id)
        if existing_log.status in terminal_statuses and not reclaimed:
            return 200, {"status": "duplicate_ignored"}

        # received · queue_enqueue_failed 상태이거나, 오래 멈춘 worker_processing 을 되살렸으면 재 enqueue 시도
        if enqueue_channeltalk_inbound(existing_log.id):
            return 200, {"status": "re_enqueued"}
        return 503, {"error": "queue_unavailable"}

    # 3. 그룹 화이트리스트 검사 (CT-E-01)
    allowed_groups_str = os.environ.get("CHANNEL_ALLOWED_GROUP_IDS", "")
    allowed_groups = [g.strip() for g in allowed_groups_str.split(",")] if allowed_groups_str else []

    entity = payload.get("entity", {})
    chat_id = entity.get("chatId") or entity.get("channelId") or str(payload.get("ref", {}).get("id", ""))

    # 테스트 환경이나 화이트리스트가 비어있으면 통과 (단, 실 운영에서는 엄격히 설정)
    # 그룹 화이트리스트는 팀 그룹 채팅에만 건다 — 고객 상담 메시지는 상담 먼저 처리로 간다.
    if allowed_groups and chat_id and chat_id not in allowed_groups and not _is_user_chat_message(entity):
        log = ChannelInboundEventLog(
            provider_event_id=provider_event_id,
            dedupe_key=dedupe_key,
            creation_key=creation_key,
            payload_hash=payload_hash,
            raw_payload=payload,
            chat_type=payload.get("type"),
            source_chat_id=chat_id,
            status="rejected_group",
        )
        db.add(log)
        db.commit()
        # 거부된 그룹은 200으로 처리하여 Provider 재시도 방지 (설정 문제이므로)
        return 200, {"status": "rejected_group"}

    # 4. Inbound Log 생성 (Receipt Persist)
    log = ChannelInboundEventLog(
        provider_event_id=provider_event_id,
        dedupe_key=dedupe_key,
        creation_key=creation_key,
        payload_hash=payload_hash,
        raw_payload=payload,
        chat_type=payload.get("type"),
        source_chat_id=chat_id,
        status="received",
    )
    db.add(log)
    db.commit()

    # 5. Async Enqueue
    if enqueue_channeltalk_inbound(log.id):
        return 200, {"status": "received", "log_id": log.id}

    # Enqueue 실패 시 상태 업데이트
    log.status = "queue_enqueue_failed"
    db.commit()
    return 503, {"error": "queue_unavailable"}


def parse_order_text(text: str) -> Tuple[bool, Dict[str, Any], list[str], Dict[str, Any]]:
    """
    텍스트 파싱 로직 (CT-E-02)
    반환: (성공여부, 파싱된데이터, 누락된필드목록)
    """
    data = {}
    missing = []

    # 정규식 패턴 (고객명, 연락처, 주소, 수주제품)
    name_match = re.search(r"고객명\s*[:\-]?\s*(.+)", text)
    phone_match = re.search(r"연락처\s*[:\-]?\s*([0-9\-\.]+)", text)
    addr_match = re.search(r"주소\s*[:\-]?\s*(.+)", text)
    product_match = re.search(r"수주제품\s*[:\-]?\s*(.+)", text)

    if name_match:
        data["customer_name"] = name_match.group(1).strip()
    else:
        missing.append("고객명")

    if phone_match:
        data["phone"] = phone_match.group(1).strip()
    else:
        missing.append("연락처")

    if addr_match:
        data["address"] = addr_match.group(1).strip()
    else:
        missing.append("주소")

    if product_match:
        data["product"] = product_match.group(1).strip()

    # PII 마스킹 (저장용)
    masked_data = {}
    for k, v in data.items():
        if k == "customer_name" and len(v) >= 2:
            masked_data[k] = v[0] + "*" * (len(v) - 1)
        elif k == "phone" and len(v) >= 10:
            parts = v.split("-")
            if len(parts) == 3:
                masked_data[k] = f"{parts[0]}-****-{parts[2]}"
            else:
                masked_data[k] = v[:3] + "****" + v[-4:]
        else:
            masked_data[k] = v

    success = len(missing) == 0
    return success, data, missing, masked_data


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

    from foms.services.channel_client import is_configured, send_group_message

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
