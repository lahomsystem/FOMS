"""inspect_photo_write.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

logger = logging.getLogger(__name__)
ADDED_EVENT = "PRODUCTION_INSPECT_PHOTO_ADDED"

#: 받는 그림 종류(열어 본 진짜 종류) → 저장할 확장자. HEIC 는 앞에서 JPEG 로 바뀌어 온다.
_FORMATS = {"JPEG": "jpg", "MPO": "jpg", "PNG": "png", "WEBP": "webp", "GIF": "gif", "BMP": "bmp"}
NOT_IMAGE_MESSAGE = "사진 파일만 올릴 수 있어요."
FORBIDDEN_MESSAGE = "검수 담당과 반장, 관리자만 할 수 있어요."
NOT_STARTED_MESSAGE = "검수를 시작한 뒤에 사진을 올릴 수 있어요."
MADE_ADD_MESSAGE = "제작 완료한 도면에는 사진을 더 올릴 수 없어요."
PHOTO_GONE_MESSAGE = "이미 지워진 사진이에요."
UPLOAD_FAILED_MESSAGE = "사진을 저장하지 못했어요. 잠시 뒤 다시 눌러 주세요."


@dataclass
class PhotoJob:
    """올리기 한 번 — ``token`` 은 화면이 사진마다 만든 번호, ``uploaded`` 는 이 요청이 저장소에 올린 key(되감으면 지운다)."""

    order_id: int
    key: str
    file: Any
    token: str = ""
    uploaded: list[str] = field(default_factory=list)
