"""주문마다 미리 보일 도면 · 사진을 DB 에서 모은다."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from foms.areas.construction_home.schemas.preview_items import (
    DRAWING_CATEGORIES,
    MAX_PREVIEW_COUNT,
    MEASUREMENT_CATEGORIES,
    is_drawing_file_entry,
    preview_categories,
    preview_item_from_attachment,
    preview_item_from_file_entry,
    url_from_file_entry,
)
from foms.services.drawing_confirm_cleanup import exclude_superseded_drawing_rows
from models import OrderAttachment


def _load_attachments(db: Any, order_id: Any, categories: frozenset[str]) -> list[OrderAttachment]:
    """주문 하나의 첨부를 올린 차례로 읽는다."""
    return (
        db.query(OrderAttachment)
        .filter(
            OrderAttachment.order_id == int(order_id),
            OrderAttachment.category.in_(sorted(categories)),
        )
        .order_by(OrderAttachment.created_at.asc(), OrderAttachment.id.asc())
        .all()
    )


def _drawings_first(attachment: OrderAttachment) -> tuple[int, Any]:
    """도면, 실측 사진, 그 밖의 차례로 세우고 같은 종류끼리는 올린 차례로 세운다."""
    category = (attachment.category or "").strip().lower()
    if category in DRAWING_CATEGORIES:
        bucket = 0
    elif category in MEASUREMENT_CATEGORIES:
        bucket = 1
    else:
        bucket = 2
    return (bucket, attachment.created_at or "")


def _preview_candidates(
    row: dict[str, Any],
    db: Any,
    *,
    drawing_only: bool,
    preloaded_attachments: list[OrderAttachment] | None,
) -> Iterator[dict[str, str] | None]:
    """확정 도면을 먼저, 첨부를 그다음에 하나씩 낸다. 그림이 아닌 것은 None 이다.

    받는 쪽이 도면만으로 다 채우고 멈추면 첨부는 DB 에서 읽지 않는다.
    """
    sd = row.get("structured_data") if isinstance(row.get("structured_data"), dict) else {}
    for entry in sd.get("drawing_current_files") or []:
        if not drawing_only or is_drawing_file_entry(entry):
            yield preview_item_from_file_entry(entry)
    order_id = row.get("id")
    if not order_id:
        return
    attachments = preloaded_attachments
    if attachments is None:
        attachments = _load_attachments(db, order_id, preview_categories(drawing_only=drawing_only))
    for attachment in sorted(attachments, key=_drawings_first):
        yield preview_item_from_attachment(attachment)


def collect_preview_items(
    row: dict[str, Any],
    db: Any,
    *,
    drawing_only: bool = False,
    preloaded_attachments: list[OrderAttachment] | None = None,
) -> list[dict[str, str]]:
    """줄 하나에 미리 보일 그림(작은 그림 · 원본 · 이름)을 모은다. 같은 원본은 한 번만 넣는다.

    ``preloaded_attachments`` 를 주면 첨부를 DB 에서 다시 읽지 않는다. 여러 줄을 만들 때는 한 번에 읽어 넘긴다.
    """
    items: dict[str, dict[str, str]] = {}
    candidates = _preview_candidates(
        row, db, drawing_only=drawing_only, preloaded_attachments=preloaded_attachments
    )
    for item in candidates:
        view = ((item or {}).get("view") or "").strip()
        if not item or not view or view in items:
            continue
        items[view] = {
            "thumb": item.get("thumb") or view,
            "view": view,
            "label": (item.get("label") or "도면").strip() or "도면",
        }
        if len(items) >= MAX_PREVIEW_COUNT:
            break
    return list(items.values())


def count_preview_attachments(
    row: dict[str, Any],
    db: Any,
    *,
    drawing_only: bool = False,
    preloaded_count: int | None = None,
) -> int:
    """미리 볼 수 있는 첨부가 모두 몇 장인지 센다. 줄에 다 못 보인 수(+N)에 쓴다.

    ``preloaded_count`` 를 주면 DB 에서 다시 세지 않는다.
    """
    categories = preview_categories(drawing_only=drawing_only)
    sd = row.get("structured_data") if isinstance(row.get("structured_data"), dict) else {}
    order_id = row.get("id")
    structured_count = len(
        [
            entry
            for entry in (sd.get("drawing_current_files") or [])
            if url_from_file_entry(entry)
            and (not drawing_only or is_drawing_file_entry(entry))
        ]
    )
    if not order_id:
        return structured_count

    if preloaded_count is not None:
        db_count = preloaded_count
    else:
        db_count = (
            db.query(OrderAttachment)
            .filter(
                OrderAttachment.order_id == int(order_id),
                OrderAttachment.category.in_(sorted(categories)),
            )
            .count()
        )
    return max(structured_count, db_count)


def build_construction_preview_attachments_map(
    db: Any, rows: list[dict[str, Any]], *, drawing_only: bool = False
) -> dict[int, list[OrderAttachment]]:
    """한 쪽에 있는 모든 줄의 첨부를 한 번에 읽어 주문마다 나눠 담는다.

    종류와 차례는 줄마다 따로 읽을 때와 같다.

    Args:
        db: DB 세션.
        rows: 지금 쪽의 줄.
        drawing_only: 도면만 볼지.

    Returns:
        주문 번호 → 첨부(올린 차례).
    """
    categories = preview_categories(drawing_only=drawing_only)
    order_ids: list[int] = []
    for row in rows or []:
        oid = row.get("id")
        if oid:
            order_ids.append(int(oid))
    out: dict[int, list[OrderAttachment]] = {oid: [] for oid in order_ids}
    if not order_ids:
        return out
    # 새 도면으로 바뀐 옛 도면은 뺀다. 도면을 확정해도 옛 첨부는 지우지 않아 남아 있다.
    sd_by_order = {int(r["id"]): r.get("structured_data") for r in rows if r.get("id")}
    attachments = (
        exclude_superseded_drawing_rows(db.query(OrderAttachment), sd_by_order)
        .filter(
            OrderAttachment.order_id.in_(order_ids),
            OrderAttachment.category.in_(sorted(categories)),
        )
        .order_by(OrderAttachment.created_at.asc(), OrderAttachment.id.asc())
        .all()
    )
    for att in attachments:
        out.setdefault(int(att.order_id), []).append(att)
    return out
