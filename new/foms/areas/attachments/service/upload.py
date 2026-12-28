"""서버를 거쳐 온 파일을 저장소에 올리고 주문의 첨부로 적는다. 적는 일은 바로 올리기도 함께 쓴다."""

from __future__ import annotations

import os
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

from foms.areas.attachments.schemas.categories import parse_as_kind
from foms.areas.attachments.schemas.upload_keys import category_upload_allowed
from foms.areas.attachments.schemas.upload_request import (
    NOT_ALLOWED,
    UploadRefused,
    check_file_name,
    read_category,
    read_item_index,
    sent_file,
)
from foms.areas.attachments.service.drawing_upload_guard import ACK_FIELD, drawing_final_ack_block
from foms.areas.attachments.service.events import (
    ATTACHMENT_ADDED,
    emit_attachment_event,
    invalidate_attachment_caches,
)
from foms.areas.attachments.service.shape import (
    bind_as_log_id_for_upload,
    get_erp_media_max_size,
    resolve_as_sort_order,
)
from foms.areas.attachments.service.thumbnail import schedule_order_attachment_thumbnail_generation
from foms.areas.files.service.heic import jpeg_if_heic
from foms.core.files import get_storage
from foms.services.error_logging import log_handled_exception
from foms.services.orders.as_drawing import drawing_starter_may_upload_as_photo
from foms.services.orders.as_upload_anchor import lock_as_upload_anchor
from foms.services.orders.regional_auto_share import TRANSFER_UPLOAD_FIELD, after_drawing_upload, is_transfer_upload
from models import Order, OrderAttachment


@dataclass(frozen=True)
class UploadDetails:
    """파일과 함께 받은 것. ``raw_`` 가 붙은 값은 주문을 읽은 뒤에 확인한다."""

    category: str
    item_index: int | None
    as_kind: str | None
    raw_as_log_id: Any
    raw_sort_order: Any
    drawing_ack: Any
    from_transfer: bool


@dataclass(frozen=True)
class StoredFile:
    """저장소에 올라간 파일."""

    filename: str
    file_type: str
    file_size: int
    storage_key: str


@dataclass(frozen=True)
class CheckedUpload:
    """주문을 읽기 전에 볼 수 있는 것을 모두 확인한 올리기."""

    file: Any
    file_size: int
    details: UploadDetails
    must_be_as_starter: bool


def read_details(sent: Mapping, category: str, item_index: int | None) -> UploadDetails:
    """파일과 함께 받은 값을 모은다."""
    return UploadDetails(
        category=category,
        item_index=item_index,
        as_kind=parse_as_kind(sent.get("as_kind"), category),
        raw_as_log_id=sent.get("as_log_id"),
        raw_sort_order=sent.get("sort_order"),
        drawing_ack=sent.get(ACK_FIELD),
        from_transfer=is_transfer_upload(sent.get(TRANSFER_UPLOAD_FIELD)),
    )


# 바로 올리기와 함께 쓰는 확인과 적기


def order_to_attach(db: Any, order_id: int) -> Order:
    """첨부를 달 주문."""
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise UploadRefused("주문을 찾을 수 없습니다.", 404)
    return order


def check_drawing_final(user: Any, order: Order, category: str | None, ack: Any) -> None:
    """최종 도면이 이미 있는 주문에 도면을 올리는데, 그 안내를 확인하지 않았으면 거절한다."""
    blocked = drawing_final_ack_block(user, order, category, ack)
    if blocked:
        raise UploadRefused(*blocked)


def as_log_to_attach(db: Any, order: Order, details: UploadDetails, user: Any) -> str | None:
    """첨부를 묶을 AS 기록의 번호."""
    ok, as_log_id, error = bind_as_log_id_for_upload(db, order, details.category, details.raw_as_log_id, user)
    if not ok:
        raise UploadRefused(error)
    return as_log_id


def place_in_group(db: Any, order_id: int, details: UploadDetails, as_log_id: str | None) -> int | None:
    """같은 AS 기록의 첨부 가운데 몇째에 놓을지."""
    ok, sort_order, error = resolve_as_sort_order(db, order_id, details.category, as_log_id, details.raw_sort_order)
    if not ok:
        raise UploadRefused(error)
    return sort_order


def save_attachment(
    db: Any, order_id: int, stored: StoredFile, details: UploadDetails, *,
    as_log_id: str | None, sort_order: int | None, actor_id: int | None,
) -> OrderAttachment:
    """첨부 한 줄과 올렸다는 기록을 적고 커밋한다."""
    attachment = OrderAttachment(
        order_id=order_id,
        filename=stored.filename,
        file_type=stored.file_type,
        category=details.category,
        item_index=details.item_index,
        as_log_id=as_log_id,
        sort_order=sort_order,
        as_kind=details.as_kind,
        file_size=stored.file_size,
        storage_key=stored.storage_key,
        user_id=actor_id,
    )
    db.add(attachment)
    emit_attachment_event(db, attachment, ATTACHMENT_ADDED, actor_id=actor_id)
    db.commit()
    return attachment


def after_save(db: Any, order: Order, attachment: OrderAttachment, details: UploadDetails) -> None:
    """직접 올린 도면이면 고객에게 보낼지 관리자에게 묻고, 현황판 캐시를 비운다.

    도면팀이 넘기기 창에서 올린 도면은 넘길 때 따로 처리하므로 묻지 않는다.
    """
    if details.category == "drawing" and not details.from_transfer:
        after_drawing_upload(db, order, [attachment.id])
    invalidate_attachment_caches()
    db.refresh(attachment)


# 서버를 거쳐 올리기


def _must_be_as_starter(user: Any, category: str) -> bool:
    """AS 도면을 시작한 사람인지까지 봐야 하는지. 그 밖에 권한이 없으면 거절한다."""
    if category_upload_allowed(user, category):
        return False
    if category != "as":
        raise UploadRefused(NOT_ALLOWED, 403)
    return True


def _checked_size(file: Any) -> int:
    """파일의 크기. 너무 크면 거절한다."""
    file.seek(0, os.SEEK_END)
    size = file.tell()
    file.seek(0)
    max_size = get_erp_media_max_size(file.filename)
    if size > max_size:
        raise UploadRefused(f"파일 크기가 너무 큽니다. 최대 {max_size / (1024 * 1024):.0f}MB까지 업로드 가능합니다.")
    return size


def check_upload(files: Any, form: Mapping, find_user: Callable[[], Any]) -> CheckedUpload:
    """받은 파일과 값을 확인한다. 아이폰 사진은 JPG 로 바꿔 받는다. 올린 사람은 파일과 종류가 맞을 때만 읽는다."""
    file, heic_error = jpeg_if_heic(sent_file(files))
    if heic_error:
        raise UploadRefused(heic_error)
    category = read_category(form.get("category", "measurement"))
    must_be_as_starter = _must_be_as_starter(find_user(), category)
    item_index = read_item_index(form.get("item_index"))
    check_file_name(file.filename, category)
    return CheckedUpload(
        file=file,
        file_size=_checked_size(file),
        details=read_details(form, category, item_index),
        must_be_as_starter=must_be_as_starter,
    )


def _check_as_starter(user: Any, order: Order, raw_as_log_id: Any) -> None:
    """도면팀은 제가 시작한 AS 도면의 접수 기록에만 사진을 올릴 수 있다."""
    sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    if not drawing_starter_may_upload_as_photo(user, sd, raw_as_log_id):
        raise UploadRefused(NOT_ALLOWED, 403)


def _checked_file_type(storage: Any, filename: str, category: str) -> str:
    """사진 · 영상 · 그 밖의 파일 가운데 무엇인지. 올린 뒤에 거절하면 주인 없는 파일이 남으므로 먼저 본다."""
    file_type = storage.get_file_type(filename)
    if category == "drawing":
        if file_type not in ("image", "video", "file"):
            raise UploadRefused("지원되지 않는 도면 파일 형식입니다.")
    elif file_type not in ("image", "video"):
        raise UploadRefused("이미지/동영상만 업로드 가능합니다.")
    return file_type


def _send_to_storage(storage: Any, order_id: int, upload: CheckedUpload, file_type: str) -> StoredFile:
    """파일을 저장소에 올린다. 도면은 도면 폴더에 두어야 도면을 넘길 때 함께 나간다."""
    folder = "drawing" if upload.details.category == "drawing" else "attachments"
    filename = upload.file.filename
    result = storage.upload_file(upload.file, filename, f"orders/{order_id}/{folder}")
    if not result.get("success"):
        raise UploadRefused("파일 업로드 실패: " + result.get("message", "알 수 없는 오류"), 500)
    return StoredFile(filename, file_type, upload.file_size, result.get("key"))


def _discard_file(storage: Any, key: str | None) -> None:
    """첨부로 적지 못한 파일을 저장소에서 지운다. 지우지 못하면 기록만 남긴다."""
    if not key:
        return
    try:
        storage.delete_file(key)
    except Exception:  # noqa: BLE001 — 파일을 못 지워도 처음 까닭으로 답해야 한다
        log_handled_exception(f"order_routes 올린 파일 지우기 실패: {key}")


def _undo(db: Any) -> None:
    """적다 만 것을 되돌린다."""
    try:
        db.rollback()
    except Exception:  # noqa: BLE001 — 되돌리기가 실패해도 올린 파일은 지워야 한다
        log_handled_exception("order_routes rollback")


def _write_down(
    db: Any, order_id: int, stored: StoredFile, details: UploadDetails, as_log_id: str | None, actor_id: int | None,
) -> tuple[Order, OrderAttachment]:
    """올리는 사이 바뀌었을 수 있으니 주문과 차례를 다시 읽고 첨부로 적는다."""
    order = order_to_attach(db, order_id)
    if details.category == "as":
        lock_as_upload_anchor(db, order_id)  # 함께 올린 두 장이 같은 차례를 받지 않게 한다.
    sort_order = place_in_group(db, order_id, details, as_log_id)
    attachment = save_attachment(
        db, order_id, stored, details, as_log_id=as_log_id, sort_order=sort_order, actor_id=actor_id)
    return order, attachment


def upload_to_order(
    db: Any, order_id: int, upload: CheckedUpload, *, find_user: Callable[[], Any], actor_id: int | None,
) -> tuple[Order, OrderAttachment]:
    """저장소에 올리고 첨부로 적는다. 적지 못하면 올린 파일을 지운다. 올린 사람은 주문이 있을 때만 읽는다."""
    details = upload.details
    order = order_to_attach(db, order_id)
    user = find_user()
    if upload.must_be_as_starter:
        _check_as_starter(user, order, details.raw_as_log_id)
    check_drawing_final(user, order, details.category, details.drawing_ack)
    as_log_id = as_log_to_attach(db, order, details, user)
    place_in_group(db, order_id, details, as_log_id)
    storage = get_storage()
    file_type = _checked_file_type(storage, upload.file.filename, details.category)

    db.commit()  # 저장소에 올리는 동안 DB 연결을 쥐고 있지 않는다.
    stored = _send_to_storage(storage, order_id, upload, file_type)
    try:
        order, attachment = _write_down(db, order_id, stored, details, as_log_id, actor_id)
    except UploadRefused:
        _discard_file(storage, stored.storage_key)
        raise
    except Exception:
        _undo(db)
        _discard_file(storage, stored.storage_key)
        raise

    after_save(db, order, attachment, details)
    if file_type == "image" and stored.storage_key:
        schedule_order_attachment_thumbnail_generation(attachment.id, stored.storage_key)
    return order, attachment
