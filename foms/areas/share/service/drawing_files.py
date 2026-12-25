"""고객에게 보여 줄 도면 파일을 고르고 내려받는 이름을 짓는다."""

from __future__ import annotations

import logging
import re
import urllib.parse
from typing import Any, NamedTuple

from foms.areas.attachments.service.permissions import is_partner_original_key
from foms.core.db import db_session
from foms.services.drawing_confirm_cleanup import superseded_drawing_keys
from foms.services.orders.drawing_transfer import _is_drawing_key
from models import Order, OrderAttachment

logger = logging.getLogger("foms.api.share")

#: 도면 주소가 살아 있는 시간(초). 지나면 화면이 새로고침하라고 안내한다.
_PRESIGN_SECONDS = 300
_IMAGE_EXTS = ('.png', '.jpg', '.jpeg', '.gif', '.webp', '.bmp', '.avif')

#: zip 항목명·다운로드 파일명에서 지우는 문자(경로 구분자·윈도 예약문자·제어문자).
UNSAFE_NAME_CHARS = re.compile(r'[\\/:*?"<>|\x00-\x1f]')


def attachment_disposition(filename: str) -> str:
    """다운로드 강제용 Content-Disposition 값(한글 파일명 RFC 5987 인코딩).

    Args:
        filename: 원본 파일명.

    Returns:
        ``attachment; filename*=UTF-8''<인코딩>`` — R2/S3 presign 의
        ResponseContentDisposition 파라미터로 쓰면 브라우저가 열지 않고 저장한다.
    """
    quoted = urllib.parse.quote(filename, safe='')
    return f"attachment; filename*=UTF-8''{quoted}"


def is_image(filename: str) -> bool:
    """확장자 기준 이미지 여부(갤러리 카드 vs 다운로드 링크 분기).

    Args:
        filename: 파일명 또는 storage key.

    Returns:
        이미지 확장자면 True.
    """
    return filename.lower().endswith(_IMAGE_EXTS)


def collect_drawing_files(order: Order) -> list[dict[str, str]]:
    """고객에게 보여 줄 이 주문의 도면 ``{key, filename}`` 을 첨부, 전달 도면 차례로 모은다.

    같은 파일은 한 번만 담는다. 새 도면으로 바뀐 옛 도면과, 도면팀이 고치기 전인 협력사 초안은 뺀다.
    전달 도면은 이 주문의 도면 자리에 있는 것만 담아 남의 주문 파일이 섞이지 않게 한다.

    Args:
        order: 살아 있는 것을 확인한 주문.

    Returns:
        도면 파일 목록.
    """
    names: dict[str, str] = {}
    superseded = superseded_drawing_keys(order.structured_data)
    attachments = (
        db_session.query(OrderAttachment)
        .filter(OrderAttachment.order_id == order.id,
                OrderAttachment.category == 'drawing')
        .order_by(OrderAttachment.id.asc())
        .all()
    )
    for att in attachments:
        key = (att.storage_key or '').strip()
        if key and key not in names and key not in superseded and not is_partner_original_key(key):
            names[key] = att.filename or key.rsplit('/', 1)[-1]
    for entry in ((order.structured_data or {}).get('drawing_current_files') or []):
        if not isinstance(entry, dict):
            continue
        key = (entry.get('key') or '').strip()
        if key and key not in names and _is_drawing_key(order.id, key):
            names[key] = entry.get('filename') or key.rsplit('/', 1)[-1]
    return [{'key': key, 'filename': filename} for key, filename in names.items()]


def safe_name_part(value: Any, fallback: str, *, limit: int = 40) -> str:
    """다운로드 파일명에 넣을 조각을 살균한다(고객명 등 사용자 입력 유래).

    경로 구분자·윈도 예약문자·제어문자를 지우고 길이를 자른다. 남는 게 없으면
    ``fallback`` 을 쓴다 — 빈 조각이 ``도면__4114.zip`` 같은 모양을 만들지 않게.

    Args:
        value: 원본 값(고객명 등).
        fallback: 살균 후 비었을 때 쓸 대체 문자열.
        limit: 최대 길이.

    Returns:
        파일명에 넣어도 안전한 문자열.
    """
    cleaned = UNSAFE_NAME_CHARS.sub('', str(value or '')).strip().strip('.')
    return cleaned[:limit] or fallback


class DrawingLinks(NamedTuple):
    """화면에 싣는 도면 주소. 사진 · 사진이 아닌 파일 · 저장할 수 있는 파일."""

    cards: list[dict[str, str]]
    extra_files: list[dict[str, str]]
    download_files: list[dict[str, str]]


def drawing_links(storage: Any, files: list[dict[str, str]], share_id: int) -> DrawingLinks:
    """도면마다 여는 주소와 저장하는 주소를 만든다. 여는 주소를 못 만든 도면은 뺀다.

    Args:
        storage: 버킷 저장소.
        files: ``{key, filename}`` 목록.
        share_id: 로그에 적을 공유 번호.

    Returns:
        사진과 그 밖의 파일로 나눈 주소.
    """
    links = DrawingLinks([], [], [])
    for entry in files:
        url = storage.get_download_url(entry['key'], expires_in=_PRESIGN_SECONDS)
        if not url:
            logger.warning('공유 열람 presign 실패: share_id=%s key=%s', share_id, entry['key'])
            continue
        download_url = storage.get_download_url(
            entry['key'], expires_in=_PRESIGN_SECONDS,
            response_content_disposition=attachment_disposition(entry['filename']))
        # 저장 주소를 도면과 한 묶음에 실어야 앞 도면이 빠져도 다른 파일을 가리키지 않는다.
        item = {'url': url, 'label': entry['filename'], 'download_url': download_url or ''}
        (links.cards if is_image(entry['filename']) else links.extra_files).append(item)
        if download_url:
            links.download_files.append({'url': download_url, 'label': entry['filename']})
    return links
