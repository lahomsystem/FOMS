"""검수 사진을 올린다."""

from __future__ import annotations

import os
import uuid
from typing import Any, Optional

from PIL import Image, UnidentifiedImageError

from foms.areas.production_base.service import inspect_photos as ip
from foms.areas.production_base.service.part_mark_notes import actor_name
from foms.areas.production_base.service.part_mark_write import (
    NOT_FOUND_MESSAGE,
    MarkRefusal,
    check_order,
    current_entry,
)
from foms.areas.production_base.service.part_marks_query import order_marks
from foms.areas.production_marks.queries.event_trail import add_event_and_audit
from foms.areas.production_marks.schemas.inspect_photo_write import (
    _FORMATS,
    ADDED_EVENT,
    FORBIDDEN_MESSAGE,
    MADE_ADD_MESSAGE,
    NOT_IMAGE_MESSAGE,
    NOT_STARTED_MESSAGE,
    PHOTO_GONE_MESSAGE,
    UPLOAD_FAILED_MESSAGE,
    PhotoJob,
    logger,
)
from foms.core.files import get_storage
from foms.services.datetime_kst import now_utc_naive
from foms.services.files.heic_convert import full_size_jpeg_if_heic
from foms.services.orders.drawing_factory import sheet_factory
from foms.services.orders.drawing_fix import fix_ident
from foms.services.orders.order_mutation_policy import user_can_read_order
from foms.services.orders.revision import lock_order_row
from models import Order, ProductionInspectPhoto


def alive_order(user: Any, order: Optional[Order]) -> Order:
    """지워지지 않은 ERP 주문이고 이 사람이 볼 수 있으면 그대로 돌려주고, 아니면 404 로 거절한다."""
    if (order is None or order.status == "DELETED" or order.deleted_at is not None or not order.is_erp_order
            or not user_can_read_order(user, order)):
        raise MarkRefusal(404, "NOT_FOUND", NOT_FOUND_MESSAGE)
    return order


def _check_add(db: Any, user: Any, job: PhotoJob, *, lock: bool) -> tuple[Order, dict[str, Any], int]:
    """올려도 되는지 — ``(주문, 지금 확정 도면, 공장)``. 잠그는 길과 안 잠그는 길의 거절이 같다."""
    order = (lock_order_row(db, job.order_id) if lock
             else db.query(Order).filter(Order.id == job.order_id).populate_existing().first())
    alive_order(user, order)
    check_order(order)
    entry = current_entry(order, job.key)
    sd = order.structured_data or {}
    factory = sheet_factory(sd, entry)
    if not ip.is_inspector(user, factory):
        raise MarkRefusal(403, "FORBIDDEN", FORBIDDEN_MESSAGE)
    if ip.sheet_made(sd, job.key, factory):
        raise MarkRefusal(409, "ALREADY_MADE", MADE_ADD_MESSAGE)
    if not ip.inspect_started(sd, job.key, order_marks(db, job.order_id)):
        raise MarkRefusal(409, "INSPECT_NOT_STARTED", NOT_STARTED_MESSAGE)
    return order, entry, factory


def _image_ext(file: Any) -> str:
    """파일을 열어 본 그림 종류의 확장자(그림이 아니면 400). 이름은 믿지 않는다. 읽던 자리는 처음으로 돌린다."""
    try:
        file.stream.seek(0)
        with Image.open(file.stream) as image:
            ext = _FORMATS.get(image.format or "")
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        ext = None
    file.stream.seek(0)
    if ext is None:
        raise MarkRefusal(400, "NOT_AN_IMAGE", NOT_IMAGE_MESSAGE)
    return ext


def _store(job: PhotoJob) -> tuple[str, str, int]:
    """파일 검사 · HEIC 변환 · 저장소 올리기 — ``(저장 key, 원래 이름, 크기)``."""
    original = os.path.basename(str(job.file.filename or "").replace("\\", "/")) or "photo"
    file, error = full_size_jpeg_if_heic(job.file)
    if error:
        raise MarkRefusal(400, "NOT_AN_IMAGE", error)
    ext = _image_ext(file)
    file.stream.seek(0, os.SEEK_END)
    size = file.stream.tell()
    file.stream.seek(0)
    result = get_storage().upload_file(file, f"inspect_{uuid.uuid4().hex[:12]}.{ext}", f"orders/{job.order_id}/production")
    key = result.get("key") if isinstance(result, dict) and result.get("success") else None
    if not key:
        raise MarkRefusal(500, "SAVE_FAILED", UPLOAD_FAILED_MESSAGE)
    job.uploaded.append(key)
    return key, original[-255:], size


def drawing_number(sd: Any, key: str) -> int:
    """지금 확정 도면에서 몇 번째 도면인지. 없으면 0 이다."""
    return next((n for n, entry in enumerate(ip.current_entries(sd), 1) if entry["key"] == key), 0)


def _already_added(row: ProductionInspectPhoto) -> dict[str, Any]:
    if row.deleted_at is not None:
        raise MarkRefusal(409, "PHOTO_GONE", PHOTO_GONE_MESSAGE)
    return {"photo": ip.photo_view(row)}


def add_photo(db: Any, user: Any, job: PhotoJob) -> dict[str, Any]:
    """검수 사진 한 장을 올린다. 커밋은 부르는 쪽이 한다. 같은 요청이 또 오면 먼저 올린 사진을 돌려준다.

    Returns:
        ``{"photo": …}``. 안에 든 값은 ``inspect_photos.photo_view`` 가 만든다.

    Raises:
        MarkRefusal: 올릴 수 없는 까닭.
    """
    done = ip.find_upload(db, job.order_id, int(user.id), job.token)
    if done is not None:
        return _already_added(done)
    _check_add(db, user, job, lock=False)
    db.rollback()
    storage_key, filename, size = _store(job)
    order, entry, factory = _check_add(db, user, job, lock=True)
    done = ip.find_upload(db, job.order_id, int(user.id), job.token)
    if done is not None:  # 같은 요청 둘이 나란히 왔다 — 먼저 저장한 것을 답하고 이번 파일은 버린다
        discard_uploads(job)
        return _already_added(done)
    now = now_utc_naive()
    row = ProductionInspectPhoto(order_id=order.id, drawing_ident=fix_ident(entry), drawing_key=job.key, factory=factory,
                                 storage_key=storage_key, filename=filename, file_size=size, created_by_user_id=user.id,
                                 upload_token=job.token or None, created_by_name=actor_name(user), created_at=now)
    db.add(row)
    db.flush()
    number = drawing_number(order.structured_data, job.key)
    add_event_and_audit(db, user, order, ADDED_EVENT,
                     {"photo_id": int(row.id), "drawing_key": job.key, "drawing_no": number, "factory": factory},
                     f"도면 {number} · 검수 사진 1장", now)
    return {"photo": ip.photo_view(row)}


def discard_uploads(job: PhotoJob) -> None:
    """되감은 요청이 저장소에 올린 파일을 바로 지운다."""
    storage = get_storage()
    for key in job.uploaded:
        if storage.delete_file(key) is False:
            logger.warning("[inspect-photo] 저장을 되감은 뒤 파일을 못 지움 order=%s key=%s", job.order_id, key)
    job.uploaded.clear()
