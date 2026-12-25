"""지운 첨부의 저장소 파일을 나중에 지우도록 줄 세운다."""

import datetime
from typing import Any, Optional

from foms.areas.attachments.schemas.purge_policy import ATTACHMENT_PURGE_GRACE
from foms.areas.attachments.service.events import ATTACHMENT_DELETED, STORAGE_DELETE
from foms.core.jobs import enqueue_side_effect
from models import DomainSideEffectOutbox, OrderAttachment, OrderEvent


def _attachment_object_keys(attachment: OrderAttachment) -> list[str]:
    """첨부가 소유한 스토리지 object key(본체·썸네일) 중 비어있지 않은 것만."""
    return [
        key
        for key in (
            getattr(attachment, "storage_key", None),
            getattr(attachment, "thumbnail_key", None),
        )
        if key
    ]


def _delete_dedupe_key(attachment_id: int, object_key: str) -> str:
    """object key 1개당 STORAGE_DELETE outbox dedupe 키(복구 시 정확 일치 조회에도 쓴다)."""
    return f"attachment:{attachment_id}:{object_key}"


def _enqueue_attachment_purge(
    db: Any, attachment: OrderAttachment, event_id: int, *, now: datetime.datetime,
    only_keys: Optional[set] = None,
) -> None:
    """첨부 blob 삭제를 유예 후 ``STORAGE_DELETE`` outbox 로 예약한다(동기 R2 삭제 금지).

    공용 handler 가 행 1개당 ``payload['object_key']`` 하나를 지우므로 본체·썸네일을
    **행 2개**로 나눠 예약한다(handler 무수정). ``source_domain="ORDER_EVENT"`` 로 신규
    도메인을 만들지 않는다(one-of CHECK 준수).

    Args:
        db: 호출자 세션(커밋 미수행).
        attachment: tombstone 된 첨부.
        event_id: source 로 삼을 ``ATTACHMENT_DELETED`` 이벤트 id.
        now: 기준 시각(유예 계산 기준).
        only_keys: 주면 그 안의 key 만 예약한다(공통 판정이 지워도 된다고 한 것).
    """
    available_at = now + ATTACHMENT_PURGE_GRACE
    for object_key in _attachment_object_keys(attachment):
        if only_keys is not None and object_key not in only_keys:
            continue
        enqueue_side_effect(
            db,
            source_domain="ORDER_EVENT",
            source_id=event_id,
            effect_type=STORAGE_DELETE,
            payload={
                "object_key": object_key,
                "order_id": attachment.order_id,
                "attachment_id": attachment.id,
            },
            dedupe_key=_delete_dedupe_key(attachment.id, object_key),
            available_at=available_at,
            now=now,
        )


def _attachment_purge_rows(db: Any, attachment: OrderAttachment) -> list:
    """이 첨부가 예약한 ``STORAGE_DELETE`` outbox 행을 dedupe_key 정확 일치로 조회한다."""
    keys = [
        _delete_dedupe_key(attachment.id, object_key)
        for object_key in _attachment_object_keys(attachment)
    ]
    if not keys:
        return []
    return (
        db.query(DomainSideEffectOutbox)
        .filter(
            DomainSideEffectOutbox.effect_type == STORAGE_DELETE,
            DomainSideEffectOutbox.dedupe_key.in_(keys),
        )
        .all()
    )


def _last_delete_retained_file(db: Any, attachment: OrderAttachment) -> bool:
    """이 첨부의 마지막 ``ATTACHMENT_DELETED`` 이벤트가 ``file_retained: true`` 인지.

    주문의 삭제 이벤트를 id 역순으로 읽어 이 attachment_id 의 첫 것을 본다(payload JSON 을
    방언마다 다르게 거르지 않으려고 파이썬에서 고른다 — 주문당 삭제 이벤트는 적다).
    """
    events = (
        db.query(OrderEvent)
        .filter(
            OrderEvent.order_id == attachment.order_id,
            OrderEvent.event_type == ATTACHMENT_DELETED,
        )
        .order_by(OrderEvent.id.desc())
        .all()
    )
    for event in events:
        payload = event.payload if isinstance(event.payload, dict) else {}
        if payload.get("attachment_id") == attachment.id:
            return bool(payload.get("file_retained"))
    return False
