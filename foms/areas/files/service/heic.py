"""아이폰 사진(HEIC)을 JPG 로 바꾼다."""

from __future__ import annotations

import io
import logging
from typing import Any, Optional

import pillow_heif
from werkzeug.datastructures import FileStorage

from foms.core.jobs import run_cpu
from foms.services.error_logging import words_for_screen

logger = logging.getLogger("foms.services.files.heic_convert")
HEIC_EXTS = frozenset({"heic", "heif"})

#: 풀었을 때 화소 상한 — 아이폰 48MP 원본도 들어오고, 일부러 부풀린 파일은 막는다.
MAX_PIXELS = 80_000_000

#: 우리 직원 화면이 올리기 전에 사진을 줄이는 규격(static/js/runtime/upload-progress.js compressImageFile · 품질 0.8)과 같게.
LONG_SIDE = 1920
JPEG_QUALITY = 80
ERR_OPEN = "HEIC 사진을 열지 못했습니다. jpg 로 바꿔 올려 주세요."
ERR_PIXELS = "사진이 너무 큽니다. 크기를 줄여 올려 주세요."


def heic_to_jpeg(data: bytes) -> bytes:
    """HEIC 바이트 → JPEG 바이트(긴 변 1920px · 품질 80, 방향은 HEIC 정보대로). 못 열면 ``ValueError``(사용자 문구)."""
    if not data or not pillow_heif.is_supported(data):
        raise ValueError(ERR_OPEN)
    heif = pillow_heif.open_heif(data, convert_hdr_to_8bit=True)
    if heif.size[0] * heif.size[1] > MAX_PIXELS:
        raise ValueError(ERR_PIXELS)
    image = heif.to_pillow().convert("RGB")
    image.thumbnail((LONG_SIDE, LONG_SIDE))  # 우리 화면 사진 줄이기와 같은 규격(긴 변 1920px · 품질 80)
    out = io.BytesIO()
    image.save(out, "JPEG", quality=JPEG_QUALITY, optimize=True)
    return out.getvalue()


def jpeg_if_heic(file: Any) -> tuple[Any, Optional[str]]:
    """올린 파일이 HEIC/HEIF 면 JPEG ``FileStorage``(이름 ``.jpg``)로 바꿔 돌려준다. 아니면 그대로. 실패하면 (원본, 문구)."""
    name = str(getattr(file, "filename", "") or "")
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if ext not in HEIC_EXTS:
        return file, None
    return _converted(file, name)


def jpeg_if_heic_inside(file: Any) -> tuple[Any, Optional[str]]:
    """:func:`jpeg_if_heic` 와 같되 이름이 아니라 내용으로 HEIC 인지 본다(이름이 ``.jpg`` 인 HEIC 도 온다)."""
    file.stream.seek(0)
    is_heic = pillow_heif.is_supported(file.stream.read(64))
    file.stream.seek(0)
    if not is_heic:
        return file, None
    return _converted(file, str(getattr(file, "filename", "") or "photo"))


def _converted(file: Any, name: str) -> tuple[Any, Optional[str]]:
    try:
        data = run_cpu(heic_to_jpeg, file.read())  # 변환은 web 의 다른 요청을 멈추지 않게 옆 스레드에서
    except ValueError as exc:
        return file, words_for_screen(exc, ERR_OPEN, "heic")
    except Exception:  # noqa: BLE001 — 깨진 HEIC 는 사용자 문구로 돌려주고 기록만 남긴다
        logger.warning("[HEIC] JPEG 로 바꾸지 못함 name=%s", name, exc_info=True)
        return file, ERR_OPEN
    return FileStorage(stream=io.BytesIO(data), filename=name.rsplit(".", 1)[0] + ".jpg", content_type="image/jpeg"), None
