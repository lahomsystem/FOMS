"""받은 웹훅을 접수 기록으로 남기고 대기열에 넣는다."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from sqlalchemy.orm import Session, scoped_session

from foms.areas.channel_inbound.queries.event_log import add_event_log, find_by_dedupe_key, reclaim_stale_processing
from foms.core.db import get_db
from foms.core.jobs import enqueue_channeltalk_inbound
from foms.core.settings import env_is_set, env_text
from foms.persistence.main.models import ChannelInboundEventLog

#: 더 할 일이 없는 접수의 상태. 같은 글이 또 와도 대기열에 다시 넣지 않는다.
_SETTLED = (
    "worker_processing",
    "created",
    "accepted",
    "parse_failed",
    "rejected_signature",
    "rejected_replay",
    "rejected_group",
    "ignored_duplicate",
    "user_chat_handled",
)


def generate_payload_hash(payload: dict) -> str:
    """받은 내용의 지문(SHA-256)."""
    payload_str = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(payload_str.encode("utf-8")).hexdigest()


def extract_keys(payload: dict) -> tuple[str | None, str, str | None]:
    """받은 글에서 (채널톡이 붙인 번호, 같은 글을 가릴 이름, 주문을 한 번만 만들 이름)을 뽑는다.

    번호가 없으면 글 번호로, 그것도 없으면 내용의 지문으로 가린다. 지문만 있는 글로는 주문을 만들지 않으니 마지막 값은 None 이다.
    """
    provider_event_id = payload.get("id") or payload.get("eventId")

    entity = payload.get("entity", {})
    stable_id = None
    if entity and entity.get("id"):
        stable_id = f"{payload.get('type', 'unknown')}_{entity.get('id')}"

    if provider_event_id:
        return provider_event_id, f"evt_{provider_event_id}", f"crt_{provider_event_id}"
    if stable_id:
        return provider_event_id, f"msg_{stable_id}", f"crt_{stable_id}"
    return provider_event_id, f"hash_{generate_payload_hash(payload)}", None


def is_user_chat_message(entity: Any) -> bool:
    """손님과 하는 상담에 올라온 글인지."""
    return isinstance(entity, dict) and str(entity.get("chatType") or "") == "userChat"


def receive_webhook(payload: dict) -> tuple[int, dict[str, Any]]:
    """접수 기록을 남기고 대기열에 넣은 뒤 (상태 번호, 답)을 준다. 이미 접수한 글이면 새로 남기지 않는다."""
    db = get_db()
    provider_event_id, dedupe_key, creation_key = extract_keys(payload)
    payload_hash = generate_payload_hash(payload)

    existing_log = find_by_dedupe_key(db, dedupe_key)
    if existing_log:
        return _receive_again(db, existing_log)

    entity = payload.get("entity", {})
    chat_id = entity.get("chatId") or entity.get("channelId") or str(payload.get("ref", {}).get("id", ""))
    refused = _outside_allowed_groups(chat_id, entity)
    log = add_event_log(db, ChannelInboundEventLog(
        provider_event_id=provider_event_id,
        dedupe_key=dedupe_key,
        creation_key=creation_key,
        payload_hash=payload_hash,
        raw_payload=payload,
        chat_type=payload.get("type"),
        source_chat_id=chat_id,
        status="rejected_group" if refused else "received",
    ))
    if refused:
        # 우리 설정으로 막은 것이라, 채널톡이 다시 보내지 않게 성공으로 답한다
        return 200, {"status": "rejected_group"}

    if enqueue_channeltalk_inbound(log.id):
        return 200, {"status": "received", "log_id": log.id}

    log.status = "queue_enqueue_failed"
    db.commit()
    return 503, {"error": "queue_unavailable"}


def _receive_again(db: Session | scoped_session, log: ChannelInboundEventLog) -> tuple[int, dict[str, Any]]:
    """또 온 글. 아직 처리하지 못했거나 처리하다 오래 멈춘 것만 대기열에 다시 넣는다."""
    reclaimed = log.status == "worker_processing" and reclaim_stale_processing(db, log.id)
    if log.status in _SETTLED and not reclaimed:
        return 200, {"status": "duplicate_ignored"}
    if enqueue_channeltalk_inbound(log.id):
        return 200, {"status": "re_enqueued"}
    return 503, {"error": "queue_unavailable"}


def _outside_allowed_groups(chat_id: str, entity: Any) -> bool:
    """받기로 정한 직원방이 아닌 곳에서 온 글인지. 정해 둔 방이 없으면 모두 받고, 손님 상담 글은 늘 받는다."""
    # 빈칸만 적혀 있으면 어느 직원방도 받지 않는다. 잘못 적은 값 하나로 모든 방이 열리면 안 된다.
    setting = env_text("CHANNEL_ALLOWED_GROUP_IDS") if env_is_set("CHANNEL_ALLOWED_GROUP_IDS") else None
    allowed = [] if setting is None else [group.strip() for group in setting.split(",")]
    return bool(allowed and chat_id and chat_id not in allowed and not is_user_chat_message(entity))
