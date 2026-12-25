"""그림 둘레의 빈 여백을 잘라 낸다.

여백이 아닌 곳을 자르면 원본을 잃으므로, 여백인지 분명하지 않으면 자르지 않는다. 투명한 곳이 있는 그림은 투명한
곳만 여백으로 보고, 없으면 네 모서리의 색이 같을 때만 그 색을 여백으로 본다.
"""

from __future__ import annotations

import io
import logging
from typing import NamedTuple, Optional

try:  # Pillow 가 없어도 그림 올리기는 되어야 한다.
    from PIL import Image, ImageChops

    PILLOW_AVAILABLE = True
except ImportError:  # pragma: no cover — 서버에는 늘 있다
    PILLOW_AVAILABLE = False

logger = logging.getLogger(__name__)
__all__ = ["TrimResult", "trim_uniform_margins", "MIN_SIDE", "MAX_KEEP_RATIO"]

#: 이보다 화소가 많은 그림은 풀다가 메모리가 모자랄 수 있어 자르지 않는다. 펜 기록이 받는 도면 크기와 같다.
MAX_TRIM_PIXELS = 40_000_000

#: 자른 그림의 한 변이 이보다 짧으면(px) 여백을 잘못 본 것으로 치고 자르지 않는다.
MIN_SIDE = 32

#: 자르고 남은 넓이가 원본의 이 비율 이상이면 여백이 없는 것으로 치고 자르지 않는다.
MAX_KEEP_RATIO = 0.98

#: 네 모서리의 색이 이만큼까지 달라도 같은 색으로 본다(0-255). JPEG 는 저장할 때마다 색이 조금씩 달라진다.
CORNER_TOLERANCE = 6

#: 여백 색과 이만큼까지 다른 점은 여백으로 본다(0-255).
BACKGROUND_TOLERANCE = 10

#: 불투명도가 이 값 이하인 점은 투명한 것으로 본다(0-255).
ALPHA_TOLERANCE = 8

#: 여백을 자르는 그림의 확장자. GIF 는 움직이는 그림일 수 있어 뺀다.
TRIMMABLE_EXTENSIONS = ('.png', '.jpg', '.jpeg', '.webp')

_FORMAT_BY_EXT = {
    '.png': 'PNG',
    '.jpg': 'JPEG',
    '.jpeg': 'JPEG',
    '.webp': 'WEBP',
}


class TrimResult(NamedTuple):
    """여백을 자른 그림. ``data`` 는 원본과 같은 형식의 내용이고, 크기는 자른 뒤와 자르기 전의 것이다(px)."""

    data: bytes
    width: int
    height: int
    original_width: int
    original_height: int


def _alpha_bbox(image: "Image.Image") -> Optional[tuple]:
    """투명하지 않은 부분의 자리(왼쪽 · 위 · 오른쪽 · 아래). 투명한 곳이 없거나 모두 투명하면 None."""
    if image.mode not in ('RGBA', 'LA') and 'transparency' not in image.info:
        return None
    rgba = image.convert('RGBA')
    alpha = rgba.getchannel('A')
    if alpha.getextrema()[0] > ALPHA_TOLERANCE:
        return None  # 투명한 곳이 없으니 모서리 색으로 가린다
    mask = alpha.point(lambda a: 255 if a > ALPHA_TOLERANCE else 0)
    return mask.getbbox()


def _uniform_background_bbox(image: "Image.Image") -> Optional[tuple]:
    """네 모서리의 색이 같으면 그 색이 아닌 부분의 자리를 준다. 모서리가 제각각이거나 모두 그 색이면 None."""
    rgb = image.convert('RGB')
    width, height = rgb.size
    if width < 2 or height < 2:
        return None
    corners = [
        rgb.getpixel((0, 0)),
        rgb.getpixel((width - 1, 0)),
        rgb.getpixel((0, height - 1)),
        rgb.getpixel((width - 1, height - 1)),
    ]
    for channel in range(3):
        values = [c[channel] for c in corners]
        if max(values) - min(values) > CORNER_TOLERANCE:
            return None  # 사진처럼 여백이라 부를 색이 없다
    background = tuple(sum(c[i] for c in corners) // 4 for i in range(3))
    diff = ImageChops.difference(rgb, Image.new('RGB', rgb.size, background))
    mask = diff.convert('L').point(lambda v: 255 if v > BACKGROUND_TOLERANCE else 0)
    return mask.getbbox()


def _encode(image: "Image.Image", fmt: str, original: "Image.Image") -> bytes:
    """자른 그림을 원본과 같은 형식으로 다시 저장한다."""
    buffer = io.BytesIO()
    if fmt == 'JPEG':
        image.convert('RGB').save(buffer, format='JPEG', quality=92, optimize=True)
    elif fmt == 'WEBP':
        image.save(buffer, format='WEBP', quality=92)
    else:
        save_kwargs = {}
        if original.mode == 'P' and 'transparency' in original.info:
            save_kwargs['transparency'] = original.info['transparency']
        image.save(buffer, format='PNG', **save_kwargs)
    return buffer.getvalue()


def _content_box(image: "Image.Image") -> Optional[tuple]:
    """여백을 뺀 그림의 자리. 여백이 없거나 여백인지 분명하지 않으면 None."""
    if image.width <= 0 or image.height <= 0:
        return None
    box = _alpha_bbox(image)
    if box is None:
        box = _uniform_background_bbox(image)
    if not box:
        return None
    width, height = box[2] - box[0], box[3] - box[1]
    if width < MIN_SIDE or height < MIN_SIDE:
        return None
    kept = (width * height) / float(image.width * image.height)
    return None if kept >= MAX_KEEP_RATIO else box


def trim_uniform_margins(data: bytes, *, ext: str) -> Optional[TrimResult]:
    """그림 둘레의 빈 여백을 자른다.

    :param data: 원본 그림의 내용.
    :param ext: 확장자(``.png`` 처럼 점 포함). 자를 수 있는 그림인지 가린다.
    :returns: 자른 그림. 자르지 않았으면 None 이고, 부르는 쪽은 원본을 그대로 쓴다.
    """
    if not PILLOW_AVAILABLE or not data:
        return None
    ext = (ext or '').lower()
    if ext not in TRIMMABLE_EXTENSIONS:
        return None
    try:
        with Image.open(io.BytesIO(data)) as image:
            if image.width * image.height > MAX_TRIM_PIXELS:
                return None  # 그림을 풀기 전에 멈춘다
            image.load()
            box = _content_box(image)
            if box is None:
                return None
            cropped = image.crop(box)
            encoded = _encode(cropped, _FORMAT_BY_EXT.get(ext, 'PNG'), image)
            return TrimResult(encoded, *cropped.size, *image.size)
    except Exception:
        logger.warning("image margin trim failed (원본 유지)", exc_info=True)
        return None
