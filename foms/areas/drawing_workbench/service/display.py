"""작업판 줄에 보일 값의 규칙."""

from __future__ import annotations

from typing import Any

from foms.areas.drawing_base.service.confirm_cleanup import stray_drawing_rows
from foms.areas.drawing_workbench.queries.display import attachments_by_key, user_names
from foms.core.files import file_download_url, file_view_url
from foms.services.datetime_kst import format_datetime_kst
from foms.services.files.list_thumb import list_thumb_url, mid_thumb_url
from foms.services.order_attachment_permissions import can_delete_order_attachment
from models import OrderAttachment

__all__ = [
    "build_stray_drawing_files",
    "pick_row_thumbnail_url",
    "resolve_row_image_list",
]
_IMAGE_SUFFIXES = (".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp")


def _is_image_file(file_entry: dict[str, Any]) -> bool:
    """파일 이름이 그림 파일의 이름인가."""
    name = (
        (file_entry.get("filename") or file_entry.get("name") or file_entry.get("key") or "")
        .strip()
        .lower()
    )
    if not name:
        return False
    return name.endswith(_IMAGE_SUFFIXES)


def _collect_image_entries(drawing_files: list[Any]) -> list[dict[str, str]]:
    """``drawing_current_files`` 에서 저장 key 가 있는 그림만 차례대로 고른다.

    Returns:
        ``{key, filename, view_url, download_url}`` 목록. 옛 자료에 주소가 없으면 빈 글로 두고 부르는 쪽이 채운다.
    """
    entries: list[dict[str, str]] = []
    for entry in drawing_files:
        if not isinstance(entry, dict):
            continue
        key = (entry.get("key") or "").strip()
        if not key or not _is_image_file(entry):
            continue
        entries.append(
            {
                "key": key,
                "filename": (entry.get("filename") or entry.get("name") or key.rsplit("/", 1)[-1]).strip(),
                "view_url": (entry.get("view_url") or "").strip(),
                "download_url": (entry.get("download_url") or "").strip(),
            }
        )
    return entries


def fill_image_urls(entry: dict[str, Any], attachment: OrderAttachment | None) -> None:
    """그림 한 장에 화면이 쓸 주소를 채운다(받은 dict 를 바로 고친다).

    문서에 저장된 주소는 믿지 않고 늘 key 로 만든다.
    """
    key = entry["key"]
    entry["view_url"] = file_view_url(key)
    entry["download_url"] = file_download_url(key)
    thumb_key = (attachment.thumbnail_key or "").strip() if attachment is not None else ""
    # 작은 칸은 320px 작은 그림을 먼저 쓴다. 옛 썸네일은 브라우저에 남지 않아 다시 들어갈 때마다 또 받는다.
    small = list_thumb_url(key) or (file_view_url(thumb_key) if thumb_key else None)
    if small:
        entry["thumb_url"] = small
    # 태블릿 갤러리 칸은 320px 이면 흐려서 640px 를 쓴다. 그림이 아니면 None 이고 갤러리는 원본을 쓴다.
    entry["mid_url"] = mid_thumb_url(key)


def resolve_row_image_list(
    order_id: int,
    drawing_files: list[Any],
    db: Any,
    *,
    mobile_v2_active: bool = False,
) -> list[dict[str, str]]:
    """작업판 한 줄의 도면 그림을 크게 보기 창이 쓰는 꼴로 모은다.

    첨부 조회는 줄마다 많아야 한 번이다. 저장된 주소가 모두 있으면 한 번도 읽지 않는다.

    Args:
        order_id: 주문 번호.
        drawing_files: 주문 문서의 ``drawing_current_files``.
        db: DB 세션.
        mobile_v2_active: 보는 사람이 새 휴대폰 화면을 쓰는지. 아니면 빈 목록을 준다.

    Returns:
        ``{key, filename, view_url, download_url, thumb_url, mid_url}`` 목록. ``thumb_url`` 은 만들 수 있을 때만 들어간다.
    """
    if not mobile_v2_active:
        return []

    entries = _collect_image_entries(drawing_files)
    if not entries:
        return []

    attachments: dict[str, OrderAttachment] = {}
    if any(not entry["view_url"] for entry in entries):
        attachments = attachments_by_key(db, order_id, [entry["key"] for entry in entries])
    for entry in entries:
        fill_image_urls(entry, attachments.get(entry["key"]))
    return entries


def pick_row_thumbnail_url(image_files: list[dict[str, str]]) -> str | None:
    """카드에 보일 첫 그림의 주소. 작은 그림을 먼저 쓰고, 그림이 없으면 None 이다."""
    if not image_files:
        return None
    first = image_files[0]
    return first.get("thumb_url") or first.get("view_url") or None


def build_stray_drawing_files(db: Any, order: Any, structured_data: Any, user: Any) -> list[dict[str, Any]]:
    """도면 작업실 '도면 칸에 따로 올라온 파일' 카드 행.

    대상 판정은 :func:`stray_drawing_rows` 가 한다.
    지우기는 첨부 삭제 API 를 그대로 쓰므로 ``can_delete`` 도 그 API 의 권한 함수 답이다.

    Args:
        db: 활성 세션.
        order: 대상 주문.
        structured_data: 주문 ``structured_data``.
        user: 현재 사용자(없으면 지우기 버튼 없음).

    Returns:
        ``{id, filename, view_url, thumb_url, is_image, uploader, uploaded_at, can_delete}`` 목록.
    """
    rows = stray_drawing_rows(db, int(order.id), structured_data)
    if not rows:
        return []
    uploader_ids = {r.user_id for r in rows if r.user_id is not None}
    names = user_names(db, uploader_ids) if uploader_ids else {}
    out: list[dict[str, Any]] = []
    for row in rows:
        key = str(row.storage_key or "").strip()
        thumb_key = str(row.thumbnail_key or "").strip()
        filename = row.filename or key.rsplit("/", 1)[-1] or "-"
        is_image = _is_image_file({"filename": filename, "key": key})
        out.append({
            "id": row.id,
            "filename": filename,
            "view_url": file_view_url(key) if key else "",
            # 48px 칸 — 320px 작은 그림 길 먼저(30일 캐시), 만들 수 없으면 옛 썸네일 · 원본. 링크는 view_url 원본.
            "thumb_url": list_thumb_url(key) or (
                file_view_url(thumb_key or key) if (thumb_key or (is_image and key)) else ""),
            "is_image": is_image,
            "uploader": names.get(row.user_id) or "-",
            "uploaded_at": format_datetime_kst(row.created_at, "%m/%d %H:%M") or "-",
            "can_delete": bool(user) and can_delete_order_attachment(user, order, row),
        })
    return out
