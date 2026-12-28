"""Background thumbnail jobs for ERP order attachments."""

from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor

from db import db_session
from models import OrderAttachment
from foms.services.storage import get_storage
from foms.services.error_logging import log_handled_exception
from foms.services.files.list_thumb import LIST_THUMB_SIZES
from foms.services.files.list_thumb_schedule import schedule_list_thumb

__all__ = ["schedule_order_attachment_thumbnail_generation"]

_thumb_workers_raw = os.environ.get("ORDER_ATTACHMENT_THUMBNAIL_WORKERS", "2")
try:
    _thumb_workers = int(_thumb_workers_raw or 2)
except (TypeError, ValueError):
    _thumb_workers = 2
_thumb_workers = max(1, min(_thumb_workers, 4))
_thumbnail_executor = ThreadPoolExecutor(max_workers=_thumb_workers)


def _generate_order_attachment_thumbnail_background(attachment_id: int, storage_key: str) -> None:
    """Generate and persist a thumbnail for a stored order attachment."""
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
    except Exception as exc:
        print(f"[OrderAttachmentThumbnail] background generation error: {exc}")


def _schedule_list_thumbs_now(storage_key: str) -> None:
    """올린 순간 목록 작은 그림(320) · 창 중간 그림(640)을 워커에 미리 맡긴다.

    처음 여는 사람이 원본(평균 2.4MB)을 받아 화면이 멈추던 것(완료 탭 2026-12-15 운영: 작은 그림 302 의
    79% 가 주문 첨부) — 처음 열 때 만들던 것을 올릴 때로 당긴다. 큐가 막혀도 업로드는 그대로 간다.
    """
    try:
        for size in LIST_THUMB_SIZES:
            schedule_list_thumb(storage_key, size)
    except Exception:
        log_handled_exception("list thumb pre-schedule")


def schedule_order_attachment_thumbnail_generation(attachment_id: int, storage_key: str) -> None:
    """Schedule thumbnail generation through RQ first, then ThreadPool fallback."""
    if not attachment_id or not storage_key:
        return
    _schedule_list_thumbs_now(storage_key)
    try:
        from foms.services.jobs.queue import enqueue_thumbnail_generation

        if enqueue_thumbnail_generation(attachment_id, storage_key):
            return
    except Exception:
        log_handled_exception("thumbnail enqueue")
    try:
        _thumbnail_executor.submit(
            _generate_order_attachment_thumbnail_background,
            int(attachment_id),
            storage_key,
        )
    except Exception as exc:
        print(f"[OrderAttachmentThumbnail] schedule error: {exc}")
