"""생산 파트 도면 카드 작은 그림(긴 변 720px) — 이름 · 그리기 · 워커 본체.

``foms/web/production/part_thumb.py``(길)가 쓰던 것을 서비스로 옮겼다. 일꾼(RQ)은 ``foms/web`` 을 import 하지 않기 때문이다
(설계서 ``docs/specs/2026-12-19-image-work-off-web_SPEC.md`` §8). web 쪽 파일은 같은 이름을 다시 내보낸다.

* 이름: 원본 옆 ``pthumb720_<원본 이름>.jpg``. key 는 올릴 때마다 새 이름이라 내용이 안 바뀐다.
* 만들기: 흰 바탕 · EXIF 회전 · 긴 변 720px · JPEG 품질 85(:func:`render_white_jpeg_thumb`).
* 화소 상한 :data:`PART_THUMB_MAX_PIXELS` 를 넘으면 만들지 않는다(카드는 원본으로 간다).

이 모듈은 Flask 앱을 열지 않는다 — RQ 워커(``foms.services.jobs.tasks``)가 그대로 부른다.
"""

from __future__ import annotations

import hashlib
import logging
import posixpath
from collections.abc import Callable

from foms.services.files.list_thumb import render_white_jpeg_thumb
from foms.services.storage import get_storage

logger = logging.getLogger(__name__)

#: 작은 그림 긴 변(px) · JPEG 품질 · 저장 이름 접두.
PART_THUMB_LONG_EDGE = 720
PART_THUMB_QUALITY = 85
PART_THUMB_PREFIX = "pthumb720_"
#: key 가 올릴 때마다 새 이름이라 내용이 안 바뀐다 — 30일 · 다시 묻지 않음.
PART_THUMB_CACHE_CONTROL = "private, max-age=2592000, immutable"
#: 풀었을 때 화소 상한(펜 기록이 받는 도면 크기와 같은 4천만). 넘으면 만들지 않는다.
PART_THUMB_MAX_PIXELS = 40_000_000
#: 파생 파일 이름 접두 — 작은 그림의 작은 그림은 만들지 않는다.
_DERIVED_PREFIXES = ("thumb_", "pthumb720_", "pview1920_", "sthumb320_", "sthumb640_")

#: :func:`create_part_thumb` 결과(로그 · 시험용).
RESULT_STORED = "stored"
RESULT_EXISTS = "exists"
RESULT_NOT_IMAGE = "not_image"
RESULT_MISSING = "missing_source"
RESULT_TOO_LARGE = "too_large"
RESULT_UNREADABLE = "unreadable"
RESULT_STORE_FAILED = "store_failed"


def part_thumb_key(key: str) -> str:
    """원본 key → 작은 그림 저장 key(원본 옆 ``pthumb720_<원본 이름>.jpg``).

    원본 이름을 통째로 넣는다(확장자까지) — 같은 폴더의 ``a.png`` 와 ``a.jpg`` 가 한 작은 그림을 나눠 쓰지 않게.
    """
    folder, name = posixpath.split(key)
    thumb = f"{PART_THUMB_PREFIX}{name}.jpg"
    return posixpath.join(folder, thumb) if folder else thumb


def part_thumb_job_id(key: str) -> str:
    """같은 key 는 같은 RQ job id(글자 · 숫자 · 밑줄만). 320 · 640 의 ``list_thumb*_`` 와 겹치지 않는다."""
    return "part_thumb720_" + hashlib.sha1(key.encode("utf-8")).hexdigest()


def is_part_thumb_source(key: str | None) -> bool:
    """예약 · 만들기 대상 key 인지(비어 있지 않고 파생 파일이 아님). 그림 확장자 판정은 부르는 쪽(``is_part_thumb_image``) 몫."""
    text = (key or "").strip()
    if not text:
        return False
    return not posixpath.basename(text).lower().startswith(_DERIVED_PREFIXES)


def render_part_thumb(raw: bytes) -> bytes:
    """원본 그림 바이트 → 흰 바탕 · 긴 변 720px · 품질 85 JPEG 바이트.

    Args:
        raw: 원본 그림 바이트(PNG 투명 칸 · 팔레트 · EXIF 회전 포함).

    Returns:
        JPEG 바이트.

    Raises:
        OSError: 그림으로 읽을 수 없을 때(PIL ``UnidentifiedImageError`` 포함).
    """
    return render_white_jpeg_thumb(raw, PART_THUMB_LONG_EDGE, quality=PART_THUMB_QUALITY)


def create_part_thumb(storage_key: str, storage=None) -> str:
    """워커 본체: 원본을 읽어 720 작은 그림을 원본 옆에 한 번 저장한다(이미 있으면 건너뜀).

    Args:
        storage_key: 원본 key.
        storage: 시험용 저장소(없으면 지금 쓰는 저장소).

    Returns:
        ``RESULT_*`` 중 하나. 그림 문제로는 예외를 올리지 않는다(원본이 계속 나간다).
    """
    def render(raw: bytes) -> bytes:
        return render_white_jpeg_thumb(raw, PART_THUMB_LONG_EDGE, quality=PART_THUMB_QUALITY,
                                       max_pixels=PART_THUMB_MAX_PIXELS)

    return create_derived_picture(storage_key, out_key=part_thumb_key, render=render,
                                  content_type="image/jpeg", storage=storage)


def create_derived_picture(storage_key: str, *, out_key: Callable[[str], str], render: Callable[[bytes], bytes],
                           content_type: str, storage=None) -> str:
    """원본 한 장에서 파생 그림을 한 번 만들어 둔다(720 작은 그림 · 1,920 큰 그림이 같이 쓴다).

    Args:
        storage_key: 원본 key.
        out_key: 원본 key → 저장 key.
        render: 원본 바이트 → 그림 바이트. 화소 상한을 넘으면 ``ValueError``.
        content_type: 저장할 형식.
        storage: 시험용 저장소(없으면 지금 쓰는 저장소).

    Returns:
        ``RESULT_*`` 중 하나.
    """
    key = (storage_key or "").strip()
    if not is_part_thumb_source(key):
        return RESULT_NOT_IMAGE
    if storage is None:
        storage = get_storage()
    saved_key = out_key(key)
    if storage.object_exists(saved_key):
        return RESULT_EXISTS
    raw = storage.read_file_bytes(key)
    if not raw:
        return RESULT_MISSING
    from PIL import Image

    try:
        data = render(raw)
    except ValueError:
        logger.info("[part-thumb] too large — skip key=%s", key)
        return RESULT_TOO_LARGE
    except (OSError, Image.DecompressionBombError):
        logger.info("[part-thumb] unreadable image — skip key=%s", key)
        return RESULT_UNREADABLE
    if not storage.put_private_bytes(saved_key, data, content_type):
        return RESULT_STORE_FAILED
    return RESULT_STORED
