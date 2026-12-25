"""파일 저장소와, 저장된 파일을 보거나 내려받는 주소."""

from __future__ import annotations

from foms.core.old_place import look_up_each_time
from foms.services import storage
from foms.services.files import list_thumb
from foms.services.files.list_thumb import (
    LIST_THUMB_LONG_EDGE,
    LIST_THUMB_SIZES,
    MID_THUMB_LONG_EDGE,
)

__all__ = [
    "LIST_THUMB_LONG_EDGE",
    "LIST_THUMB_SIZES",
    "MID_THUMB_LONG_EDGE",
    "file_download_url",
    "file_view_url",
    "get_storage",
    "is_list_thumb_source",
    "list_thumb_key",
    "list_thumb_source_key",
    "list_thumb_url",
    "mid_thumb_url",
]

get_storage = look_up_each_time(storage, storage.get_storage)
is_list_thumb_source = look_up_each_time(list_thumb, list_thumb.is_list_thumb_source)
list_thumb_key = look_up_each_time(list_thumb, list_thumb.list_thumb_key)
list_thumb_source_key = look_up_each_time(list_thumb, list_thumb.list_thumb_source_key)
list_thumb_url = look_up_each_time(list_thumb, list_thumb.list_thumb_url)
mid_thumb_url = look_up_each_time(list_thumb, list_thumb.mid_thumb_url)


def file_view_url(storage_key: str) -> str:
    """저장된 파일을 화면에서 바로 보는 주소를 돌려준다."""
    return f"/api/files/view/{storage_key}"


def file_download_url(storage_key: str) -> str:
    """저장된 파일을 내려받는 주소를 돌려준다."""
    return f"/api/files/download/{storage_key}"
