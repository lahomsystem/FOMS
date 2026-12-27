"""화면이 저장소로 바로 올릴 자리를 만들고, 다 올린 파일을 주문의 첨부로 적는다."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import timedelta
from typing import Any

from foms.areas.attachments.schemas.categories import allowed_erp_attachment_file
from foms.areas.attachments.schemas.shape import resolve_attachment_category
from foms.areas.attachments.schemas.upload_keys import category_upload_allowed, parse_upload_folder, validate_upload_key
from foms.areas.attachments.schemas.upload_policy import DIRECT_UPLOAD_ALLOWED_CONTENT_TYPES
from foms.areas.attachments.schemas.upload_request import (
    NOT_ALLOWED,
    WRONG_FILE,
    UploadRefused,
    drawing_folder_for,
    is_file_size,
    read_item_index,
)
from foms.areas.attachments.service.drawing_upload_guard import ACK_FIELD
from foms.areas.attachments.service.heic import schedule_order_attachment_post_upload
from foms.areas.attachments.service.shape import get_erp_media_max_size
from foms.areas.attachments.service.upload import (
    StoredFile,
    after_save,
    as_log_to_attach,
    check_drawing_final,
    order_to_attach,
    place_in_group,
    read_details,
    save_attachment,
)
from foms.core.clock import now_utc_naive
from foms.core.files import get_storage
from foms.services.error_logging import log_handled_exception
from foms.services.production.inspect_photos import is_inspect_photo_key
from models import Order, OrderAttachment

#: 받은 주소로 올릴 수 있는 시간(초).
_URL_SECONDS = 900


# 올릴 자리 만들기


def _checked_folder(db: Any, find_user: Callable[[], Any], data: Mapping, folder: Any) -> tuple[str, str]:
    """올릴 폴더와 첨부의 종류. 올려도 되는지 먼저 확인해야 주인 없는 파일이 저장소에 남지 않는다."""
    ok, order_id, folder, category, error = parse_upload_folder(drawing_folder_for(folder, data.get("category")))
    if not ok:
        raise UploadRefused(error)
    user = find_user()
    if not category_upload_allowed(user, category):
        raise UploadRefused(NOT_ALLOWED, 403)
    if category == "drawing" and order_id:
        order = db.query(Order).filter(Order.id == order_id).first()
        if order is not None:  # 없는 주문은 다 올린 뒤에 거절한다.
            check_drawing_final(user, order, category, data.get(ACK_FIELD))
    return folder, category


def _expires_at() -> str:
    return f"{(now_utc_naive() + timedelta(seconds=_URL_SECONDS)).isoformat()}Z"


def open_session(db: Any, find_user: Callable[[], Any], data: Mapping) -> dict[str, Any]:
    """파일 하나를 올릴 주소. 화면은 여기 적힌 ``content_type`` 그대로 올려야 한다."""
    filename, size, folder = data.get("filename"), data.get("size", 0), data.get("folder", "")
    if not filename or not is_file_size(size) or not folder:
        raise UploadRefused("filename, size, folder 필수가 필요합니다.")
    filename = str(filename)
    folder, category = _checked_folder(db, find_user, data, folder)

    storage = get_storage()
    key = storage.generate_direct_upload_key(filename, folder)
    content_type = storage._get_content_type(filename)
    if content_type not in DIRECT_UPLOAD_ALLOWED_CONTENT_TYPES:
        raise UploadRefused(WRONG_FILE)
    upload_url = storage.generate_presigned_put_url(key, content_type, expires_in=_URL_SECONDS)
    if upload_url is None:
        raise UploadRefused("Direct upload는 R2/S3 환경에서만 사용 가능합니다.")
    if not upload_url:
        raise UploadRefused("Presigned URL 생성 실패", 500)

    max_size = get_erp_media_max_size(filename)
    if size > max_size:
        raise UploadRefused(f"파일 크기가 너무 큽니다. 최대 {max_size / (1024 * 1024):.0f}MB")
    if not allowed_erp_attachment_file(filename, category):
        raise UploadRefused(WRONG_FILE)
    return {"upload_url": upload_url, "key": key, "content_type": content_type, "expires_at": _expires_at()}


def _session_in_batch(storage: Any, folder: str, category: str, asked: Mapping, expires_at: str) -> dict | None:
    """여러 파일 가운데 하나를 올릴 주소. 올릴 수 없는 파일이면 None."""
    filename, size, client_id = asked.get("filename"), asked.get("size", 0), asked.get("client_id")
    if not filename or not is_file_size(size):
        return None
    if size > get_erp_media_max_size(filename) or not allowed_erp_attachment_file(filename, category):
        return None
    key = storage.generate_direct_upload_key(filename, folder)
    content_type = storage._get_content_type(filename)
    if content_type not in DIRECT_UPLOAD_ALLOWED_CONTENT_TYPES:
        return None
    upload_url = storage.generate_presigned_put_url(key, content_type, expires_in=_URL_SECONDS)
    if not upload_url:
        return None
    session = {"filename": filename, "upload_url": upload_url, "key": key, "content_type": content_type,
               "expires_at": expires_at}
    if client_id and isinstance(client_id, str) and len(client_id) <= 128:
        session["client_id"] = client_id
    return session


def open_sessions(db: Any, find_user: Callable[[], Any], data: Mapping) -> list[dict[str, Any]]:
    """파일 여럿을 올릴 주소. 올릴 수 없는 파일은 빼고 준다."""
    files = data.get("files", [])
    if not files or not isinstance(files, list):
        raise UploadRefused("files 리스트가 필요합니다.")
    folder, category = _checked_folder(db, find_user, data, data.get("folder", ""))
    storage = get_storage()
    expires_at = _expires_at()
    sessions = (_session_in_batch(storage, folder, category, asked, expires_at) for asked in files)
    return [session for session in sessions if session]


# 다 올린 뒤 적기


def _checked_key(find_user: Callable[[], Any], order_id: int, key: str) -> tuple[Any, str]:
    """그 주문의 폴더에 올린 파일인지, 거기에 올려도 되는 사람인지 보고 올린 사람과 폴더가 가리키는 종류를 돌려준다."""
    ok, category, error = validate_upload_key(key, order_id)
    if not ok:
        raise UploadRefused(error)
    user = find_user()
    if not category_upload_allowed(user, category):
        raise UploadRefused(NOT_ALLOWED, 403)
    return user, category


def _told_size(raw: Any, filename: str) -> int | None:
    """화면이 알려 준 파일 크기. 읽을 수 없거나 올릴 수 있는 크기를 벗어나면 None."""
    if raw is None:
        return None
    try:
        size = int(raw)
    except (TypeError, ValueError):
        return None
    return size if 0 <= size <= get_erp_media_max_size(filename) else None


def _stored_size(storage: Any, key: str) -> int:
    """저장소에 물어본 파일 크기. 알 수 없으면 0."""
    if storage.storage_type not in ("r2", "s3"):
        return 0
    try:
        return storage.client.head_object(Bucket=storage.bucket_name, Key=key).get("ContentLength", 0)
    except Exception:  # noqa: BLE001 — 크기를 몰라도 첨부는 적는다
        log_handled_exception("direct_upload head_object size")
        return 0


def attach_uploaded_file(
    db: Any, order_id: int, data: Mapping, *, find_user: Callable[[], Any], actor_id: int | None,
) -> tuple[Order, OrderAttachment]:
    """화면이 저장소에 다 올린 파일을 주문의 첨부로 적는다."""
    key, filename = data.get("key"), data.get("filename")
    category = resolve_attachment_category("", data.get("category", "measurement"))
    details = read_details(data, category, read_item_index(data.get("item_index")))
    if not key or not filename:
        raise UploadRefused("key, filename 필수가 필요합니다.")
    key, filename = str(key), str(filename)
    user, folder_category = _checked_key(find_user, order_id, key)

    storage = get_storage()
    if not storage.object_exists(key):
        raise UploadRefused("업로드된 파일을 찾을 수 없습니다. 먼저 PUT으로 업로드하세요.", 404)
    if not allowed_erp_attachment_file(filename, category):
        raise UploadRefused(WRONG_FILE)
    order = order_to_attach(db, order_id)
    if is_inspect_photo_key(db, key):  # 첨부가 되면 첨부를 지울 때 검수 사진까지 사라진다.
        raise UploadRefused("검수 사진은 첨부로 등록할 수 없습니다.")
    check_drawing_final(user, order, folder_category, details.drawing_ack)
    as_log_id = as_log_to_attach(db, order, details, user)
    sort_order = place_in_group(db, order_id, details, as_log_id)

    file_type = storage.get_file_type(filename)
    size = _told_size(data.get("size"), filename)
    stored = StoredFile(filename, file_type, _stored_size(storage, key) if size is None else size, key)
    attachment = save_attachment(
        db, order_id, stored, details, as_log_id=as_log_id, sort_order=sort_order, actor_id=actor_id)
    after_save(db, order, attachment, details)
    if file_type == "image" and attachment.storage_key and not attachment.thumbnail_key:
        schedule_order_attachment_post_upload(attachment.id, attachment.storage_key)
    return order, attachment
