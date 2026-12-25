"""첨부를 지우고 되살린다. 커밋은 부르는 쪽이 한다.

지워도 줄은 남기고 지운 때만 적는다. 저장소 파일은 되살릴 수 있는 기간이 지난 뒤에 지우도록 줄 세운다.
"""

from __future__ import annotations

from typing import Any

from foms.areas.attachments.service.events import ATTACHMENT_DELETED, ATTACHMENT_RESTORED, emit_attachment_event
from foms.areas.attachments.service.purge import (
    _attachment_object_keys,
    _attachment_purge_rows,
    _enqueue_attachment_purge,
    _last_delete_retained_file,
)
from foms.areas.attachments.service.storage_delete import SKIPPED_STILL_REFERENCED
from foms.core.clock import now_utc_naive
from foms.core.files import get_storage
from foms.services.attachment_visibility import include_deleted
from foms.services.orders.drawing_key_safety import RETAIN_DRAWING_HISTORY, drawing_keys_in_use, split_deletable_keys
from models import DomainSideEffectOutbox, Order, OrderAttachment


def _structured_data(order: Order | None) -> dict:
    return order.structured_data if order is not None and isinstance(order.structured_data, dict) else {}


def is_current_drawing(order: Order | None, attachment: OrderAttachment) -> bool:
    """지금 전달된 최종 도면인지. 관리자도 첨부 칸에서는 지울 수 없다."""
    storage_key = (attachment.storage_key or "").strip()
    current_keys = {
        (f.get("key") or "").strip()
        for f in (_structured_data(order).get("drawing_current_files") or []) if isinstance(f, dict)
    }
    return bool(storage_key) and storage_key in current_keys


def delete_attachment(db: Any, order: Order | None, attachment: OrderAttachment, *, actor_id: int | None) -> None:
    """첨부를 휴지통에 넣는다. 다른 곳이 쓰는 파일은 남기고, 아니면 나중에 지우도록 줄 세운다."""
    sd = _structured_data(order)
    storage_key = (attachment.storage_key or "").strip()
    reasons: dict[str, str] = {}
    purge_keys, _retained = split_deletable_keys(
        db, attachment.order_id, sd, _attachment_object_keys(attachment),
        scope="any", exclude_attachment_ids=[attachment.id], reasons_out=reasons,
    )
    file_retained = bool(storage_key) and storage_key not in purge_keys
    now = now_utc_naive()
    extra: dict = {"deleted_at": now.isoformat()}
    if file_retained:
        extra["file_retained"] = True
        extra["retained_reason"] = (
            RETAIN_DRAWING_HISTORY if storage_key in drawing_keys_in_use(sd)
            else reasons.get(storage_key, RETAIN_DRAWING_HISTORY)
        )
    attachment.deleted_at = now
    attachment.deleted_by_user_id = actor_id
    event = emit_attachment_event(db, attachment, ATTACHMENT_DELETED, actor_id=actor_id, extra=extra)
    if not file_retained:
        _enqueue_attachment_purge(db, attachment, event.id, now=now, only_keys=purge_keys)


def find_deleted_attachment(db: Any, order_id: int, attachment_id: int) -> OrderAttachment | None:
    """그 주문의 지운 첨부 하나. 지우지 않은 첨부면 None."""
    attachment = include_deleted(
        db.query(OrderAttachment).filter(OrderAttachment.id == attachment_id, OrderAttachment.order_id == order_id)
    ).first()
    return attachment if attachment and attachment.deleted_at is not None else None


def _file_was_kept(db: Any, attachment: OrderAttachment, purge_rows: list[DomainSideEffectOutbox]) -> bool:
    """지울 때 파일을 남겼거나, 다른 곳이 다시 써서 파일 지우기를 모두 건너뛰었는지."""
    if not purge_rows:
        return _last_delete_retained_file(db, attachment)
    return all(
        row.status == "DONE" and isinstance(row.payload, dict) and row.payload.get(SKIPPED_STILL_REFERENCED)
        for row in purge_rows
    )


def restore_attachment(db: Any, attachment: OrderAttachment, *, actor_id: int | None) -> str | None:
    """휴지통에서 꺼낸다. 파일이 이미 없으면 아무것도 바꾸지 않고 그 까닭을 돌려준다."""
    purge_rows = _attachment_purge_rows(db, attachment)
    if _file_was_kept(db, attachment, purge_rows):
        if not attachment.storage_key or not get_storage().object_exists(attachment.storage_key):
            return "파일이 저장소에 없어 복구할 수 없습니다."
    elif not purge_rows or any(row.status != "PENDING" for row in purge_rows):
        return "유예 기간이 지나 스토리지 파일이 이미 삭제되었습니다. 복구할 수 없습니다."

    for row in purge_rows:
        db.delete(row)  # 예약을 지워야 나중에 다시 지울 때 새로 예약할 수 있다.
    attachment.deleted_at = None
    attachment.deleted_by_user_id = None
    emit_attachment_event(db, attachment, ATTACHMENT_RESTORED, actor_id=actor_id)
    return None
