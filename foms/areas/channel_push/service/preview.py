"""보내기 전에 보여 줄 글과 첨부 후보를 모은다."""

from typing import Any

from foms.areas.channel_push.service.drawing_attachments import select_drawing_room_push_attachments
from foms.areas.channel_push.service.drawing_room_message import build_drawing_room_push_text
from foms.areas.channel_push.service.manager_room import resolve_manager_room
from foms.services.orders.as_log import decorate_entry

# 전송 확인창에 내려보내는 첨부 후보 상한(미선택분 포함). 전송 상한(20)보다 넉넉해야
# 사용자가 기본 선정 밖의 파일을 되살릴 수 있다.
_PREVIEW_CANDIDATE_MAX = 40


def _as_log_labels(sd: dict) -> dict:
    """as_log 항목 id → ``1차 · 방안 8/13`` 출처 표기. 확인창에서 파일 출처를 보여준다."""
    entries = (sd.get('shipment') or {}).get('as_log')
    if not isinstance(entries, list):
        return {}
    labels = {}
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        log_id = str(entry.get('id') or '')
        if not log_id:
            continue
        decorated = decorate_entry(entry)
        stamp = str(decorated.get('ts_abs') or '')[:10]
        month_day = ''
        if len(stamp) == 10 and stamp[4] == '-':
            month_day = f" {int(stamp[5:7])}/{int(stamp[8:10])}"
        labels[log_id] = f"{decorated['round']}차 · {decorated['type_label']}{month_day}"
    return labels


def _drawing_room_preview_files(selected: list, storage: Any) -> list[dict]:
    """도면방 미리보기 파일 목록 — 선정분만 내린다(도면방은 사용자 재선택이 없다).

    Args:
        selected: ``select_drawing_room_push_attachments`` 결과(전송 순서).
        storage: 스토리지 서비스(서명 URL 발급).

    Returns:
        ``[{filename, url, is_image, selected, source}]``.
    """
    files = []
    for att in selected:
        if not att.storage_key:
            continue
        preview_key = att.thumbnail_key or att.storage_key
        files.append({
            'filename': att.filename or 'file',
            'url': storage.get_download_url(preview_key, expires_in=3600),
            'is_image': (att.file_type or 'image') == 'image',
            'selected': True,
            'source': '현재 전달본',
        })
    return files


def _drawing_room_preview_payload(order: Any, attachments: list, storage: Any, db: Any = None) -> dict:
    """도면방 PUSH 미리보기 payload — 전송과 **같은 선택자**를 쓴다(미리보기 = 실제).

    담당자 개인방도 **전송과 같은 해석기**로 미리 보여준다. 누르기 전에 어느 방으로
    나가는지 알아야 하고, 발송 없이 매칭을 확인할 수 있는 유일한 자리이기도 하다.

    Args:
        order: 대상 주문.
        attachments: 그 주문의 ``category='drawing'`` 첨부.
        storage: 스토리지 서비스.
        db: 담당자 개인방 조회용 세션(없으면 개인방 정보를 싣지 않는다).

    Returns:
        ``{success, text, files, files_count, manager_room_group_id, manager_name,
        manager_room_note}``.
    """
    selected = select_drawing_room_push_attachments(order, attachments)
    files = _drawing_room_preview_files(selected, storage)
    payload = {
        'success': True,
        'text': build_drawing_room_push_text(order),
        'files': files,
        'files_count': len(files),
    }
    if db is not None:
        lookup = resolve_manager_room(db, order)
        payload['manager_name'] = lookup.manager_name
        payload['manager_room_group_id'] = lookup.group_id
        payload['manager_room_group_ids'] = list(lookup.group_ids)
        payload['manager_room_note'] = lookup.message
    return payload
