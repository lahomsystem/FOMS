"""목록에 쓰는 작은 그림을 그려 원본 옆에 둔다."""

from __future__ import annotations

import io
import logging

from PIL import Image, ImageOps

from foms.core.files import get_storage
from foms.services.files.list_thumb import (
    LIST_THUMB_LONG_EDGE,
    LIST_THUMB_MAX_PIXELS,
    LIST_THUMB_QUALITY,
    LIST_THUMB_SIZES,
    is_list_thumb_source,
    list_thumb_key,
)

logger = logging.getLogger("foms.services.files.list_thumb")

#: :func:`create_list_thumb` 결과(로그 · 시험용).
RESULT_STORED = "stored"
RESULT_EXISTS = "exists"
RESULT_NOT_IMAGE = "not_image"
RESULT_MISSING = "missing_source"
RESULT_TOO_LARGE = "too_large"
RESULT_UNREADABLE = "unreadable"
RESULT_STORE_FAILED = "store_failed"


def shrink_on_white(raw: bytes, long_edge: int, *, max_pixels: int | None = None) -> Image.Image:
    """원본 그림 바이트 → 흰 바탕에 EXIF 회전을 맞춰 긴 변 ``long_edge`` px 로 줄인 PIL 그림. 저장 형식은 부른 쪽이 고른다.

    ``max_pixels`` 와 예외는 :func:`render_white_jpeg_thumb` 와 같다.
    """
    with Image.open(io.BytesIO(raw)) as source:
        if max_pixels is not None and source.size[0] * source.size[1] > max_pixels:
            raise ValueError(f"too many pixels: {source.size[0]}x{source.size[1]}")
        if source.format == "JPEG":
            source.draft("RGB", (long_edge * 2, long_edge * 2))  # 큰 사진은 줄여 읽는다
        image = ImageOps.exif_transpose(source).convert("RGBA")
    image.thumbnail((long_edge, long_edge), Image.Resampling.LANCZOS)
    canvas = Image.new("RGB", image.size, (255, 255, 255))
    canvas.paste(image, mask=image.getchannel("A"))  # 투명 칸 = 흰색(검정이 되지 않게)
    return canvas


def render_white_jpeg_thumb(raw: bytes, long_edge: int, *, quality: int = LIST_THUMB_QUALITY,
                            max_pixels: int | None = None) -> bytes:
    """원본 그림 바이트 → 흰 바탕 · EXIF 회전 · 긴 변 ``long_edge`` px · JPEG 바이트.

    생산 파트 작은 그림(720px)과 목록 작은 그림(320px)이 같이 쓴다.

    Args:
        raw: 원본 그림 바이트(PNG 투명 칸 · 팔레트 · EXIF 회전 포함).
        long_edge: 줄인 그림의 긴 변(px). 원본이 더 작으면 키우지 않는다.
        quality: JPEG 품질.
        max_pixels: 주면 머리글의 가로 x 세로가 이 값을 넘을 때 풀기 전에 ``ValueError``.

    Returns:
        JPEG 바이트.

    Raises:
        OSError: 그림으로 읽을 수 없을 때(PIL ``UnidentifiedImageError`` 포함).
        ValueError: ``max_pixels`` 를 넘을 때.
    """
    canvas = shrink_on_white(raw, long_edge, max_pixels=max_pixels)
    out = io.BytesIO()
    canvas.save(out, "JPEG", quality=quality, optimize=True)
    return out.getvalue()


def create_list_thumb(storage_key: str, storage=None, *, size: int = LIST_THUMB_LONG_EDGE) -> str:
    """워커 본체: 원본을 읽어 작은 그림을 만들어 원본 옆에 한 번 저장한다(이미 있으면 건너뜀).

    Args:
        storage_key: 원본 key.
        storage: 시험용 저장소(없으면 지금 쓰는 저장소).
        size: 긴 변(px) — :data:`LIST_THUMB_SIZES` 중 하나(320 기본 · 640 중간 크기).

    Returns:
        ``RESULT_*`` 중 하나. 예외는 올리지 않는다(그림 문제는 건너뜀 — 원본이 계속 나간다).
    """
    key = (storage_key or "").strip()
    if not is_list_thumb_source(key) or size not in LIST_THUMB_SIZES:
        return RESULT_NOT_IMAGE
    if storage is None:
        storage = get_storage()
    thumb_key = list_thumb_key(key, size)
    if storage.object_exists(thumb_key):
        return RESULT_EXISTS
    raw = storage.read_file_bytes(key)
    if not raw:
        return RESULT_MISSING
    try:
        data = render_white_jpeg_thumb(raw, size, max_pixels=LIST_THUMB_MAX_PIXELS)
    except ValueError:
        logger.info("[list-thumb] too large — skip key=%s size=%s", key, size)
        return RESULT_TOO_LARGE
    except (OSError, Image.DecompressionBombError):
        logger.info("[list-thumb] unreadable image — skip key=%s size=%s", key, size)
        return RESULT_UNREADABLE
    if not storage.put_private_bytes(thumb_key, data, "image/jpeg"):
        return RESULT_STORE_FAILED  # 로컬 저장소는 비공개 저장을 받지 않는다 · R2 오류는 다음 예약에서 다시
    return RESULT_STORED
