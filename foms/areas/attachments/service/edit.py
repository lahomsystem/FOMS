"""첨부의 품목 · AS 종류 · 차례를 고친다. 커밋은 부르는 쪽이 한다."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from foms.areas.attachments.service.events import ATTACHMENT_META_UPDATED, emit_attachment_event
from foms.areas.attachments.service.permissions import can_modify_order_attachment, can_reorder_order_attachments
from models import Order, OrderAttachment


@dataclass(frozen=True)
class AttachmentChange:
    """첨부 하나에서 고칠 것. ``has_`` 가 거짓이면 그 칸은 건드리지 않는다."""

    has_item: bool
    item_index: int | None
    has_kind: bool
    as_kind: str | None


def change_refusal(
    user: Any, order: Order | None, attachment: OrderAttachment, change: AttachmentChange,
) -> tuple[str, int] | None:
    """고치면 안 되는 까닭과 답 번호. 고쳐도 되면 None.

    사진과 도면만 바꿀 때는 차례를 바꿀 수 있는 사람도 된다. 남이 올린 AS 첨부를 사무실에서 정리한다.
    """
    kind_only = change.has_kind and not change.has_item
    if not (kind_only and can_reorder_order_attachments(user, order)) and not can_modify_order_attachment(
        user, order, attachment
    ):
        return "첨부파일 수정 권한이 없습니다. (관리자, 해당 주문 담당자, 또는 업로드한 본인만 가능)", 403
    if change.has_kind and attachment.category != "as":
        return "AS 첨부만 사진/도면을 바꿀 수 있습니다.", 400
    return None


def _set_field(db: Any, attachment: OrderAttachment, field: str, value: Any, actor_id: int | None) -> None:
    """칸 하나를 바꾼다. 값이 달라졌을 때만 기록을 남긴다."""
    previous = getattr(attachment, field)
    setattr(attachment, field, value)
    if previous != value:
        emit_attachment_event(
            db, attachment, ATTACHMENT_META_UPDATED, actor_id=actor_id,
            extra={"field": field, "from": previous, "to": value},
        )


def apply_change(db: Any, attachment: OrderAttachment, change: AttachmentChange, *, actor_id: int | None) -> None:
    """품목을 먼저, AS 종류를 다음에 바꾼다."""
    if change.has_item:
        _set_field(db, attachment, "item_index", change.item_index, actor_id)
    if change.has_kind:
        _set_field(db, attachment, "as_kind", change.as_kind, actor_id)


def as_group(db: Any, order_id: int, group_id: str | None) -> list[OrderAttachment]:
    """한 AS 기록에 달린 첨부. ``group_id`` 가 None 이면 어느 기록에도 안 달린 AS 첨부."""
    query = db.query(OrderAttachment).filter(
        OrderAttachment.order_id == order_id,
        OrderAttachment.category == "as",
    )
    if group_id is None:
        query = query.filter(OrderAttachment.as_log_id.is_(None))
    else:
        query = query.filter(OrderAttachment.as_log_id == group_id)
    return query.all()


def save_order(db: Any, ordered: list[OrderAttachment], group_id: str | None, *, actor_id: int | None) -> None:
    """받은 차례대로 번호를 매긴다. 기록은 맨 앞 첨부에 한 번만 남긴다."""
    for index, attachment in enumerate(ordered):
        attachment.sort_order = index
    if ordered:
        emit_attachment_event(
            db, ordered[0], ATTACHMENT_META_UPDATED, actor_id=actor_id,
            extra={"field": "sort_order", "ids": [att.id for att in ordered], "as_log_id": group_id},
        )
