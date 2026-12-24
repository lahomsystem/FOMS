"""저장된 파일을 보거나 내려받는 주소."""

from __future__ import annotations

__all__ = ["file_download_url", "file_view_url"]


def file_view_url(storage_key: str) -> str:
    """저장된 파일을 화면에서 바로 보는 주소를 돌려준다."""
    return f"/api/files/view/{storage_key}"


def file_download_url(storage_key: str) -> str:
    """저장된 파일을 내려받는 주소를 돌려준다."""
    return f"/api/files/download/{storage_key}"
