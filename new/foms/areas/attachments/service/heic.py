"""올린 아이폰 사진을 JPG 로 바꿔 첨부를 갈아 끼운다."""

from __future__ import annotations

import datetime
import io
import logging
from typing import Any, Optional

from foms.areas.attachments.schemas.purge_policy import ATTACHMENT_PURGE_GRACE
from foms.areas.attachments.service.thumbnail import schedule_order_attachment_thumbnail_generation
from foms.areas.files.service.heic import HEIC_EXTS, heic_to_jpeg
from foms.core.cache import ATTACHMENT_DASHBOARD_FAMILIES, invalidate_dashboard_families
from foms.core.clock import now_utc_naive
from foms.core.db import db_session
from foms.core.files import get_storage
from foms.core.jobs import enqueue_heic_conversion, enqueue_side_effect, run_cpu

# 옛 코드와 함께 쓰는 일꾼 줄이다. 따로 만들면 동시에 도는 수가 두 배가 된다.
from foms.services.order_attachment_heic import _executor
from foms.services.orders.drawing_key_safety import referenced_keys
from models import Order, OrderAttachment, OrderEvent

logger = logging.getLogger("foms.services.order_attachment_heic")

__all__ = [
    "convert_order_attachment_heic",
    "is_heic_filename",
    "schedule_order_attachment_heic_conversion",
    "schedule_order_attachment_post_upload",
]

_ATTACHMENT_META_UPDATED = "ATTACHMENT_META_UPDATED"
_STORAGE_DELETE = "STORAGE_DELETE"

#: 바꾸기를 마친 결과. 차례대로 바꿈 · 바꿀 것이 아님 · 실패.
CONVERTED = "converted"
SKIPPED = "skipped"
FAILED = "failed"


def is_heic_filename(filename: object) -> bool:
    """파일 이름이나 저장 열쇠의 확장자가 아이폰 사진(HEIC · HEIF)인지."""
    if not isinstance(filename, str) or "." not in filename:
        return False
    return filename.rsplit(".", 1)[1].strip().lower() in HEIC_EXTS


def _jpeg_filename_for(filename: str) -> str:
    """확장자만 jpg 로 바꾼 파일 이름을 돌려준다."""
    base = filename.rsplit(".", 1)[0] if "." in (filename or "") else (filename or "")
    return f"{base or 'photo'}.jpg"


def _now() -> datetime.datetime:
    return now_utc_naive()


def _upload_jpeg(storage: Any, jpeg: bytes, filename: str, folder: str) -> Optional[str]:
    result = storage.upload_file(io.BytesIO(jpeg), filename, folder)
    if not result or not result.get("success"):
        return None
    return result.get("key")


def _read_as_jpeg(storage: Any, attachment_id: int, storage_key: str) -> Optional[bytes]:
    """원본을 읽어 JPG 로 바꾼다. 읽지 못하거나 깨진 사진이면 기록만 남기고 None 을 돌려준다."""
    data = storage.read_file_bytes(storage_key)
    if not data:
        logger.warning("[heic] 원본을 읽지 못함 attachment=%s key=%s", attachment_id, storage_key)
        return None
    try:
        return run_cpu(heic_to_jpeg, data)
    except Exception:  # noqa: BLE001 — 깨진 사진은 원본을 그대로 두고 기록만 남긴다
        logger.warning("[heic] 변환 실패 attachment=%s key=%s", attachment_id, storage_key, exc_info=True)
        return None


def _lock_if_unchanged(db: Any, attachment_id: int, storage_key: str) -> Optional[OrderAttachment]:
    """첨부를 잠가 돌려준다. 그 사이 지워졌거나 파일이 바뀌었거나 도면 기록이 이 파일을 쓰기 시작했으면 None 이다."""
    attachment = (
        db.query(OrderAttachment)
        .filter(OrderAttachment.id == int(attachment_id))
        .with_for_update()
        .first()
    )
    if attachment is None or attachment.deleted_at is not None or attachment.storage_key != storage_key:
        return None
    order = db.get(Order, attachment.order_id)
    if order is not None and referenced_keys(db, order.id, order.structured_data, [storage_key],
                                             exclude_attachment_ids=[attachment.id]):
        return None
    return attachment


def _point_to_jpeg(attachment: OrderAttachment, new_key: str, filename: str, size: int) -> None:
    """첨부가 새 JPG 를 가리키게 한다. 작은 그림은 다시 만들도록 비운다."""
    attachment.storage_key = new_key
    attachment.filename = filename
    attachment.file_type = "image"
    attachment.file_size = size
    attachment.thumbnail_key = None


def _add_event(db: Any, attachment: OrderAttachment, old_key: str, now: datetime.datetime) -> OrderEvent:
    """사진을 바꾼 일을 주문 기록에 남긴다."""
    event = OrderEvent(
        order_id=attachment.order_id,
        event_type=_ATTACHMENT_META_UPDATED,
        payload={
            "attachment_id": attachment.id,
            "storage_key": attachment.storage_key,
            "thumbnail_key": None,
            "filename": attachment.filename,
            "category": attachment.category,
            "change": "heic_to_jpeg",
            "converted_from": old_key,
        },
        created_by_user_id=None,
        created_at=now,
    )
    db.add(event)
    db.flush()
    return event


def _queue_old_files(db: Any, attachment: OrderAttachment, event: OrderEvent, old_keys: tuple[Optional[str], ...],
                     now: datetime.datetime) -> None:
    """원본과 옛 작은 그림을 며칠 뒤에 지우도록 줄 세운다."""
    for old in old_keys:
        if not old:
            continue
        enqueue_side_effect(
            db,
            source_domain="ORDER_EVENT",
            source_id=event.id,
            effect_type=_STORAGE_DELETE,
            payload={"object_key": old, "order_id": attachment.order_id, "attachment_id": attachment.id},
            dedupe_key=f"attachment:{attachment.id}:{old}",
            available_at=now + ATTACHMENT_PURGE_GRACE,
            now=now,
        )


def _undo(db: Any, storage: Any, new_key: Optional[str]) -> None:
    """바꾸던 것을 되돌린다. 이미 올린 새 JPG 는 아무도 쓰지 않으니 바로 지운다."""
    try:
        db.rollback()
    except Exception:  # noqa: BLE001 — 되돌리기가 안 돼도 올린 파일은 치워야 한다
        logger.warning("[heic] rollback 실패", exc_info=True)
    if new_key:
        storage.delete_file(new_key)


def _swap_file(db: Any, storage: Any, attachment_id: int, storage_key: str,
               jpeg: bytes) -> tuple[str, Optional[str]]:
    """새 JPG 를 올리고 첨부를 갈아 끼운다. 결과와 새 저장 열쇠를 돌려준다."""
    new_key: Optional[str] = None
    try:
        attachment = _lock_if_unchanged(db, attachment_id, storage_key)
        if attachment is None:
            db.rollback()
            return SKIPPED, None
        folder = storage_key.rsplit("/", 1)[0] if "/" in storage_key else "uploads"
        new_filename = _jpeg_filename_for(attachment.filename)
        new_key = _upload_jpeg(storage, jpeg, new_filename, folder)
        if not new_key:
            db.rollback()
            logger.warning("[heic] JPEG 업로드 실패 attachment=%s", attachment_id)
            return FAILED, None

        old_thumb = attachment.thumbnail_key
        _point_to_jpeg(attachment, new_key, new_filename, len(jpeg))
        now = _now()
        event = _add_event(db, attachment, storage_key, now)
        _queue_old_files(db, attachment, event, (storage_key, old_thumb), now)
        db.commit()
    except Exception:  # noqa: BLE001 — 무엇이 잘못돼도 원본이 붙은 첨부를 그대로 둔다
        _undo(db, storage, new_key)
        logger.exception("[heic] 첨부 갱신 실패 attachment=%s", attachment_id)
        return FAILED, None
    return CONVERTED, new_key


def convert_order_attachment_heic(attachment_id: int, storage_key: str, *, db: Any = None,
                                  storage: Any = None) -> str:
    """첨부 하나의 아이폰 사진을 JPG 로 바꾸고 :data:`CONVERTED` · :data:`SKIPPED` · :data:`FAILED` 가운데 하나를 돌려준다.

    Args:
        attachment_id: 첨부 번호.
        storage_key: 맡길 때의 저장 열쇠. 그 사이 첨부의 파일이 바뀌었으면 손대지 않는다.
        db: 쓸 세션. 주지 않으면 새로 열고 끝나면 닫는다.
        storage: 쓸 저장소. 주지 않으면 회사의 저장소를 쓴다.
    """
    if not attachment_id or not storage_key or not is_heic_filename(storage_key):
        return SKIPPED
    if storage is None:
        storage = get_storage()
    jpeg = _read_as_jpeg(storage, attachment_id, storage_key)
    if jpeg is None:
        return FAILED

    own_session = db is None
    if own_session:
        db = db_session()
    try:
        result, new_key = _swap_file(db, storage, attachment_id, storage_key, jpeg)
    finally:
        if own_session:
            db.close()
            db_session.remove()
    if new_key is None:
        return result

    try:
        invalidate_dashboard_families(*ATTACHMENT_DASHBOARD_FAMILIES)
    except Exception:  # noqa: BLE001 — 현황판 캐시를 못 비워도 사진은 이미 바뀌었다
        logger.warning("[heic] 캐시 무효화 실패", exc_info=True)
    schedule_order_attachment_thumbnail_generation(int(attachment_id), new_key)
    return result


def _run_in_thread(attachment_id: int, storage_key: str) -> None:
    """이 서버의 뒷일로 사진을 바꾼다."""
    try:
        convert_order_attachment_heic(attachment_id, storage_key)
    except Exception:  # noqa: BLE001 — 뒷일의 오류는 받아 줄 곳이 없어 기록만 남긴다
        logger.exception("[heic] 백그라운드 변환 오류 attachment=%s", attachment_id)


def schedule_order_attachment_heic_conversion(attachment_id: int, storage_key: str) -> None:
    """사진 바꾸기를 대기열에 맡긴다. 대기열이 안 되면 이 서버의 뒷일로 돌린다."""
    if not attachment_id or not storage_key:
        return
    try:
        if enqueue_heic_conversion(attachment_id, storage_key):
            return
    except Exception:  # noqa: BLE001 — 대기열이 어떻게 고장 나도 아래에서 대신 돌린다
        logger.warning("[heic] enqueue 실패 — ThreadPool 로 돌림", exc_info=True)
    try:
        _executor.submit(_run_in_thread, int(attachment_id), storage_key)
    except Exception:  # noqa: BLE001 — 맡기지 못해도 올리기는 끝나야 한다
        logger.exception("[heic] 예약 실패 attachment=%s", attachment_id)


def schedule_order_attachment_post_upload(attachment_id: int, storage_key: str) -> None:
    """다 올린 뒤에 할 일을 맡긴다. 아이폰 사진이면 JPG 로 바꾸고, 아니면 작은 그림만 만든다."""
    if is_heic_filename(storage_key):
        schedule_order_attachment_heic_conversion(attachment_id, storage_key)
        return
    schedule_order_attachment_thumbnail_generation(attachment_id, storage_key)
