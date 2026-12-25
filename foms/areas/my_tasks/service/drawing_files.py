"""문서에 적힌 도면 파일을 화면에 줄 모양으로 바꾼다."""

from __future__ import annotations

import posixpath

from foms.areas.my_tasks.schemas import DrawingFile
from foms.core.files import file_download_url, file_view_url
from foms.services.files.list_thumb import PDF_TILE_URL, is_pdf_key, mid_thumb_url

__all__ = ["drawing_files"]


def drawing_files(listed: object) -> list[DrawingFile]:
    """도면을 적힌 차례대로 바꾼다. 저장된 파일을 가리키지 않는 칸은 뺀다."""
    files: list[DrawingFile] = []
    for one in listed if isinstance(listed, list) else []:
        key = str(one.get("key") or "").strip() if isinstance(one, dict) else ""
        if key:
            files.append(_drawing_file(len(files) + 1, key, str(one.get("filename") or "").strip()))
    return files


def _drawing_file(no: int, key: str, name: str) -> DrawingFile:
    view, pdf = file_view_url(key), is_pdf_key(key)
    return DrawingFile(
        no=no,
        key=key,
        name=name or posixpath.basename(key),
        thumb=PDF_TILE_URL if pdf else mid_thumb_url(key) or view,
        view=view,
        download=file_download_url(key),
        pdf=pdf,
    )
