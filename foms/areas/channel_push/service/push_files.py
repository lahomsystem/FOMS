"""보낼 첨부를 고르고 채널톡이 내려받을 주소를 붙인다."""

from __future__ import annotations

import logging
import os
from types import SimpleNamespace
from typing import Any
from urllib.parse import quote

from foms.areas.channel_push.queries.push_order import attachments_to_choose
from foms.areas.channel_push.service.as_attachments import select_as_push_attachments
from foms.areas.channel_push.service.draft_push import _infer_mime
from foms.areas.channel_push.service.drawing_attachments import (
    current_drawing_storage_keys,
    select_drawing_room_push_attachments,
)
from foms.areas.channel_push.service.policy import MAX_MANUAL_ATTACHMENTS
from foms.areas.channel_push.service.preview import _PREVIEW_CANDIDATE_MAX
from foms.areas.channel_push.service.push_checks import Answer, PushJob, refuse
from foms.core.files import get_storage

__all__ = ["build_files", "choose_attachments"]

logger = logging.getLogger("foms.api.channel.channel_integration")
_FILENAME_FORBIDDEN = '\\/:*?"<>|'


def _rename_drawing_room_files(files: list[dict], customer_name: str | None) -> list[dict]:
    """도면방 파일 이름을 '고객명+도면 번호'로 바꾼다. 한 장이어도 '고객명1', 여러 장이면
    '고객명1', '고객명2' … (확장자 유지). 번호는 현재 전달본 순서 = 도면 번호순."""
    base = ''.join(
        ch for ch in (customer_name or '').strip() if ch not in _FILENAME_FORBIDDEN and ch.isprintable()
    ).strip()
    if not base:
        return files
    renamed = []
    for idx, item in enumerate(files, start=1):
        original = item.get('fileName') or ''
        ext = os.path.splitext(original)[1]
        renamed.append({**item, 'fileName': f"{base}{idx}{ext}"})
    return renamed


def _attachment_disposition(filename: str) -> str:
    """한글 파일 이름도 깨지지 않는 Content-Disposition 값(RFC 6266 filename*)."""
    ext = os.path.splitext(filename)[1]
    ascii_fallback = (filename.encode('ascii', 'ignore').decode().strip() or 'drawing' + ext)
    ascii_fallback = ascii_fallback.replace('"', '')
    return f"attachment; filename=\"{ascii_fallback}\"; filename*=UTF-8''{quote(filename)}"


def _parse_attachment_ids(raw: Any) -> tuple[list[int] | None, str | None]:
    """확인창에서 고른 첨부 번호를 ``(번호 목록, 오류 글)`` 로 읽는다.

    번호 목록이 None 이면 고르지 않은 것이라 서버가 정한 대로 보내고, 빈 목록이면 첨부 없이 글만 보내겠다는 뜻이다.
    """
    if raw is None:
        return None, None
    if not isinstance(raw, list):
        return None, 'attachment_ids 는 배열이어야 합니다.'
    # 한 번에 보내는 수를 넘긴 목록은 앞쪽만 남겨 보낸다. 여기서 거절하면 확인창에서 한 장만 더 골라도 아예 보내지 못한다.
    # 확인창이 보여 줄 수 있는 수보다 긴 목록만 막는다.
    if len(raw) > _PREVIEW_CANDIDATE_MAX:
        return None, f'첨부는 한 번에 최대 {_PREVIEW_CANDIDATE_MAX}개까지 지정할 수 있습니다.'
    ids = []
    for item in raw:
        # 파이썬에서는 True 도 정수라, 따로 막지 않으면 1번 첨부로 읽힌다.
        if isinstance(item, bool) or not isinstance(item, int):
            return None, 'attachment_ids 는 첨부 id(정수) 배열이어야 합니다.'
        if item not in ids:
            ids.append(item)
    return ids, None


def choose_attachments(job: PushJob) -> Answer | None:
    """종류마다 정한 대로 보낼 첨부를 고른다."""
    rows = attachments_to_choose(job.db, job.order.id, job.config['category'], job.saved)
    if job.kind == 'as':
        return _choose_as(job, rows)
    if job.as_round is not None:
        job.attachments = _round_files(job.as_round)
        return None
    if job.kind == 'drawing_room':
        return _choose_current_drawings(job, rows)
    if job.kind == 'drawing':
        # 발주방에는 우리 최종 도면만 보낸다. 협력사가 처음 올린 초안은 이 폴더에 있다.
        rows = [row for row in rows if '/partner_draft/' not in (row.storage_key or '')]
    job.attachments = rows
    return None


def _choose_as(job: PushJob, rows: list[Any]) -> Answer | None:
    """확인창에서 골랐으면 고른 차례 그대로, 아니면 이번 AS 건의 새 사진을 고른다.

    모두 보내면 지난 건의 사진이 섞이고, 한 번에 보내는 수가 옛 사진부터 차서 새 사진이 빠진다.
    """
    chosen, id_error = _parse_attachment_ids(job.payload.get('attachment_ids'))
    if id_error:
        return refuse(id_error, 400)
    if chosen is None:
        job.attachments = select_as_push_attachments(job.saved, rows, job.saved.get(job.config['history_key']))
        return None
    allowed = {row.id: row for row in rows}
    if any(number not in allowed for number in chosen):
        return refuse('이 주문의 AS 첨부가 아닌 파일이 포함됐습니다.', 400)
    job.attachments = [allowed[number] for number in chosen]
    return None


def _round_files(as_round: dict[str, Any]) -> list[Any]:
    """AS 도면은 저장소에만 있고 첨부 표에 줄이 없다. 뒤 단계가 첨부처럼 읽도록 같은 모양으로 만든다."""
    return [
        SimpleNamespace(id=0, storage_key=str(f.get('key') or ''), filename=f.get('filename') or 'AS.png',
                        file_type='image')
        for f in (as_round.get('files') or []) if isinstance(f, dict) and f.get('key')
    ][:MAX_MANUAL_ATTACHMENTS]


def _choose_current_drawings(job: PushJob, rows: list[Any]) -> Answer | None:
    """지금 전달본만 고른다. 전달할 때마다 첨부 줄이 쌓여서 모두 보내면 옛 도면이 섞인다."""
    if not current_drawing_storage_keys(job.order):
        return refuse('전달된 도면이 없습니다. 도면을 먼저 전달한 뒤 도면방 PUSH 를 눌러주세요.', 400)
    job.attachments = select_drawing_room_push_attachments(job.order, rows)
    if job.attachments:
        return None
    # 전달은 했는데 첨부 줄이 지워진 옛 주문이다. 전달하지 않은 것과 다르므로 안내 글도 다르다.
    logger.warning("[채널톡 도면방푸쉬] 전달본 key 는 있으나 첨부행 교집합 0 (order_id=%s)", job.order.id)
    return refuse('현재 전달본 도면을 첨부 목록에서 찾지 못했습니다. 도면을 다시 전달한 뒤 시도해주세요.', 400)


def build_files(job: PushJob) -> None:
    """고른 첨부마다 내려받을 주소를 붙인다. 주소를 못 받은 첨부는 빼고, 이력에 적을 번호도 나갈 파일에 맞춘다."""
    storage = get_storage()
    files, ids, keys = [], [], []
    for att in job.attachments:
        if not att.storage_key:
            continue
        url = storage.get_download_url(att.storage_key, expires_in=3600)
        if url:
            files.append({
                'fileName': att.filename or 'file',
                'url': url,
                'mime': _infer_mime(att.filename or '', att.file_type or 'image'),
            })
            ids.append(att.id)
            keys.append(att.storage_key)
    # 보낼 때도 같은 수로 자르지만, 여기서 함께 잘라야 이력에 적는 번호와 실제로 나간 파일이 어긋나지 않는다.
    job.files = files[:MAX_MANUAL_ATTACHMENTS]
    job.sent_attachment_ids = [] if job.as_round is not None else ids[:MAX_MANUAL_ATTACHMENTS]
    if job.kind == 'drawing_room':
        job.files = _name_after_customer(storage, job.files, keys, job.order.customer_name)


def _name_after_customer(storage: Any, files: list[dict], keys: list[str], customer_name: str | None) -> list[dict]:
    """도면방 파일 이름을 고객 이름으로 바꾼다.

    채널톡은 우리가 적어 보낸 이름이 아니라 내려받은 답에 적힌 이름으로 저장한다. 그래서 그 이름으로 답하는 주소를 새로 받는다.
    """
    renamed = _rename_drawing_room_files(files, customer_name)
    if renamed is files:
        return files
    for item, key in zip(renamed, keys, strict=False):  # 파일은 한도에서 잘려 번호 목록보다 짧을 수 있다
        url = storage.get_download_url(
            key,
            expires_in=3600,
            response_content_disposition=_attachment_disposition(item['fileName']),
        )
        if url:
            item['url'] = url
    return renamed
