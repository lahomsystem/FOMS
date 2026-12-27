"""올리기 표를 끊고, 다 올린 것을 첨부로 굳힌다."""

from __future__ import annotations

import datetime
import re
import uuid
from typing import Any, Optional

from sqlalchemy.orm import Session

from foms.areas.attachments.queries import upload as rows
from foms.areas.attachments.schemas.categories import allowed_erp_attachment_file, normalize_attachment_category
from foms.areas.attachments.schemas.upload_keys import (
    ALLOWED_UPLOAD_SUBFOLDERS,
    category_upload_allowed,
    validate_upload_key,
)
from foms.areas.attachments.service.shape import get_erp_media_max_size
from foms.core.clock import now_utc_naive
from foms.services.orders.item_identity import resolve_active_item_id
from models import Order, OrderAttachment, UPLOAD_TICKET_TTL_SECONDS, UploadTicket

__all__ = [
    "UploadTicketError",
    "UploadTicketForbidden",
    "complete_ticket",
    "issue_ticket",
]
_TTL = datetime.timedelta(seconds=UPLOAD_TICKET_TTL_SECONDS)
_UNSAFE = re.compile(r"[^A-Za-z0-9._-]+")
_IMAGE_EXTS = frozenset({"jpg", "jpeg", "png", "gif", "webp"})
_VIDEO_EXTS = frozenset({"mp4", "mov", "avi", "mkv", "webm"})


class UploadTicketError(ValueError):
    """올리기 표를 끊거나 끝낼 수 없을 때 낸다. 주문이나 표가 없거나, 열쇠 · 기한 · 파일 꼴 · 크기가 맞지 않을 때다."""


class UploadTicketForbidden(UploadTicketError):
    """올릴 권한이 없을 때 낸다. 화면에는 403 으로 답한다."""


def _file_type(filename: str) -> str:
    """확장자를 보고 그림(image) · 동영상(video) · 그 밖(file)으로 가른다."""
    ext = filename.rsplit(".", 1)[1].lower() if "." in filename else ""
    if ext in _IMAGE_EXTS:
        return "image"
    if ext in _VIDEO_EXTS:
        return "video"
    return "file"


def _normalize_category(category: Optional[str]) -> str:
    """첨부 종류를 정리한다. 모르는 종류는 실측(measurement)으로 본다."""
    return normalize_attachment_category(category) or "measurement"


def _derive_object_key(order_id: int, category: str, filename: str) -> str:
    """저장 열쇠를 서버가 짓는다. 정해진 폴더에 없는 종류는 ``attachments`` 폴더에 넣는다."""
    subfolder = category if category in ALLOWED_UPLOAD_SUBFOLDERS else "attachments"
    safe = _UNSAFE.sub("_", filename).strip("_") or "file"
    return f"orders/{order_id}/{subfolder}/{uuid.uuid4().hex}_{safe}"


def _check_type_size(filename: str, category: str, file_size: int) -> None:
    """올릴 수 있는 파일 꼴이고 크기가 그 꼴의 한도 안인지 확인한다."""
    if not allowed_erp_attachment_file(filename, category):
        raise UploadTicketError(f"허용되지 않은 파일 형식입니다: {filename!r}")
    max_size = get_erp_media_max_size(filename)
    if file_size is None or file_size < 0 or file_size > max_size:
        raise UploadTicketError(
            f"파일 크기가 유효하지 않습니다(0..{max_size}): {file_size!r}")


def _require_auth(user: Any, category: str) -> None:
    """이 종류의 첨부를 올릴 권한이 있는지 확인한다. 로그인하지 않은 사람과 보기 전용 계정은 거절한다."""
    if not category_upload_allowed(user, category):
        raise UploadTicketForbidden("이 업로드를 수행할 권한이 없습니다.")


def _active_item_id(session: Session, order_id: int, item_index: Optional[int]) -> Optional[str]:
    """그 자리에 지금 있는 품목의 번호를 돌려준다. 자리를 주지 않았으면 주문 전체의 첨부라 None 이다."""
    if item_index is None:
        return None
    item_id = resolve_active_item_id(session, order_id, item_index)
    if item_id is None:
        raise UploadTicketError(
            f"주문 {order_id} 의 item_index {item_index} 에 활성 아이템이 없습니다.")
    return item_id


def _new_object_key(order_id: int, category: str, filename: str) -> str:
    """저장 열쇠를 짓고, 다 올렸을 때 거치는 검사를 미리 통과하는지 본다."""
    object_key = _derive_object_key(order_id, category, filename)
    ok_key, _key_category, key_err = validate_upload_key(object_key, order_id)
    if not ok_key:
        raise UploadTicketError(f"server-derived key 검증 실패: {key_err}")
    return object_key


def issue_ticket(
    session: Session,
    *,
    order_id: int,
    filename: str,
    file_size: int,
    user: Any,
    category: Optional[str] = None,
    item_index: Optional[int] = None,
    now: Optional[datetime.datetime] = None,
) -> UploadTicket:
    """파일 하나를 올릴 표를 끊는다. 커밋은 부르는 쪽이 한다.

    Raises:
        UploadTicketForbidden: 이 종류를 올릴 권한이 없을 때.
        UploadTicketError: 주문이나 품목이 없거나, 올릴 수 없는 파일 꼴 · 크기일 때.
    """
    now = now or now_utc_naive()
    cat = _normalize_category(category)
    _require_auth(user, cat)
    if session.get(Order, order_id) is None:
        raise UploadTicketError(f"주문 {order_id} 을(를) 찾을 수 없습니다.")
    item_id = _active_item_id(session, order_id, item_index)
    _check_type_size(filename, cat, file_size)

    ticket = UploadTicket(
        order_id=order_id,
        category=cat,
        item_id=item_id,
        item_index=item_index,
        object_key=_new_object_key(order_id, cat, filename),
        filename=filename,
        file_type=_file_type(filename),
        file_size=int(file_size),
        state="ISSUED",
        issued_by=getattr(user, "id", None),
        row_version=1,
        created_at=now,
        expires_at=now + _TTL,
    )
    session.add(ticket)
    session.flush()
    return ticket


def _finished_attachment(session: Session, ticket: UploadTicket) -> OrderAttachment:
    """이미 끝난 표가 만들어 둔 첨부를 찾는다."""
    attachment = rows.attachment_of_key(session, ticket.object_key)
    if attachment is None:
        raise UploadTicketError(
            f"COMPLETED ticket {ticket.id} 의 첨부를 찾을 수 없습니다(무결성 손상).")
    return attachment


def _check_still_open(ticket: UploadTicket, now: datetime.datetime) -> None:
    """취소되거나 기한이 지난 표면 거절한다."""
    if ticket.state in ("EXPIRED", "CANCELLED"):
        raise UploadTicketError(
            f"ticket {ticket.id} 은(는) {ticket.state} 상태라 확정할 수 없습니다.")
    if now >= ticket.expires_at:
        raise UploadTicketError(f"ticket {ticket.id} 이(가) 만료되었습니다.")


def _lock_target(session: Session, ticket: UploadTicket) -> Order:
    """첨부를 붙일 주문과 품목을 차례로 잠그고, 둘 다 아직 있는지 확인한다."""
    order = rows.lock_order(session, ticket.order_id)
    if order is None:
        raise UploadTicketError(f"주문 {ticket.order_id} 을(를) 찾을 수 없습니다.")
    if ticket.item_id is not None:
        item = rows.lock_item(session, ticket.item_id)
        if item is None or not item.is_active:
            raise UploadTicketError(
                f"ticket {ticket.id} 의 아이템이 은퇴되어 확정할 수 없습니다.")
    return order


def _attachment_from(ticket: UploadTicket, file_size: int) -> OrderAttachment:
    """올리기 표에 적힌 대로 첨부 한 줄을 만든다."""
    return OrderAttachment(
        order_id=ticket.order_id,
        filename=ticket.filename,
        file_type=ticket.file_type,
        category=ticket.category,
        item_index=ticket.item_index,
        item_id=ticket.item_id,
        file_size=file_size,
        storage_key=ticket.object_key,
        thumbnail_key=None,
        user_id=ticket.issued_by,
    )


def complete_ticket(
    session: Session,
    *,
    ticket_id: int,
    object_key: str,
    user: Any,
    file_size: Optional[int] = None,
    now: Optional[datetime.datetime] = None,
) -> tuple[UploadTicket, OrderAttachment]:
    """다 올린 표를 첨부로 굳히고 주문의 판 번호를 하나 올린다. 커밋은 부르는 쪽이 한다.

    이미 끝난 표면 아무것도 바꾸지 않고 처음에 만든 첨부를 돌려준다.
    ``file_size`` 를 주지 않으면 표를 끊을 때 적은 크기로 다시 확인한다.

    Raises:
        UploadTicketForbidden: 이 종류를 올릴 권한이 없을 때.
        UploadTicketError: 표 · 주문 · 품목이 없거나, 열쇠 · 기한 · 파일 꼴 · 크기가 맞지 않을 때.
    """
    now = now or now_utc_naive()
    ticket = rows.lock_ticket(session, ticket_id)
    if ticket is None:
        raise UploadTicketError(f"upload ticket {ticket_id} 을(를) 찾을 수 없습니다.")
    if ticket.state == "COMPLETED":
        return ticket, _finished_attachment(session, ticket)
    _check_still_open(ticket, now)
    _require_auth(user, ticket.category)
    if object_key != ticket.object_key:
        raise UploadTicketError("확정 key 가 발급된 key 와 일치하지 않습니다.")
    effective_size = ticket.file_size if file_size is None else int(file_size)
    _check_type_size(ticket.filename, ticket.category, effective_size)

    order = _lock_target(session, ticket)
    attachment = _attachment_from(ticket, effective_size)
    session.add(attachment)
    order.mutation_version = (order.mutation_version or 0) + 1
    ticket.state = "COMPLETED"
    ticket.completed_at = now
    ticket.row_version = (ticket.row_version or 0) + 1
    session.flush()
    return ticket, attachment
