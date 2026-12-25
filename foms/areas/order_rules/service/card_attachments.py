"""주문 카드에 보일 첨부 그림의 주소를 고른다."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from foms.api.files.routes import build_file_download_url, build_file_view_url
from foms.services.drawing_confirm_cleanup import drop_superseded_drawing_rows
from foms.services.files.list_thumb import list_thumb_url
from foms.services.order_event_display import format_timeline_meta, translate_event_type_to_korean

# 실측이 끝난 단계(도면·컨펌)부터는 지난 실측일보다 앞으로 올 시공일이 카드에 유용하다
# (2026-09-17 사용자 결정: 컨펌·도면 둘 다 시공일 우선). 실측일은 시공일이 없을 때만 대체.
_MEASUREMENT_PRIORITY_STAGE_CODES = frozenset({"RECEIVED", "HAPPYCALL", "MEASURE"})

_CONSTRUCTION_PRIORITY_STAGE_CODES = frozenset(
    {"DRAWING", "CONFIRM", "PRODUCTION", "CONSTRUCTION", "CONSTRUCTING", "SHIPMENT"}
)

_MOBILE_ATTACHMENT_CATEGORY_ORDER: tuple[tuple[str, str], ...] = (
    ("measurement", "실측"),
    ("drawing", "도면"),
    ("construction", "시공"),
    ("as", "AS"),
)
_IMAGE_SUFFIXES = (".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp")

# Soft cap: gallery must hydrate all previewable images (card chrome still shows 5+N).
# Align with detail `_batch_mobile_attachment_items` default (50).
_MAX_QUEUE_PREVIEW_COUNT = 50
_QUEUE_DRAWING_CATEGORIES = frozenset({"drawing"})


def _mobile_timeline_event_dict(ev) -> dict[str, Any]:
    """OrderEvent → 모바일 타임라인 항목 dict (per-row·batch 공용)."""
    payload = ev.payload if isinstance(ev.payload, dict) else {}
    event_type = ev.event_type or ""
    created_by = getattr(ev, "created_by", None)
    actor_name = str(created_by.name) if created_by and getattr(created_by, "name", None) else None
    return {
        "title": translate_event_type_to_korean(event_type),
        "meta": format_timeline_meta(
            event_type,
            payload,
            actor_name=actor_name,
            created_at=getattr(ev, "created_at", None),
        ),
        "done": True,
    }


def mobile_timeline_events(db, order_id: int, *, limit: int = 12) -> list[dict[str, Any]]:
    """Recent OrderEvent rows for mobile detail timeline (newest first)."""
    try:
        from models import OrderEvent

        rows = (
            db.query(OrderEvent)
            .filter(OrderEvent.order_id == order_id)
            .order_by(OrderEvent.created_at.desc())
            .limit(limit)
            .all()
        )
    except Exception:
        return []

    return [_mobile_timeline_event_dict(ev) for ev in rows]


def _is_image_filename(filename: str | None) -> bool:
    name = (filename or "").strip().lower()
    return bool(name) and name.endswith(_IMAGE_SUFFIXES)


def _attachment_thumbnail_url(attachment) -> str | None:
    """Small generated thumb (typically max 300px) — queue cards only."""
    thumb_key = (getattr(attachment, "thumbnail_key", None) or "").strip()
    if thumb_key:
        return build_file_view_url(thumb_key)
    return None


def _attachment_full_view_url(attachment) -> str | None:
    """Full-resolution image view URL for grid tiles and modal preview."""
    storage_key = (getattr(attachment, "storage_key", None) or "").strip()
    if not storage_key:
        return None
    file_type = (getattr(attachment, "file_type", None) or "").strip().lower()
    filename = getattr(attachment, "filename", None)
    if file_type == "image" or _is_image_filename(filename):
        return build_file_view_url(storage_key)
    return None


def _attachment_small_url(attachment) -> str | None:
    """작은 칸(40~110px) 그림 주소 — 그림이면 320px 작은 그림 길, 아니면 만들어 둔 ``thumbnail_key``.

    옛 300px 썸네일(``thumb_``)을 먼저 쓰지 않는다 — 원본 보기 길(no-store 302)로 나가 브라우저가 기억하지 못해
    탭에 다시 들어갈 때마다 또 받는다(2026-11-19 스테이징 실측: 생산 70칸 · 시공 15칸). 작은 그림 길은 30일 캐시.
    주소는 원본 key 에서 계산만 한다(조회 없음).
    """
    small = list_thumb_url(getattr(attachment, "storage_key", None)) if _attachment_full_view_url(attachment) else None
    return small or _attachment_thumbnail_url(attachment)


def _attachment_image_url(attachment) -> str | None:
    """Resolve preview URL for queue cards (prefer thumbnail for bandwidth)."""
    return _attachment_thumbnail_url(attachment) or _attachment_full_view_url(attachment)


def _queue_preview_item_from_attachment(att) -> dict[str, str] | None:
    """Thumb + full view + download for one queue-card attachment."""
    view_url = _attachment_full_view_url(att)
    if not view_url:
        return None
    thumb_url = _attachment_small_url(att) or view_url
    filename = (getattr(att, "filename", None) or "").strip()
    cat = (getattr(att, "category", None) or "measurement").strip().lower()
    category_labels = {
        "measurement": "실측",
        "drawing": "도면",
        "construction": "시공",
        "as": "AS",
        "production": "생산",
    }
    label = filename or category_labels.get(cat, "첨부")
    storage_key = (getattr(att, "storage_key", None) or "").strip()
    download_url = build_file_download_url(storage_key) if storage_key else view_url
    return {
        "thumb": thumb_url,
        "view": view_url,
        "download": download_url,
        "label": label,
    }


def batch_resolve_queue_attachment_preview_items(
    db,
    order_ids: list[int],
    *,
    limit_per_order: int = _MAX_QUEUE_PREVIEW_COUNT,
    categories: frozenset[str] | None = None,
    structured_data_by_order: Mapping[int, Any] | None = None,
) -> dict[int, list[dict[str, str]]]:
    """Batch-resolve thumb + full-view preview items for mobile v2 queue cards.

    교체된 옛 도면 행(고객컨펌 완료가 지우지 않게 된 뒤 남는 행)은 뺀다 — 생산 목록·출고·시공
    카드가 이 미리보기를 쓴다(:func:`drop_superseded_drawing_rows`).

    Args:
        categories: When set, only include attachments whose category is in the set
            (e.g. ``frozenset({\"drawing\"})`` for 시공/출고 도면 전용 미리보기).
        structured_data_by_order: 호출자가 이미 가진 ``{order_id: structured_data}``.
            없는 주문은 세션 identity map → ``in_`` 1회로 읽는다(도면 행이 있을 때만).
    """
    if not order_ids:
        return {}
    try:
        from models import OrderAttachment
        from sqlalchemy import func

        q = db.query(OrderAttachment).filter(OrderAttachment.order_id.in_(order_ids))
        if categories is not None:
            q = q.filter(
                func.lower(OrderAttachment.category).in_(sorted(categories))
            )
        rows = q.order_by(
            OrderAttachment.order_id.asc(), OrderAttachment.created_at.desc()
        ).all()
    except Exception:
        return {}
    rows = drop_superseded_drawing_rows(
        db, rows, structured_data_by_order=structured_data_by_order
    )

    out: dict[int, list[dict[str, str]]] = {oid: [] for oid in order_ids}
    for att in rows:
        if categories is not None:
            cat = (getattr(att, "category", None) or "").strip().lower()
            if cat not in categories:
                continue
        oid = int(att.order_id)
        bucket = out.get(oid)
        if bucket is None or len(bucket) >= limit_per_order:
            continue
        item = _queue_preview_item_from_attachment(att)
        if item:
            bucket.append(item)
    return out


def _group_attachments_by_item_index(
    attachments: list[dict[str, Any]],
    *,
    item_count: int,
) -> tuple[dict[int, list[dict[str, Any]]], list[dict[str, Any]]]:
    """Split attachment rows into per-item buckets and common (unlinked) rows."""
    by_index: dict[int, list[dict[str, Any]]] = {}
    common: list[dict[str, Any]] = []
    for att in attachments:
        raw_idx = att.get("item_index")
        if raw_idx is None:
            common.append(att)
            continue
        try:
            idx = int(raw_idx)
        except (TypeError, ValueError):
            common.append(att)
            continue
        if idx < 0 or idx >= item_count:
            common.append(att)
            continue
        by_index.setdefault(idx, []).append(att)
    if item_count == 1:
        by_index.setdefault(0, []).extend(common)
        common = []
    return by_index, common


def mobile_attachment_categories(attachments: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Non-empty attachment buckets by ERP category (mobile detail tabs)."""
    buckets: dict[str, list[dict[str, Any]]] = {key: [] for key, _ in _MOBILE_ATTACHMENT_CATEGORY_ORDER}
    for att in attachments:
        cat = str(att.get("category") or "measurement").strip().lower()
        if cat not in buckets:
            cat = "measurement"
        buckets[cat].append(att)
    return [
        {"key": key, "label": label, "items": buckets[key], "count": len(buckets[key])}
        for key, label in _MOBILE_ATTACHMENT_CATEGORY_ORDER
        if buckets[key]
    ]
