"""주문마다 미리 보일 도면 · 사진을 DB 에서 모은다."""

from __future__ import annotations

from typing import Any

from foms.areas.construction_home.schemas.preview_items import (
    _DRAWING_CATEGORIES,
    _MAX_PREVIEW_COUNT,
    _MEASUREMENT_CATEGORIES,
    _is_drawing_file_entry,
    _preview_categories,
    _preview_item_from_attachment,
    _preview_item_from_file_entry,
    _url_from_file_entry,
)
from foms.services.drawing_confirm_cleanup import exclude_superseded_drawing_rows
from models import OrderAttachment


def _collect_preview_items(
    row: dict[str, Any],
    db: Any,
    *,
    drawing_only: bool = False,
    preloaded_attachments: list[OrderAttachment] | None = None,
) -> list[dict[str, str]]:
    """Resolve preview items (thumb + full view) for one construction queue row.

    ``preloaded_attachments`` 제공 시 주문별 OrderAttachment 단건 조회를 생략한다
    (배치 사전조회로 N+1 제거). None이면 기존 per-row 조회 경로를 그대로 사용한다.
    """
    categories = _preview_categories(drawing_only=drawing_only)
    seen_views: set[str] = set()
    items: list[dict[str, str]] = []

    def _add(item: dict[str, str] | None) -> None:
        if not item:
            return
        view = (item.get("view") or "").strip()
        if not view or view in seen_views:
            return
        seen_views.add(view)
        items.append(
            {
                "thumb": item.get("thumb") or view,
                "view": view,
                "label": (item.get("label") or "도면").strip() or "도면",
            }
        )

    sd = row.get("structured_data") if isinstance(row.get("structured_data"), dict) else {}
    order_id = row.get("id")
    if not drawing_only or _DRAWING_CATEGORIES.intersection(categories):
        for entry in sd.get("drawing_current_files") or []:
            if drawing_only and not _is_drawing_file_entry(entry):
                continue
            _add(_preview_item_from_file_entry(entry))
            if len(items) >= _MAX_PREVIEW_COUNT:
                return items[:_MAX_PREVIEW_COUNT]

    if not order_id:
        return items[:_MAX_PREVIEW_COUNT]

    if preloaded_attachments is not None:
        attachments = preloaded_attachments
    else:
        attachments = (
            db.query(OrderAttachment)
            .filter(
                OrderAttachment.order_id == int(order_id),
                OrderAttachment.category.in_(sorted(categories)),
            )
            .order_by(OrderAttachment.created_at.asc(), OrderAttachment.id.asc())
            .all()
        )

    def _sort_key(att: OrderAttachment) -> tuple[int, Any]:
        cat = (att.category or "").strip().lower()
        if cat in _DRAWING_CATEGORIES:
            bucket = 0
        elif cat in _MEASUREMENT_CATEGORIES:
            bucket = 1
        else:
            bucket = 2
        return (bucket, att.created_at or "")

    for attachment in sorted(attachments, key=_sort_key):
        _add(_preview_item_from_attachment(attachment))
        if len(items) >= _MAX_PREVIEW_COUNT:
            break

    return items[:_MAX_PREVIEW_COUNT]


def count_preview_attachments(
    row: dict[str, Any],
    db: Any,
    *,
    drawing_only: bool = False,
    preloaded_count: int | None = None,
) -> int:
    """Count preview-eligible attachments for card +N badge (may exceed grid cap).

    ``preloaded_count`` 제공 시 주문별 COUNT 조회를 생략한다(배치 사전조회 길이 재사용).
    """
    categories = _preview_categories(drawing_only=drawing_only)
    sd = row.get("structured_data") if isinstance(row.get("structured_data"), dict) else {}
    order_id = row.get("id")
    structured_count = len(
        [
            entry
            for entry in (sd.get("drawing_current_files") or [])
            if _url_from_file_entry(entry)
            and (not drawing_only or _is_drawing_file_entry(entry))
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
    """페이지 행들의 미리보기 첨부를 1회 in_ 조회로 주문별 사전 그룹화(N+1 제거).

    per-row ``_collect_preview_items``/``count_preview_attachments``의 주문별
    OrderAttachment 조회를 대체한다. 카테고리 필터·created_at asc 정렬을 per-row 경로와
    동일하게 유지하므로(전역 created_at asc → 주문별 부분수열도 asc) 결과는 byte-identical.

    Args:
        db: SQLAlchemy 세션.
        rows: 현재 페이지 행 dict 리스트.
        drawing_only: 시공팀 도면 전용 미리보기 여부(카테고리 결정).

    Returns:
        dict[int, list[OrderAttachment]]: order_id -> 첨부 리스트(created_at asc).
    """
    categories = _preview_categories(drawing_only=drawing_only)
    order_ids: list[int] = []
    for row in rows or []:
        oid = row.get("id")
        if oid:
            order_ids.append(int(oid))
    out: dict[int, list[OrderAttachment]] = {oid: [] for oid in order_ids}
    if not order_ids:
        return out
    # 교체된 옛 도면 행은 뺀다(확정이 지우지 않게 된 뒤 남는다 — drawing_confirm_cleanup).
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
