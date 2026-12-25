"""첨부 한 장을 화면에 보일 작은 그림 값으로 바꾼다(도면인지 · 그림인지 · 주소)."""

from __future__ import annotations

from typing import Any

from foms.api.files import build_file_view_url
from foms.services.files.list_thumb import list_thumb_url as _list_thumb_url
from models import OrderAttachment

_IMAGE_SUFFIXES = (".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp")
_DRAWING_CATEGORIES = frozenset({"drawing"})
_MEASUREMENT_CATEGORIES = frozenset({"measurement", "measure_photo", "photo"})

_ATTACHMENT_CATEGORIES = _DRAWING_CATEGORIES | _MEASUREMENT_CATEGORIES | frozenset(
    {"construction"}
)

# Soft cap for lightbox gallery hydration (card chrome still shows 3+N via template).
# Was 4 — left siblings beyond cap unreachable in GlobalImageViewer.
_MAX_PREVIEW_COUNT = 50


def _preview_categories(*, drawing_only: bool) -> frozenset[str]:
    """Return attachment categories allowed on construction mobile card previews."""
    if drawing_only:
        return _DRAWING_CATEGORIES
    return _ATTACHMENT_CATEGORIES


def _is_image_filename(filename: str | None) -> bool:
    name = (filename or "").strip().lower()
    if not name:
        return False
    return name.endswith(_IMAGE_SUFFIXES)


def _is_image_file_entry(entry: dict[str, Any]) -> bool:
    name = (
        (entry.get("filename") or entry.get("name") or entry.get("key") or "")
        .strip()
        .lower()
    )
    if not name:
        return False
    return name.endswith(_IMAGE_SUFFIXES)


def _url_from_file_entry(entry: dict[str, Any]) -> str | None:
    if not isinstance(entry, dict):
        return None
    key = (entry.get("key") or "").strip()
    if not key or not _is_image_file_entry(entry):
        return None
    return build_file_view_url(key)  # 저장 view_url 불신(SPEC §4.3.4) — key 로만


# drawing_current_files should hold drawings, but the transfer API accepts
# arbitrary keys, so measurement/general photos leak in. Drawings live under
# many folders (orders/<id>/drawing, drawing_wizard, drawing_gateway, blueprint);
# an allow-list of those proved fragile (missed drawing_gateway → hid real
# drawings). Deny only the known non-drawing location instead.
_NON_DRAWING_KEY_MARKERS = ("/attachments/",)


def _is_drawing_file_entry(entry: dict[str, Any]) -> bool:
    """True unless a ``drawing_current_files`` entry points at a non-drawing file.

    Measurement/general photos live under ``orders/<id>/attachments/`` and can
    leak into drawing_current_files via the transfer API (arbitrary keys, no
    category field). Every other location is a drawing. Keeps the construction
    card (drawing-only) from showing measurement photos while never hiding a
    real drawing (drawing/ · drawing_wizard/ · drawing_gateway/ · blueprint/).

    Args:
        entry: A drawing_current_files list item.

    Returns:
        True when the entry is a drawing (i.e. not a known non-drawing path).
    """
    if not isinstance(entry, dict):
        return False
    path = f"{entry.get('key') or ''} {entry.get('view_url') or ''}".lower()
    if not path.strip():
        return False
    return not any(marker in path for marker in _NON_DRAWING_KEY_MARKERS)


def _thumb_url_from_attachment(attachment: OrderAttachment) -> str | None:
    """Card thumbnail URL — the 320px list thumb route first, then a legacy ``thumbnail_key``, then the original.

    옛 300px 썸네일(``thumb_``)은 원본 보기 길(no-store 302)로 나가 브라우저가 기억하지 못한다 — 탭에 다시 들어갈 때마다
    같은 그림을 또 받았다(2026-11-19 스테이징 실측). 그림이면 캐시되는 작은 그림 길을 먼저 쓴다.
    """
    view_url = _view_url_from_attachment(attachment)
    small = _list_thumb_url((attachment.storage_key or "").strip()) if view_url else None
    if small:
        return small
    thumb_key = (attachment.thumbnail_key or "").strip()
    return build_file_view_url(thumb_key) if thumb_key else view_url


def _view_url_from_attachment(attachment: OrderAttachment) -> str | None:
    """Full attachment view URL for lightbox zoom (original storage_key)."""
    storage_key = (attachment.storage_key or "").strip()
    if not storage_key:
        return None
    if (attachment.file_type or "").strip().lower() == "image" or _is_image_filename(
        attachment.filename
    ):
        return build_file_view_url(storage_key)
    return None


def _preview_item_from_file_entry(entry: dict[str, Any]) -> dict[str, str] | None:
    """확정 도면 항목 → ``thumb``(작은 칸 = 320px 작은 그림 길) · ``view``(크게 보기 = 원본)."""
    view_url = _url_from_file_entry(entry)
    if not view_url:
        return None
    label = (
        (entry.get("filename") or entry.get("name") or entry.get("key") or "도면")
        .strip()
        or "도면"
    )
    thumb_url = _list_thumb_url((entry.get("key") or "").strip()) or view_url
    return {"thumb": thumb_url, "view": view_url, "label": label}


def _preview_item_from_attachment(attachment: OrderAttachment) -> dict[str, str] | None:
    view_url = _view_url_from_attachment(attachment)
    if not view_url:
        return None
    thumb_url = _thumb_url_from_attachment(attachment) or view_url
    label = (attachment.filename or "도면").strip() or "도면"
    return {"thumb": thumb_url, "view": view_url, "label": label}
