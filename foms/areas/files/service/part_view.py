"""생산 도면을 크게 볼 때 쓰는 가벼운 그림을 그려 원본 옆에 둔다."""

from __future__ import annotations

import hashlib
import io
import posixpath

from foms.areas.files.service.list_thumb import shrink_on_white
from foms.areas.files.service.part_thumb import (
    PART_THUMB_MAX_PIXELS,
    create_derived_picture,
)

#: 큰 그림 긴 변(px) · WebP 품질 · 저장 이름 접두 · 응답 형식.
PART_VIEW_LONG_EDGE = 1920
PART_VIEW_QUALITY = 80
PART_VIEW_PREFIX = "pview1920_"
PART_VIEW_CONTENT_TYPE = "image/webp"


def part_view_key(key: str) -> str:
    """원본 key → 큰 그림 저장 key(원본 옆 ``pview1920_<원본 이름>.webp``)."""
    folder, name = posixpath.split(key)
    view = f"{PART_VIEW_PREFIX}{name}.webp"
    return posixpath.join(folder, view) if folder else view


def part_view_job_id(key: str) -> str:
    """같은 key 는 같은 RQ job id. 720 의 ``part_thumb720_`` 과 겹치지 않는다."""
    return "part_view1920_" + hashlib.sha1(key.encode("utf-8")).hexdigest()


def render_part_view(raw: bytes) -> bytes:
    """원본 그림 바이트 → 흰 바탕 · 긴 변 1,920px · 품질 80 WebP 바이트.

    Args:
        raw: 원본 그림 바이트(PNG 투명 칸 · 팔레트 · EXIF 회전 포함).

    Returns:
        WebP 바이트.

    Raises:
        OSError: 그림으로 읽을 수 없을 때.
        ValueError: 화소가 :data:`PART_THUMB_MAX_PIXELS` 를 넘을 때.
    """
    canvas = shrink_on_white(raw, PART_VIEW_LONG_EDGE, max_pixels=PART_THUMB_MAX_PIXELS)
    out = io.BytesIO()
    canvas.save(out, "WEBP", quality=PART_VIEW_QUALITY)
    return out.getvalue()


def create_part_view(storage_key: str, storage=None) -> str:
    """워커 본체: 원본을 읽어 큰 그림을 원본 옆에 한 번 저장한다(이미 있으면 건너뜀).

    Args:
        storage_key: 원본 key.
        storage: 시험용 저장소(없으면 지금 쓰는 저장소).

    Returns:
        ``part_thumb`` 의 ``RESULT_*`` 중 하나.
    """
    return create_derived_picture(storage_key, out_key=part_view_key, render=render_part_view,
                                  content_type=PART_VIEW_CONTENT_TYPE, storage=storage)
