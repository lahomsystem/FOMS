"""수정 요청에 붙은 파일의 규칙."""

from __future__ import annotations

import posixpath
from collections.abc import Mapping
from typing import Any

from foms.services.files.list_thumb import list_thumb_url
from foms.services.files.upload_authz import validate_upload_key

__all__ = [
    "MAX_REVISION_FILES",
    "is_revision_reference_key",
    "normalize_revision_files",
    "revision_reference_display_rows",
]

#: 수정 요청 하나에 붙일 수 있는 참고 파일 수.
MAX_REVISION_FILES = 20

_IMAGE_EXTENSIONS = (
    ".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".svg", ".heic", ".heif",
)
_VIDEO_EXTENSIONS = (".mp4", ".mov", ".webm", ".m4v", ".avi")


def is_revision_reference_key(order_id: Any, key: Any) -> bool:
    """이 주문의 도면 화면에서 올린 파일(``orders/<주문>/drawing_gateway/``)의 key 인가.

    글자가 들어 있는지만 보면 다른 주문의 파일도 지나간다. 그래서 앞부분이 똑같은지 보고,
    :func:`validate_upload_key` 로 경로 모양 · 쓸 수 있는 글자 · 주문 번호 · 폴더까지 본다.

    Args:
        order_id: 주문 번호. 비어 있으면 늘 False.
        key: 살펴볼 저장소 key.

    Returns:
        이 주문의 파일이면 True.
    """
    if not order_id or not isinstance(key, str) or not key or key != key.strip():
        return False
    if not key.startswith(f"orders/{order_id}/drawing_gateway/"):
        return False
    return bool(validate_upload_key(key, order_id)[0])


def _file_type(name: str) -> str:
    """이름의 끝을 보고 사진 · 영상 · 그 밖의 파일로 나눈다."""
    lower = name.lower()
    if lower.endswith(_IMAGE_EXTENSIONS):
        return "image"
    if lower.endswith(_VIDEO_EXTENSIONS):
        return "video"
    return "file"


def _view_url(key: str) -> str:
    """파일을 여는 주소. 주소를 맡은 쪽 코드는 여기서 부를 수 없어 같은 모양으로 직접 만든다."""
    return f"/api/files/view/{key}"


def _download_url(key: str) -> str:
    """파일을 내려받는 주소."""
    return f"/api/files/download/{key}"


def normalize_revision_files(order_id: Any, files: Any) -> tuple[list[dict], list[str]]:
    """참고 파일을 저장할 모양으로 다시 만든다. 하나라도 이상하면 그 까닭을 함께 돌려준다.

    주소와 파일 종류는 화면이 보낸 것을 버리고 서버가 만든다. 파일 이름은 앞뒤 빈칸을 빼고 255자까지만 쓰며,
    이름이 없으면 key 의 끝부분을 쓴다.

    Args:
        order_id: 주문 번호.
        files: 본문에 적혀 온 참고 파일 목록.

    Returns:
        ``(저장할 파일 목록, 거절하는 까닭 목록)``. 까닭이 하나라도 있으면 저장하지 않는다.
    """
    rows: list[dict] = []
    rejects: list[str] = []
    if not isinstance(files, list):
        return rows, ["files 가 목록이 아닙니다."]
    if len(files) > MAX_REVISION_FILES:
        rejects.append(f"참고 파일은 {MAX_REVISION_FILES}개까지입니다.")
    for idx, file_obj in enumerate(files):
        key = file_obj.get("key") if isinstance(file_obj, Mapping) else None
        if not is_revision_reference_key(order_id, key):
            rejects.append(f"{idx + 1}번째 파일 경로가 이 주문 도면 창구 경로가 아닙니다.")
            continue
        raw_name = file_obj.get("filename")
        filename = (raw_name.strip() if isinstance(raw_name, str) else "")[:255]
        filename = filename or posixpath.basename(key)
        rows.append({
            "key": key,
            "filename": filename,
            "file_type": _file_type(filename or key),
            "view_url": _view_url(key),
            "download_url": _download_url(key),
        })
    return rows, rejects


def revision_reference_display_rows(order_id: Any, files: Any) -> tuple[list[dict[str, Any]], int]:
    """이력에 남은 참고 파일을 화면에 보여 줄 줄로 만든다. 저장된 주소는 쓰지 않는다.

    옛 이력에는 살펴보지 않고 저장한 key 와 주소가 남아 있다. 이 주문의 파일로 확인된 것만 서버가 만든 주소로 열어 주고,
    나머지는 몇 개인지만 센다.

    Args:
        order_id: 주문 번호. ``None`` 이면 어떤 파일도 열어 주지 않는다.
        files: 수정 요청 이력의 ``files`` 값.

    Returns:
        ``(열 수 있는 파일 목록, 열 수 없는 파일 수)``.
    """
    if not isinstance(files, list):
        return [], 0
    rows: list[dict[str, Any]] = []
    hidden = 0
    for file_obj in files:
        key = file_obj.get("key") if isinstance(file_obj, Mapping) else None
        if not is_revision_reference_key(order_id, key):
            hidden += 1
            continue
        filename = str(file_obj.get("filename") or "").strip() or key.rsplit("/", 1)[-1]
        rows.append({
            "key": key,
            "filename": filename,
            "view_url": _view_url(key),
            # 작은 칸에 넣을 작은 그림. 만들 수 없는 파일이면 비워 두고, 화면이 원본을 쓴다.
            "thumb_url": list_thumb_url(key) or "",
            "download_url": _download_url(key),
            "is_image": key.lower().endswith(_IMAGE_EXTENSIONS),
        })
    return rows, hidden
