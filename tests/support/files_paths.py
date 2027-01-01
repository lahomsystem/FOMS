"""파일 보기 구역 시험이 쓰는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

from types import ModuleType
from typing import Any

from tests.support.area_paths import AreaPaths

_LIST_THUMB = "foms.services.files.list_thumb"
_COMMON = "foms.api.files.common"

_NEW_LIST_THUMB = "foms.areas.files.service.list_thumb"
_NEW_CATEGORIES = "foms.areas.attachments.schemas.categories"
_NEW_SHAPE = "foms.areas.attachments.service.shape"

_CODE = {
    # 자리만 옮겨서 모듈째 쓰는 것
    "file_routes": ("foms.api.files.routes", "foms.areas.files.routes.open"),
    "image_handoff": ("foms.services.image_handoff", "foms.areas.files.service.handoff"),
    "list_thumb_schedule": ("foms.services.files.list_thumb_schedule", "foms.areas.files.service.list_thumb_schedule"),
    "part_thumb": ("foms.services.files.part_thumb", "foms.areas.files.service.part_thumb"),
    "part_thumb_schedule": ("foms.services.files.part_thumb_schedule", "foms.areas.files.service.part_thumb_schedule"),
    "part_view": ("foms.services.files.part_view", "foms.areas.files.service.part_view"),
    "heic_convert": ("foms.services.files.heic_convert", "foms.areas.files.service.heic"),
    "storage_delete_handler": ("foms.services.storage_delete_handler", "foms.areas.attachments.service.storage_delete"),
    "attachment_heic": ("foms.services.order_attachment_heic", "foms.areas.attachments.service.heic"),
    # 아이폰 사진을 바꿀 때 긴 변의 길이
    "LONG_SIDE": ("foms.services.files.heic_convert:LONG_SIDE", "foms.areas.files.service.heic:LONG_SIDE"),
    # 목록 작은 그림: 만드는 쪽은 옮겼다
    "RESULT_EXISTS": (f"{_LIST_THUMB}:RESULT_EXISTS", f"{_NEW_LIST_THUMB}:RESULT_EXISTS"),
    "RESULT_MISSING": (f"{_LIST_THUMB}:RESULT_MISSING", f"{_NEW_LIST_THUMB}:RESULT_MISSING"),
    "RESULT_NOT_IMAGE": (f"{_LIST_THUMB}:RESULT_NOT_IMAGE", f"{_NEW_LIST_THUMB}:RESULT_NOT_IMAGE"),
    "RESULT_STORED": (f"{_LIST_THUMB}:RESULT_STORED", f"{_NEW_LIST_THUMB}:RESULT_STORED"),
    "RESULT_TOO_LARGE": (f"{_LIST_THUMB}:RESULT_TOO_LARGE", f"{_NEW_LIST_THUMB}:RESULT_TOO_LARGE"),
    "RESULT_UNREADABLE": (f"{_LIST_THUMB}:RESULT_UNREADABLE", f"{_NEW_LIST_THUMB}:RESULT_UNREADABLE"),
    "create_list_thumb": (f"{_LIST_THUMB}:create_list_thumb", f"{_NEW_LIST_THUMB}:create_list_thumb"),
    # 목록 작은 그림: 열쇠와 주소는 여러 구역이 함께 써서 옛 자리에 남았다
    "LIST_THUMB_CACHE_CONTROL": (f"{_LIST_THUMB}:LIST_THUMB_CACHE_CONTROL", f"{_LIST_THUMB}:LIST_THUMB_CACHE_CONTROL"),
    "LIST_THUMB_MAX_PIXELS": (f"{_LIST_THUMB}:LIST_THUMB_MAX_PIXELS", f"{_LIST_THUMB}:LIST_THUMB_MAX_PIXELS"),
    "is_list_thumb_source": (f"{_LIST_THUMB}:is_list_thumb_source", f"{_LIST_THUMB}:is_list_thumb_source"),
    "list_thumb_job_id": (f"{_LIST_THUMB}:list_thumb_job_id", f"{_LIST_THUMB}:list_thumb_job_id"),
    "list_thumb_key": (f"{_LIST_THUMB}:list_thumb_key", f"{_LIST_THUMB}:list_thumb_key"),
    "list_thumb_sibling_keys": (f"{_LIST_THUMB}:list_thumb_sibling_keys", f"{_LIST_THUMB}:list_thumb_sibling_keys"),
    "list_thumb_url": (f"{_LIST_THUMB}:list_thumb_url", f"{_LIST_THUMB}:list_thumb_url"),
    "mid_thumb_url": (f"{_LIST_THUMB}:mid_thumb_url", f"{_LIST_THUMB}:mid_thumb_url"),
    # 첨부 구역에서 빌려 쓰는 것
    "DIRECT_UPLOAD_ALLOWED_CONTENT_TYPES": (
        "foms.services.files.upload_policy:DIRECT_UPLOAD_ALLOWED_CONTENT_TYPES",
        "foms.areas.attachments.schemas.upload_policy:DIRECT_UPLOAD_ALLOWED_CONTENT_TYPES",
    ),
    "allowed_erp_attachment_file": (f"{_COMMON}:allowed_erp_attachment_file",
                                    f"{_NEW_CATEGORIES}:allowed_erp_attachment_file"),
    "get_erp_media_max_size": (f"{_COMMON}:get_erp_media_max_size", f"{_NEW_SHAPE}:get_erp_media_max_size"),
    "serialize_attachment": (f"{_COMMON}:serialize_attachment", f"{_NEW_SHAPE}:serialize_attachment"),
}

_PATCHES = {
    # 남의 주문 파일을 막는 판정
    "user_can_read_order": ("foms.api.files.routes:user_can_read_order", "foms.areas.files.service.access:user_can_read_order"),
    # 파일을 연 기록을 남기는 함수
    "record_file_access": ("foms.api.files.routes:_record_file_access", "foms.areas.files.routes.open:record_file_access"),
    # 워커가 목록 작은 그림을 만들 때 읽는 저장소. 워커는 아직 옛 함수를 부른다
    "list_thumb_get_storage": (f"{_LIST_THUMB}:get_storage", f"{_LIST_THUMB}:get_storage"),
    # 목록 작은 그림을 그리는 함수
    "render_white_jpeg_thumb": (f"{_LIST_THUMB}:render_white_jpeg_thumb", f"{_NEW_LIST_THUMB}:render_white_jpeg_thumb"),
    # 첨부 작은 그림을 예약하는 함수
    "schedule_order_attachment_thumbnail_generation": (
        "foms.services.order_attachment_thumbnail:schedule_order_attachment_thumbnail_generation",
        "foms.areas.attachments.service.heic:schedule_order_attachment_thumbnail_generation",
    ),
}

_TABLE = AreaPaths("files", _CODE, _PATCHES, {})


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)


def patch_target(name: str) -> tuple[ModuleType, str]:
    """바꿔치기할 (모듈, 속성 이름)을 준다."""
    return _TABLE.patch_target(name)


def pause_target(schedule: ModuleType) -> tuple[Any, str]:
    """대기열 넣기를 언제까지 쉬는지 적어 두는 (자리, 이름). 새 코드는 PAUSE 에 적는다."""
    pause = getattr(schedule, "PAUSE", None)
    return (pause, "until") if pause else (schedule, "_enqueue_backoff_until")
