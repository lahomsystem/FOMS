"""주문의 첨부 목록을 만들고, 첨부를 이름으로 찾는다."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from foms.areas.attachments.service.shape import serialize_attachment
from foms.core.clock import format_datetime_kst
from foms.core.files import file_download_url, file_view_url
from foms.services.attachment_visibility import include_deleted
from foms.services.construction.done_photos import mark_signatures
from foms.services.drawing_confirm_cleanup import (
    exclude_superseded_drawing_rows,
    is_superseded_drawing_row,
    superseded_drawing_keys,
)
from foms.services.orders.as_upload_anchor import mark_reception_photos
from foms.services.production.drawing_notes_read import annotate_production_old
from models import Order, OrderAttachment


@dataclass(frozen=True)
class ListFilters:
    """첨부 목록에서 고를 것. ``has_item`` 이 참이고 ``item_index`` 가 None 이면 품목에 안 이은 첨부만 고른다."""

    category: str | None
    has_item: bool
    item_index: int | None
    with_deleted: bool
    with_superseded: bool


@dataclass(frozen=True)
class SearchTerms:
    """첨부 찾기에 넣은 말과 쪽 번호. 빈 글자는 거르지 않는다는 뜻이다."""

    text: str
    category: str
    file_type: str
    order_id: str
    page: int
    per_page: int


def _annotate_drawing_final_rank(attachments: list, items: list[dict], structured_data: Any) -> None:
    """도면팀이 전달한 최종 도면에 순번을 싣는다. 최종 도면이 없는 주문은 그대로 둔다."""
    sd = structured_data if isinstance(structured_data, dict) else {}
    rank_by_key: dict[str, int] = {}
    for entry in sd.get("drawing_current_files") or []:
        key = str((entry or {}).get("key") or "").strip() if isinstance(entry, dict) else ""
        if key and key not in rank_by_key:
            rank_by_key[key] = len(rank_by_key) + 1
    if not rank_by_key:
        return
    for attachment, item in zip(attachments, items):
        if str(getattr(attachment, "category", "") or "").strip().lower() != "drawing":
            continue
        item["drawing_final_total"] = len(rank_by_key)
        rank = rank_by_key.get(str(getattr(attachment, "storage_key", "") or "").strip())
        if rank:
            item["drawing_final_rank"] = rank


def _mark_superseded(attachments: list, items: list[dict], structured_data: Any) -> None:
    """바뀌기 전 도면을 표시하고 지우기를 막는다. 전달 이력과 비교 화면이 그 파일을 아직 쓴다."""
    old_keys = superseded_drawing_keys(structured_data)
    for attachment, item in zip(attachments, items):
        item["is_superseded"] = is_superseded_drawing_row(attachment, old_keys)
        if item["is_superseded"]:
            item["can_delete"] = False


def _listed_rows(db: Any, order: Order, filters: ListFilters) -> list[OrderAttachment]:
    """고른 첨부를 새것부터. 바뀌기 전 도면은 따로 달라고 할 때만 넣는다."""
    query = db.query(OrderAttachment).filter(OrderAttachment.order_id == order.id)
    if filters.with_deleted:
        query = include_deleted(query)
    elif not filters.with_superseded:
        query = exclude_superseded_drawing_rows(query, {order.id: order.structured_data})
    if filters.category:
        query = query.filter(OrderAttachment.category == filters.category)
    if filters.has_item:
        if filters.item_index is None:
            query = query.filter(OrderAttachment.item_index.is_(None))
        else:
            query = query.filter(OrderAttachment.item_index == filters.item_index)
    return query.order_by(OrderAttachment.created_at.desc()).all()


def list_attachments(db: Any, order: Order, user: Any, filters: ListFilters) -> list[dict]:
    """주문의 첨부 목록을 화면에 줄 모양으로 만든다."""
    attachments = _listed_rows(db, order, filters)
    items = [serialize_attachment(attachment, order=order, user=user) for attachment in attachments]
    _annotate_drawing_final_rank(attachments, items, order.structured_data)
    annotate_production_old(db, order, attachments, items)
    if filters.category == "construction":
        mark_signatures(db, order, items)
    elif filters.category == "as":
        mark_reception_photos(order.structured_data, items)
    if filters.with_superseded:
        _mark_superseded(attachments, items, order.structured_data)
    return items


def _found_item(attachment: OrderAttachment) -> dict:
    """찾은 첨부 한 줄."""
    storage_key = str(attachment.storage_key or "")
    thumbnail_key = str(attachment.thumbnail_key) if attachment.thumbnail_key is not None else ""
    return {
        "id": attachment.id,
        "order_id": attachment.order_id,
        "filename": attachment.filename,
        "file_type": attachment.file_type,
        "category": attachment.category or "measurement",
        "item_index": attachment.item_index,
        "file_size": attachment.file_size,
        "storage_key": storage_key,
        "key": storage_key,
        "thumbnail_key": thumbnail_key or None,
        "view_url": file_view_url(storage_key) if storage_key else "",
        "download_url": file_download_url(storage_key) if storage_key else "",
        "thumbnail_view_url": file_view_url(thumbnail_key) if thumbnail_key else None,
        "created_at": format_datetime_kst(attachment.created_at) if attachment.created_at is not None else None,
        "user_id": attachment.user_id,
    }


def search_attachments(db: Any, terms: SearchTerms) -> dict:
    """지우지 않은 주문의 첨부를 찾아 한 쪽만 돌려준다."""
    query = db.query(OrderAttachment).join(Order, OrderAttachment.order_id == Order.id)
    query = query.filter(Order.status != "DELETED", Order.deleted_at.is_(None))
    if terms.text:
        query = query.filter(OrderAttachment.filename.ilike(f"%{terms.text}%"))  # perf-ok: 가끔 쓰는 찾기이고 한 쪽만 읽음
    if terms.category:
        query = query.filter(OrderAttachment.category == terms.category)
    if terms.file_type:
        query = query.filter(OrderAttachment.file_type == terms.file_type)
    if terms.order_id and terms.order_id.isdigit():
        query = query.filter(OrderAttachment.order_id == int(terms.order_id))

    total_count = query.count()
    attachments = (
        query.order_by(OrderAttachment.created_at.desc())
        .offset((terms.page - 1) * terms.per_page)
        .limit(terms.per_page)
        .all()
    )
    return {
        "total_count": total_count,
        "page": terms.page,
        "per_page": terms.per_page,
        "total_pages": (total_count + terms.per_page - 1) // terms.per_page,
        "attachments": [_found_item(attachment) for attachment in attachments],
    }
