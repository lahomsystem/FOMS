"""첨부 한 장을 화면에 보일 작은 그림 값으로 바꾼다(도면인지 · 그림인지 · 주소)."""

from __future__ import annotations

from typing import Any

from foms.core.files import file_view_url
from foms.services.files.list_thumb import list_thumb_url as _list_thumb_url
from models import OrderAttachment

_IMAGE_SUFFIXES = (".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp")
DRAWING_CATEGORIES = frozenset({"drawing"})
MEASUREMENT_CATEGORIES = frozenset({"measurement", "measure_photo", "photo"})

_ATTACHMENT_CATEGORIES = DRAWING_CATEGORIES | MEASUREMENT_CATEGORIES | frozenset(
    {"construction"}
)

#: 크게 보기로 넘겨 볼 수 있는 장 수. 줄에 바로 보이는 장 수는 화면이 따로 정한다.
#: 적게 잡으면 그 뒤의 그림은 크게 보기에서도 볼 길이 없다.
MAX_PREVIEW_COUNT = 50


def preview_categories(*, drawing_only: bool) -> frozenset[str]:
    """미리 보기에 올릴 첨부 종류를 고른다. ``drawing_only`` 면 도면만이다."""
    if drawing_only:
        return DRAWING_CATEGORIES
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


def url_from_file_entry(entry: dict[str, Any]) -> str | None:
    if not isinstance(entry, dict):
        return None
    key = (entry.get("key") or "").strip()
    if not key or not _is_image_file_entry(entry):
        return None
    return file_view_url(key)  # 문서에 저장된 view_url 은 믿지 않고 key 로만 주소를 만든다


#: 도면이 아닌 파일이 놓이는 폴더. 도면 목록(drawing_current_files)에는 실측 사진 같은 다른 파일도 섞여 들어온다.
#: 도면 폴더는 여럿이라 그 이름을 늘어놓으면 빠뜨린 폴더의 도면이 숨는다. 그래서 도면이 아닌 폴더만 거른다.
_NON_DRAWING_KEY_MARKERS = ("/attachments/",)


def is_drawing_file_entry(entry: dict[str, Any]) -> bool:
    """도면 목록(``drawing_current_files``)의 항목이 정말 도면인지 본다.

    실측 · 일반 사진은 ``orders/<번호>/attachments/`` 에 있다. 그 밖의 자리는 모두 도면으로 본다.

    Args:
        entry: 도면 목록의 항목 하나.

    Returns:
        도면이면 True. 자리를 알 수 없으면 False.
    """
    if not isinstance(entry, dict):
        return False
    path = f"{entry.get('key') or ''} {entry.get('view_url') or ''}".lower()
    if not path.strip():
        return False
    return not any(marker in path for marker in _NON_DRAWING_KEY_MARKERS)


def _thumb_url_from_attachment(attachment: OrderAttachment) -> str | None:
    """줄에 보일 작은 그림 주소. 320px 작은 그림, 예전에 만든 작은 그림(``thumbnail_key``), 원본 차례로 고른다.

    예전에 만든 작은 그림은 브라우저가 기억하지 못하는 주소로 나가서, 탭에 다시 들어갈 때마다 또 받는다.
    그래서 기억할 수 있는 320px 주소를 먼저 쓴다.
    """
    view_url = _view_url_from_attachment(attachment)
    small = _list_thumb_url((attachment.storage_key or "").strip()) if view_url else None
    if small:
        return small
    thumb_key = (attachment.thumbnail_key or "").strip()
    return file_view_url(thumb_key) if thumb_key else view_url


def _view_url_from_attachment(attachment: OrderAttachment) -> str | None:
    """크게 볼 때 쓰는 원본 주소. 그림이 아니면 None."""
    storage_key = (attachment.storage_key or "").strip()
    if not storage_key:
        return None
    if (attachment.file_type or "").strip().lower() == "image" or _is_image_filename(
        attachment.filename
    ):
        return file_view_url(storage_key)
    return None


def preview_item_from_file_entry(entry: dict[str, Any]) -> dict[str, str] | None:
    """확정 도면 항목 → ``thumb``(작은 칸 = 320px 작은 그림 길) · ``view``(크게 보기 = 원본)."""
    view_url = url_from_file_entry(entry)
    if not view_url:
        return None
    label = (
        (entry.get("filename") or entry.get("name") or entry.get("key") or "도면")
        .strip()
        or "도면"
    )
    thumb_url = _list_thumb_url((entry.get("key") or "").strip()) or view_url
    return {"thumb": thumb_url, "view": view_url, "label": label}


def preview_item_from_attachment(attachment: OrderAttachment) -> dict[str, str] | None:
    view_url = _view_url_from_attachment(attachment)
    if not view_url:
        return None
    thumb_url = _thumb_url_from_attachment(attachment) or view_url
    label = (attachment.filename or "도면").strip() or "도면"
    return {"thumb": thumb_url, "view": view_url, "label": label}
