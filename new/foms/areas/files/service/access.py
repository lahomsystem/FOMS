"""이 사람이 이 파일을 열어도 되는지 가리고, 열어 본 기록을 남긴다."""

from __future__ import annotations

import posixpath

from sqlalchemy import or_

from foms.core.db import get_db
from foms.services import audit_writer
from foms.services.attachment_visibility import include_deleted
from foms.services.files.list_thumb import LIST_THUMB_PREFIX, MID_THUMB_PREFIX
from foms.services.orders.order_mutation_policy import user_can_read_order
from models import Order, OrderAttachment, ProductionInspectPhoto

_ACCESS_DENIED_MSG = "이 파일에 접근할 권한이 없습니다."
FILE_NOT_FOUND_MSG = "파일을 찾을 수 없습니다."

#: 열람 기록에 적는 종류 이름. 저장된 옛 기록과 같은 글자여야 한다.
ACTION_FILE_VIEW = "FILE_VIEW"
ACTION_FILE_DOWNLOAD = "FILE_DOWNLOAD"


def _user_id(user) -> int | None:
    try:
        return int(getattr(user, "id", None))
    except (TypeError, ValueError):
        return None


def _deny_order_scope(user, order_id: int):
    """이 주문을 볼 수 없는 사람이면 거절 값을 돌려준다."""
    order = get_db().query(Order).filter(Order.id == order_id).first()
    if not user_can_read_order(user, order):
        return 403, _ACCESS_DENIED_MSG
    return None


def _deny_draft_scope(user, owner_id: int):
    """쓰다 만 주문의 임시 파일은 올린 사람과 관리자 · 팀장만 연다."""
    role = (getattr(user, "role", None) or "").strip().upper()
    if owner_id == _user_id(user) or role in ("ADMIN", "MANAGER"):
        return None
    return 403, _ACCESS_DENIED_MSG


def _deny_deleted_attachment(storage_key: str):
    """지운 첨부나 지운 검수 사진의 파일이면 404 로 막는다.

    파일은 지운 뒤에도 유예 기간 동안 저장소에 남아 있다. 보통 조회에는 지운 줄이 나오지 않으므로
    여기서는 지운 줄까지 직접 찾는다.
    """
    row = (
        include_deleted(
            get_db()
            .query(OrderAttachment.id)
            .filter(
                OrderAttachment.deleted_at.isnot(None),
                or_(OrderAttachment.storage_key == storage_key,
                    OrderAttachment.thumbnail_key == storage_key),
            )
        )
        .first()
    )
    if row is not None or _is_deleted_inspect_photo(storage_key):
        return 404, FILE_NOT_FOUND_MSG
    return None


def _is_deleted_inspect_photo(storage_key: str) -> bool:
    """지운 최종 검수 사진(또는 그 작은 그림)의 key 인지 — 파일이 유예 기간에 남아 있어도 열리지 않게 한다."""
    folder, _, name = storage_key.rpartition("/")
    if not folder.endswith("/production"):
        return False  # 검수 사진은 이 폴더에만 있다 — 다른 파일은 쿼리를 더 하지 않는다
    keys = {storage_key}
    for prefix in (LIST_THUMB_PREFIX, MID_THUMB_PREFIX):
        if name.startswith(prefix):
            keys.add(f"{folder}/{name[len(prefix):].removesuffix('.jpg')}")
    return (get_db().query(ProductionInspectPhoto.id)
            .filter(ProductionInspectPhoto.storage_key.in_(keys), ProductionInspectPhoto.deleted_at.isnot(None))
            .first()) is not None


def _deny_by_attachment_row(user, storage_key: str):
    """주문 폴더에 있지 않은 파일은 첨부 줄이 있을 때만, 그 주문을 볼 수 있는 사람에게 연다."""
    att = (
        get_db()
        .query(OrderAttachment)
        .filter(or_(OrderAttachment.storage_key == storage_key,
                    OrderAttachment.thumbnail_key == storage_key))
        .first()
    )
    if att is None:
        return 403, _ACCESS_DENIED_MSG
    return _deny_order_scope(user, att.order_id)


def _folder_owner(storage_key: str) -> tuple[str, int] | None:
    """``orders/<번호>/…`` · ``order-drafts/<번호>/…`` 이면 (폴더, 번호). 꼴이 다르면 ``None``."""
    if not storage_key or posixpath.normpath(storage_key) != storage_key or storage_key.startswith(("..", "/")):
        return None
    parts = storage_key.split("/")
    if len(parts) < 2 or not parts[1].isdigit() or parts[0] not in ("orders", "order-drafts"):
        return None
    return parts[0], int(parts[1])


def deny_file_access(user, storage_key: str):
    """이 사람이 이 파일을 열 수 없으면 ``(답 번호, 안내 글)``, 열어도 되면 ``None``.

    어느 주문의 파일인지 알 수 없는 열쇠는 열어 주지 않는다.
    """
    if user is None or getattr(user, "is_active", None) is False:
        return 403, _ACCESS_DENIED_MSG
    raw = (storage_key or "").strip()
    owner = _folder_owner(raw)
    if owner is None:
        return _deny_by_attachment_row(user, raw)
    folder, owner_id = owner
    if folder == "order-drafts":
        return _deny_draft_scope(user, owner_id)
    # 지운 파일인지는 권한을 본 뒤에 알린다. 볼 수 없는 사람에게 '지워졌다'를 알려 주지 않는다.
    return _deny_order_scope(user, owner_id) or _deny_deleted_attachment(raw)


def _order_id_from_key(storage_key: str) -> int | None:
    """``orders/<번호>/…`` 에서 주문 번호를 꺼낸다. 다른 폴더면 ``None``."""
    parts = (storage_key or "").split("/")
    if len(parts) >= 2 and parts[0] == "orders" and parts[1].isdigit():
        return int(parts[1])
    return None


def record_file_access(
    action: str,
    storage_key: str,
    *,
    user,
    ip: str | None,
    user_agent: str | None,
    dedupe_window_seconds: float | None = None,
) -> None:
    """파일을 연 기록 한 줄을 따로 저장한다. 기록에 실패해도 파일은 그대로 나간다.

    ``dedupe_window_seconds`` 를 주면 그 시간 안에 같은 사람이 같은 파일을 다시 연 것은 남기지 않는다.
    """
    audit_writer.record_file_access(
        action,
        storage_key=storage_key,
        user_id=_user_id(user) if user is not None else None,
        ip=ip,
        user_agent=user_agent,
        order_id=_order_id_from_key(storage_key),
        dedupe_window_seconds=dedupe_window_seconds,
    )
