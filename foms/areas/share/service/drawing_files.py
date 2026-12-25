"""고객에게 보여 줄 도면 파일을 고르고 내려받는 이름을 짓는다."""

from __future__ import annotations

import re
import urllib.parse
from typing import Any

from foms.areas.attachments.service.permissions import is_partner_original_key
from foms.core.db import db_session
from foms.services.drawing_confirm_cleanup import superseded_drawing_keys
from foms.services.orders.drawing_transfer import _is_drawing_key
from models import Order, OrderAttachment

#: presigned URL 수명(초) — 열람 페이지 체류 5분 초과 시 이미지 fetch 는 실패하고
#: 템플릿의 onerror 안내("새로고침")가 표면화한다(플랜 T2, 수용된 엣지).
_PRESIGN_SECONDS = 300
_IMAGE_EXTS = ('.png', '.jpg', '.jpeg', '.gif', '.webp', '.bmp', '.avif')

#: zip 항목명·다운로드 파일명에서 지우는 문자(경로 구분자·윈도 예약문자·제어문자).
_UNSAFE_NAME_CHARS = re.compile(r'[\\/:*?"<>|\x00-\x1f]')


def _attachment_disposition(filename: str) -> str:
    """다운로드 강제용 Content-Disposition 값(한글 파일명 RFC 5987 인코딩).

    Args:
        filename: 원본 파일명.

    Returns:
        ``attachment; filename*=UTF-8''<인코딩>`` — R2/S3 presign 의
        ResponseContentDisposition 파라미터로 쓰면 브라우저가 열지 않고 저장한다.
    """
    quoted = urllib.parse.quote(filename, safe='')
    return f"attachment; filename*=UTF-8''{quoted}"


def _is_image(filename: str) -> bool:
    """확장자 기준 이미지 여부(갤러리 카드 vs 다운로드 링크 분기).

    Args:
        filename: 파일명 또는 storage key.

    Returns:
        이미지 확장자면 True.
    """
    return filename.lower().endswith(_IMAGE_EXTS)


def _collect_drawing_files(order: Order) -> list[dict[str, str]]:
    """주문의 도면 파일 ``{key, filename}`` 목록(주문 격리 필수).

    ``OrderAttachment(category='drawing')`` (soft delete 는 전역 visibility 필터가
    제외) + structured_data ``drawing_current_files`` 를 합치되, sd 쪽 key 는
    ``_is_drawing_key`` **allow-list 만** 통과시킨다(타 주문·실측 첨부 유출 차단 —
    deny-list 단독 금지, 플랜 T2). key 기준 dedupe.

    첨부 쪽에서는 **교체된 옛 도면**(전달 이력에 올랐지만 지금 현재본에 없는 key —
    :func:`superseded_drawing_keys`)을 뺀다. 고객컨펌 완료가 옛 도면을 지우지 않게 된 뒤
    (2026-09-29) 이 행들이 남기 때문이다. 확정 전 재전달 직후에 1차·2차가 섞여 보이던
    것도 같은 규칙으로 사라진다. 전달 이력에 오른 적 없는 도면 행(첨부 탭 업로드, M10 때문에
    전달에 실패한 모달 업로드)은 확정 전·뒤 모두 보인다 — 예전에는 확정 때 지워졌다(원장 1차 리뷰 R1, 2차 M10).

    Args:
        order: 대상 주문(활성 검증은 호출자 소관).

    Returns:
        도면 파일 목록(첨부 → sd 순서 유지).
    """
    files: list[dict[str, str]] = []
    seen: set[str] = set()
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
        if not key or key in seen or key in superseded:
            continue
        # 협력사 초안은 도면팀이 고쳐 넘기기 전 참고 자료다 — 고객에게 도면으로 보이지 않게 뺀다.
        if is_partner_original_key(key):
            continue
        seen.add(key)
        files.append({'key': key,
                      'filename': att.filename or key.rsplit('/', 1)[-1]})
    sd = order.structured_data or {}
    for entry in (sd.get('drawing_current_files') or []):
        if not isinstance(entry, dict):
            continue
        key = (entry.get('key') or '').strip()
        if not key or key in seen or not _is_drawing_key(order.id, key):
            continue
        seen.add(key)
        files.append({'key': key,
                      'filename': entry.get('filename') or key.rsplit('/', 1)[-1]})
    return files


def _safe_name_part(value: Any, fallback: str, *, limit: int = 40) -> str:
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
    cleaned = _UNSAFE_NAME_CHARS.sub('', str(value or '')).strip().strip('.')
    return cleaned[:limit] or fallback
