"""쓰다 만 주문에 붙인 파일을 주문으로 옮긴다."""

from __future__ import annotations

import logging
import os
import posixpath
import re
from collections.abc import Iterator
from typing import Any

from sqlalchemy.orm import Session

from foms.api.files.common import allowed_erp_attachment_file, get_erp_media_max_size
from foms.core.files import get_storage
from models import OrderAttachment

_DRAFT_KEY_SAFE = re.compile(r"[^a-zA-Z0-9._-]+")
logger = logging.getLogger("foms.services.order_draft_attachments")  # 운영 기록에 남는 이름을 옛것과 같게 둔다


def sanitize_draft_key_for_storage(draft_key: str) -> str:
    """Return storage-safe draft key segment."""
    cleaned = _DRAFT_KEY_SAFE.sub("_", (draft_key or "").strip())
    return cleaned[:64] or "draft"


def draft_attachment_folder(user_id: int, draft_key: str) -> str:
    """Build storage folder path for wizard draft attachments."""
    safe = sanitize_draft_key_for_storage(draft_key)
    return f"order-drafts/{user_id}/{safe}"


def validate_draft_attachment_upload(filename: str, file_size: int) -> str | None:
    """Return error message when upload is invalid, else None."""
    if not filename:
        return "파일명이 없습니다."
    if not allowed_erp_attachment_file(filename, "measurement"):
        return "허용되지 않은 파일 형식입니다."
    max_size = get_erp_media_max_size(filename)
    if file_size > max_size:
        size_mb = max_size / (1024 * 1024)
        return f"파일 크기가 너무 큽니다. 최대 {size_mb:.0f}MB까지 업로드 가능합니다."
    return None


def is_own_draft_attachment_key(tmp_key: str, user_id: int | None) -> bool:
    """``tmp_key`` 가 부른 사람의 초안 폴더(``order-drafts/<나>/``) 아래의 바른 key 인가.

    마법사 첨부 올리기(:func:`draft_attachment_folder`)가 만드는 key 는 언제나 이 꼴이다. 그 밖의 key — 남의 초안 ·
    다른 주문 파일 · ``..`` 로 폴더를 벗어나는 key — 를 새 주문 첨부 줄로 만들면 남의 파일이 내 주문에 붙는다.
    """
    if user_id is None or not tmp_key:
        return False
    return posixpath.normpath(tmp_key) == tmp_key and tmp_key.startswith(f"order-drafts/{int(user_id)}/")


def iter_item_attachments(items: list[Any]) -> Iterator[tuple[int, dict[str, Any]]]:
    """품목마다 붙은 첨부를 (품목 순번, 첨부) 로 차례대로 내준다. 모양이 틀린 것은 건너뛴다."""
    for item_index, item in enumerate(items):
        if not isinstance(item, dict):
            continue
        attachments = item.get("attachments")
        if not isinstance(attachments, list):
            continue
        for raw in attachments:
            if isinstance(raw, dict):
                yield item_index, raw


def _local_file_size(storage: Any, tmp_key: str) -> int:
    """로컬 저장소에 있는 파일 크기. 로컬 저장소가 아니거나 파일이 없으면 0."""
    if storage.storage_type != "local":
        return 0
    upload_folder = getattr(storage, "upload_folder", None)
    if not upload_folder:
        return 0
    local_path = os.path.join(upload_folder, tmp_key)
    return os.path.getsize(local_path) if os.path.exists(local_path) else 0


def _draft_attachment_row(
    storage: Any, raw: dict[str, Any], *, order_id: int, item_index: int, user_id: int | None
) -> OrderAttachment | None:
    """초안 첨부 하나로 주문 첨부 줄을 만든다. 옮기면 안 되는 것이면 None."""
    tmp_key = str(raw.get("tmp_key") or "").strip()
    filename = str(raw.get("filename") or "").strip()
    if not tmp_key or not filename:
        return None
    if not is_own_draft_attachment_key(tmp_key, user_id):
        logger.warning("초안 폴더 밖 첨부 key 를 승격하지 않음 (order_id=%s, user_id=%s)", order_id, user_id)
        return None
    if not storage.object_exists(tmp_key):
        return None
    file_type = storage.get_file_type(filename)
    if file_type not in ("image", "video"):
        return None
    return OrderAttachment(
        order_id=order_id,
        filename=filename,
        file_type=file_type,
        category="measurement",
        item_index=item_index,
        file_size=_local_file_size(storage, tmp_key),
        storage_key=tmp_key,
        thumbnail_key=None,
        user_id=user_id,
    )


def promote_draft_attachments(
    db: Session,
    *,
    order_id: int,
    items: list[dict[str, Any]],
    user_id: int | None,
) -> None:
    """Create OrderAttachment rows from wizard draft tmp_key references.

    부른 사람의 초안 폴더 밖 key 는 건너뛴다(:func:`is_own_draft_attachment_key`).
    """
    storage = get_storage()
    for item_index, raw in iter_item_attachments(items):
        row = _draft_attachment_row(storage, raw, order_id=order_id, item_index=item_index, user_id=user_id)
        if row is not None:
            db.add(row)
