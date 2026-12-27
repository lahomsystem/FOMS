"""받은 웹훅을 접수 기록으로 남기고 대기열에 넣는다."""

from __future__ import annotations

import hashlib
import json
import os
from typing import Any, Dict, Optional, Tuple

from foms.areas.channel_inbound.queries.event_log import _reclaim_stale_processing
from foms.core.db import get_db
from foms.core.jobs import enqueue_channeltalk_inbound
from foms.persistence.main.models import ChannelInboundEventLog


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
