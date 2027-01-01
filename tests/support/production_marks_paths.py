"""부품 표시 구역 시험이 부르거나 바꿔치기하는 모듈마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

from typing import Any

from tests.support.area_paths import AreaPaths

_MARKS = "foms.areas.production_marks"
_BASE = "foms.areas.production_base"

_CODE = {
    "pen_log": ("foms.api.production.pen_log:", f"{_MARKS}.routes.pen_log:"),
    "pen_rec": ("foms.api.production.pen_rec:", f"{_MARKS}.routes.pen_rec:"),
    "drawing_note_write": ("foms.services.production.drawing_note_write:", f"{_MARKS}.service.drawing_note_write:"),
    "drawing_notes_read": ("foms.services.production.drawing_notes_read:", f"{_BASE}.service.drawing_notes_read:"),
    # 사진을 저장소에 두는 함수와 알림을 보내는 함수를 읽어 쓰는 모듈이다.
    "inspect_photo_write": ("foms.services.production.inspect_photo_write:", f"{_MARKS}.queries.inspect_photo_write:"),
    "drawing_request": ("foms.api.production.drawing_request:", f"{_MARKS}.service.drawing_request_write:"),
    "request_pen_copy": ("foms.services.production.request_pen_copy:", f"{_MARKS}.service.request_pen_copy:"),
    "inspect_photos": ("foms.services.production.inspect_photos:", f"{_BASE}.service.inspect_photos:"),
    "part_mark_write": ("foms.services.production.part_mark_write:", f"{_BASE}.service.part_mark_write:"),
}

_TABLE = AreaPaths("production_marks", _CODE, {}, {})


def module(name: str) -> Any:
    """지금 시험하는 코드(옛것이나 새것)의 모듈을 준다."""
    return _TABLE.get(name)


def forget_pen_counts(name: str) -> None:
    """펜 기록 주소가 계정마다 센 횟수를 비운다. ``name`` 은 ``pen_log`` 나 ``pen_rec`` 이다."""
    place = module(name)
    if hasattr(place, "_rate"):
        place._rate.forget_all()
    else:
        place._recent.clear()
