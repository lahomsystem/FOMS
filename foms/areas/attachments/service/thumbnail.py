"""올린 첨부의 작은 그림 만들기를 뒤에서 돌게 맡긴다."""

from __future__ import annotations

from foms.areas.files.service.list_thumb_schedule import schedule_list_thumb
from foms.core.db import db_session
from foms.core.files import LIST_THUMB_SIZES, get_storage
from foms.core.jobs import enqueue_thumbnail_generation
from foms.services.error_logging import log_handled_exception

# 옛 코드와 함께 쓰는 일꾼 줄이다. 따로 만들면 동시에 도는 수가 두 배가 된다.
from foms.services.order_attachment_thumbnail import _thumbnail_executor
from models import OrderAttachment

__all__ = ["schedule_order_attachment_thumbnail_generation"]


def _save_thumbnail_key(attachment_id: int, thumbnail_key: str) -> None:
    """첨부에 작은 그림이 아직 없을 때만 그 열쇠를 적는다."""
    attachment_db = db_session()
    try:
        attachment = attachment_db.query(OrderAttachment).filter(
            OrderAttachment.id == attachment_id
        ).first()
        if attachment is not None:
            key = getattr(attachment, "thumbnail_key", None)
            if key is None or key == "":
                attachment.thumbnail_key = thumbnail_key
            attachment_db.commit()
    finally:
        attachment_db.close()
        db_session.remove()


def _generate_order_attachment_thumbnail_background(attachment_id: int, storage_key: str) -> None:
    """저장된 첨부의 작은 그림을 만들고 그 열쇠를 첨부에 적는다."""
    if not attachment_id or not storage_key:
        return
    try:
        storage = get_storage()
        result = storage.generate_thumbnail_from_storage_key(storage_key)
        if not result.get("success"):
            return
        thumbnail_key = result.get("thumbnail_key")
        if not thumbnail_key:
            return
        _save_thumbnail_key(attachment_id, thumbnail_key)
    except Exception:  # noqa: BLE001 — 작은 그림을 못 만들어도 첨부는 그대로 쓸 수 있다
        log_handled_exception("[OrderAttachmentThumbnail] background generation error")


def _schedule_list_thumbs_now(storage_key: str) -> None:
    """목록용 작은 그림(320)과 창에 쓰는 중간 그림(640)을 올리자마자 맡긴다.

    처음 여는 사람이 큰 원본을 받느라 기다리지 않게 하려는 것이다. 맡기지 못해도 올리기는 그대로 끝난다.
    """
    try:
        for size in LIST_THUMB_SIZES:
            schedule_list_thumb(storage_key, size)
    except Exception:  # noqa: BLE001 — 맡기지 못해도 올리기는 끝나야 한다
        log_handled_exception("list thumb pre-schedule")


def schedule_order_attachment_thumbnail_generation(attachment_id: int, storage_key: str) -> None:
    """작은 그림 만들기를 대기열에 맡긴다. 대기열이 안 되면 이 서버의 뒷일로 돌린다."""
    if not attachment_id or not storage_key:
        return
    _schedule_list_thumbs_now(storage_key)
    try:
        if enqueue_thumbnail_generation(attachment_id, storage_key):
            return
    except Exception:  # noqa: BLE001 — 대기열이 어떻게 고장 나도 아래에서 대신 돌린다
        log_handled_exception("thumbnail enqueue")
    try:
        _thumbnail_executor.submit(
            _generate_order_attachment_thumbnail_background,
            int(attachment_id),
            storage_key,
        )
    except Exception:  # noqa: BLE001 — 맡기지 못해도 올리기는 끝나야 한다
        log_handled_exception("[OrderAttachmentThumbnail] schedule error")
