"""도면 여러 장을 세로로 이어 붙여 사진 한 장으로 만든다."""

from __future__ import annotations

import io
import logging
import threading
from typing import Any, Optional

from foms.api.share import Image, UnidentifiedImageError, _PILLOW_AVAILABLE
from foms.areas.share.service.customer_target import _MSG_UNAVAILABLE
from foms.areas.share.service.zip import _ZIP_MAX_TOTAL_BYTES
from foms.core.jobs import run_cpu_dedicated

logger = logging.getLogger("foms.api.share")

#: 합본 사진(drawings-sheet.png) 폭 상한. 카톡 인앱에서 길게 눌러 저장하는 용도라
#: 폰 화면(≤430pt) 기준 2~3배면 충분하고, 그 위는 파일만 커진다.
_SHEET_MAX_WIDTH = 1400

#: 합본에서 장과 장 사이 흰 여백(px) — 도면 경계가 붙어 한 장으로 읽히지 않게.
_SHEET_GAP = 16

#: 합본 결과의 총 픽셀 상한. 넘으면 **거절하지 않고** 전체를 비율대로 줄여 맞춘다
#: (고객에게는 이 길 하나뿐이라 거절은 곧 저장 불가다). 줄여도 못 맞추면 503.
#:
#: 값은 iOS 웹뷰 기준이다. 이 사진은 폰에서 화면에 띄워 길게 눌러 저장하는 것이 본 경로라
#: 아이폰이 디코딩할 수 있어야 의미가 있다 — 40MP 는 RGB 로 펼치면 약 120MB 라 인앱
#: 웹뷰에서 통째로 실패할 수 있다. 저장소가 이미 쓰는 iOS 상한과 같은 값으로 맞춘다
#: (static/js/orders/share-contract.js 의 MAX_CANVAS_PIXELS).
_SHEET_MAX_PIXELS = 16_000_000

#: Pillow 가 던지는 좁은 예외 묶음. broad ``except Exception`` 은 failopen 인벤토리
#: 게이트가 잡으므로 쓰지 않는다(UnidentifiedImageError 는 OSError 하위지만 명시한다).
_SHEET_IMAGE_ERRORS: tuple[type[BaseException], ...] = (OSError, ValueError,
                                                        UnidentifiedImageError)
if _PILLOW_AVAILABLE:  # DecompressionBombError 는 Exception 직계라 따로 넣어야 한다
    _SHEET_IMAGE_ERRORS = _SHEET_IMAGE_ERRORS + (Image.DecompressionBombError,)

#: 합본은 프로세스마다 한 번에 하나만 만든다. 큰 합본 하나가 원본 바이트 · 캔버스로 수백 MB 를
#: 쓰므로 여럿이 겹치면 web 메모리가 터진다. R2 를 읽기 **전에** 줄을 세운다(받은 원본도 메모리다).
#: gunicorn 이 gevent 패치를 먼저 하므로(app.py) 이 세마포는 기다리는 동안 다른 요청에 양보한다.
_SHEET_GATE = threading.BoundedSemaphore(1)

# 합본 전용 일꾼 스레드 이름 — 공용 풀(펜 메모 · HEIC · 도면 자르기)과 따로 돈다.
_SHEET_POOL_NAME = 'share-sheet'

#: 합본 줄에서 기다리는 최대 시간(초). 넘으면 "잠시 후 다시" 503 — 무한 대기로 요청을 쌓지 않는다.
_SHEET_WAIT_SECONDS = 20.0

#: ZIP 과 같은 규칙(일부만 담긴 결과물 금지)을 '사진' 표현으로.
_MSG_SHEET_PARTIAL = ('일부 도면을 불러오지 못해 사진 한 장으로 만들 수 없습니다. '
                      '이전 화면에서 하나씩 저장해 주세요.')

_MSG_SHEET_TOO_LARGE = ('도면이 너무 커서 사진 한 장으로 만들 수 없습니다. '
                        '이전 화면에서 하나씩 저장해 주세요.')


def _flatten_image(blob: bytes):
    """원본 바이트를 흰 배경 위 RGB 이미지로 편다(합본 캔버스에 붙일 수 있는 형태).

    투명 PNG 를 그냥 ``convert('RGB')`` 하면 투명한 부분이 **검게** 나온다 — 도면은
    배경이 투명한 경우가 흔해서 그대로 두면 새까만 장이 섞인다.

    Args:
        blob: 이미지 원본 바이트.

    Returns:
        RGB 모드 :class:`PIL.Image.Image` (호출자가 close 책임).
    """
    with Image.open(io.BytesIO(blob)) as im:
        im.load()
        if im.mode in ('RGBA', 'LA') or (im.mode == 'P' and 'transparency' in im.info):
            rgba = im.convert('RGBA')
            flat = Image.new('RGB', rgba.size, (255, 255, 255))
            flat.paste(rgba, mask=rgba.split()[-1])
            rgba.close()
            return flat
        return im.convert('RGB')


def _sheet_layout(sizes: list[tuple[int, int]], width: int, gaps: int) -> tuple[list[int], int]:
    """주어진 통일 폭에서 각 장의 높이와 합본 전체 높이를 계산한다.

    Args:
        sizes: 원본 ``(폭, 높이)`` 목록(머리만 읽어 얻은 값).
        width: 통일할 폭(px).
        gaps: 장 사이 여백의 총합(px).

    Returns:
        ``(장별 높이 목록, 합본 전체 높이)``.
    """
    heights = [max(1, round(height * width / src_width)) for src_width, height in sizes]
    return heights, sum(heights) + gaps


def _sheet_plan(sizes: list[tuple[int, int]], *,
                share_id: int) -> tuple[Optional[int], list[int], int]:
    """합본 폭 · 장별 높이 · 전체 높이를 정한다(픽셀 상한을 넘으면 비율대로 줄여 맞춘다).

    Args:
        sizes: 원본 ``(폭, 높이)`` 목록.
        share_id: 로그 식별자.

    Returns:
        ``(폭, 장별 높이, 전체 높이)``. 줄여도 못 맞추면 폭 자리가 ``None``.
    """
    width = min(max(src_width for src_width, _ in sizes), _SHEET_MAX_WIDTH)
    gaps = _SHEET_GAP * (len(sizes) - 1)
    heights, total = _sheet_layout(sizes, width, gaps)
    # 반올림·여백 때문에 한 번에 딱 안 맞을 수 있어 몇 번 더 조인다.
    for _ in range(4):
        if width * total <= _SHEET_MAX_PIXELS or width <= 1:
            break
        shrink = (_SHEET_MAX_PIXELS / (width * total)) ** 0.5
        width = max(1, int(width * shrink))
        heights, total = _sheet_layout(sizes, width, gaps)
    if width * total > _SHEET_MAX_PIXELS:
        logger.error('공유 합본 사진 축소 실패: share_id=%s px=%s limit=%s files=%s',
                     share_id, width * total, _SHEET_MAX_PIXELS, len(sizes))
        return None, heights, total
    return width, heights, total


def _paste_resized(sheet, blob: bytes, width: int, height: int, offset: int) -> None:
    """원본 한 장을 풀어 줄여 붙이고 바로 닫는다 — 원본은 한 번에 한 장만 메모리에 있다."""
    source = _flatten_image(blob)
    try:
        resized = source.resize((width, height), Image.Resampling.LANCZOS)
    finally:
        source.close()
    try:
        sheet.paste(resized, (0, offset))
    finally:
        resized.close()


def _compose_drawing_sheet(blobs: list[bytes], *,
                           share_id: int) -> tuple[Optional[bytes], Optional[str]]:
    """도면 이미지들을 세로로 이어 붙인 합본 PNG 를 만든다.

    카카오톡 인앱 웹뷰는 ``<a download>`` 를 무시하고 ``window.print()`` 도 없다.
    남는 길은 **이미지를 길게 눌러 사진첩에 저장**뿐이라, 여러 장을 한 장으로 합쳐
    한 번의 롱프레스로 전부 가져가게 한다(ZIP 은 폰에서 풀 수단이 없다).

    폭은 가장 넓은 장 기준으로 통일하되 :data:`_SHEET_MAX_WIDTH` 를 상한으로 둔다.
    총 픽셀이 :data:`_SHEET_MAX_PIXELS` 를 넘으면 **거절하지 않고** 비율대로 줄여
    맞춘다 — 여기서 거절하면 고객이 도면을 받을 길이 아예 없어진다.

    두 바퀴로 돈다(설계서 2026-12-21 3.2). 첫 바퀴는 머리만 읽어 크기로 배치를 정하고,
    둘째 바퀴는 한 장씩 풀어 줄여 붙이고 바로 닫는다 — 예전처럼 모든 장을 원본 크기로
    한꺼번에 풀어 들지 않는다. 줄이기는 그대로 LANCZOS 이고 미리 줄여 읽기(draft)는 쓰지 않는다
    (도면의 가는 선이 뭉개진다). 그래서 결과 바이트는 예전과 같다. DB · 저장소 · ``request`` 를
    쓰지 않는 순수 계산이라 :func:`run_cpu_dedicated` 로 넘길 수 있다.

    Args:
        blobs: 이미지 원본 바이트 목록(순서 = 화면 카드 순서).
        share_id: 로그 식별자(토큰 원문은 남기지 않는다).

    Returns:
        성공이면 ``(png 바이트, None)``. 실패면 ``(None, 고객 안내 문구)``.
    """
    if not _PILLOW_AVAILABLE:
        logger.error('공유 합본 사진 fail-closed: Pillow 미설치 (share_id=%s)', share_id)
        return None, _MSG_UNAVAILABLE

    sheet = None
    try:
        sizes: list[tuple[int, int]] = []
        for blob in blobs:
            with Image.open(io.BytesIO(blob)) as head:  # 머리만 읽는다(풀지 않음)
                sizes.append(head.size)

        width, heights, total = _sheet_plan(sizes, share_id=share_id)
        if width is None:
            return None, _MSG_SHEET_TOO_LARGE

        sheet = Image.new('RGB', (width, total), (255, 255, 255))
        offset = 0
        for blob, height in zip(blobs, heights):
            _paste_resized(sheet, blob, width, height, offset)
            offset += height + _SHEET_GAP
        buffer = io.BytesIO()
        sheet.save(buffer, format='PNG')
        return buffer.getvalue(), None
    except _SHEET_IMAGE_ERRORS:
        # broad catch 금지(failopen 인벤토리) — Pillow 가 실제로 던지는 타입만 잡는다.
        logger.error('공유 합본 사진 합성 실패: share_id=%s files=%d',
                     share_id, len(blobs), exc_info=True)
        return None, _MSG_SHEET_PARTIAL
    finally:
        if sheet is not None:
            sheet.close()


def _compose_sheet_job(blobs: list[bytes], share_id: int) -> tuple[Optional[bytes], Optional[str]]:
    """:func:`run_cpu_dedicated` 에 넘기는 모양(위치 인자만)으로 :func:`_compose_drawing_sheet` 를 부른다."""
    return _compose_drawing_sheet(blobs, share_id=share_id)


def _read_sheet_blobs(storage: Any, images: list[dict[str, str]],
                      share_id: int) -> tuple[Optional[list[bytes]], Optional[str]]:
    """합본에 쓸 원본 바이트를 R2 에서 읽는다(트랜잭션 밖에서 부른다).

    받은 원본 바이트 합계에 ZIP 과 같은 상한(:data:`_ZIP_MAX_TOTAL_BYTES`)을 둔다.

    Args:
        storage: R2 저장소.
        images: ``{key, filename}`` 목록.
        share_id: 로그 식별자.

    Returns:
        성공이면 ``(바이트 목록, None)``. 실패면 ``(None, 고객 안내 문구)``.
    """
    blobs: list[bytes] = []
    total_bytes = 0
    for entry in images:
        blob = storage.read_file_bytes(entry['key'])
        if blob is None:
            # ZIP 과 같은 규칙 — 일부만 담긴 결과물을 내보내지 않는다. 고객은 버튼
            # 라벨("전체 저장 N장")을 믿고 다 받았다고 생각한다.
            logger.error('공유 합본 사진 원본 읽기 실패: share_id=%s key=%s',
                         share_id, entry['key'])
            return None, _MSG_SHEET_PARTIAL
        total_bytes += len(blob)
        if total_bytes > _ZIP_MAX_TOTAL_BYTES:
            logger.error('공유 합본 사진 용량 초과: share_id=%s bytes=%s limit=%s files=%s',
                         share_id, total_bytes, _ZIP_MAX_TOTAL_BYTES, len(images))
            return None, _MSG_SHEET_TOO_LARGE
        blobs.append(blob)
    return blobs, None


def _build_sheet_png(storage: Any, images: list[dict[str, str]],
                     share_id: int) -> tuple[Optional[bytes], Optional[str]]:
    """줄을 서서(프로세스마다 한 번에 하나) 원본을 읽고 합본을 만든다.

    R2 를 읽기 **전에** 줄을 선다 — 받은 원본도 메모리라, 기다리는 요청들이 먼저 원본을 들고
    있으면 줄을 세운 뜻이 없다. :data:`_SHEET_WAIT_SECONDS` 넘게 기다리면 "잠시 후 다시" 로 돌려보낸다.

    Returns:
        성공이면 ``(png 바이트, None)``. 실패면 ``(None, 고객 안내 문구)``.
    """
    if not _SHEET_GATE.acquire(timeout=_SHEET_WAIT_SECONDS):
        logger.warning('공유 합본 사진 줄 대기 초과: share_id=%s wait=%ss',
                       share_id, _SHEET_WAIT_SECONDS)
        return None, _MSG_UNAVAILABLE
    try:
        blobs, message = _read_sheet_blobs(storage, images, share_id)
        if blobs is None:
            return None, message
        return run_cpu_dedicated(_SHEET_POOL_NAME, _compose_sheet_job, blobs, share_id)
    finally:
        _SHEET_GATE.release()
