"""보내기 전에 보여 줄 글과 첨부 후보를 모은다."""

from typing import Any

from foms.areas.channel_push.service.as_attachments import select_as_push_attachments
from foms.areas.channel_push.service.as_push_cycle import compose_as_push
from foms.areas.channel_push.service.drawing_attachments import select_drawing_room_push_attachments
from foms.areas.channel_push.service.drawing_room_message import build_drawing_room_push_text
from foms.areas.channel_push.service.manager_room import resolve_manager_room
from foms.core.files import get_storage, list_thumb_url
from foms.services.attachment_sort import attachment_sort_key
from foms.services.orders.as_log import decorate_entry

# 보내기 확인 창에 보여 줄 파일 수. 한 번에 보낼 수 있는 수(20)보다 넉넉해야
# 저절로 골라지지 않은 파일도 직원이 골라 넣을 수 있다.
_PREVIEW_CANDIDATE_MAX = 40


def _as_log_labels(sd: dict) -> dict:
    """AS 기록 번호마다 ``1차 · 방안 8/13`` 같은 이름을 붙인다. 확인 창에서 파일이 어느 기록에 붙은 것인지 보여 준다."""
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


def _preview_order(attachments: list, selected: list) -> list:
    """확인 창에 보일 파일의 차례. 저절로 고른 것이 보내는 차례대로 먼저 오고, 나머지가 그 아래에 온다.

    가장 최근 ``_PREVIEW_CANDIDATE_MAX`` 개를 보여 준다. 저절로 고른 파일은 그보다 오래됐어도 넣는다.
    """
    chosen = {att.id for att in selected}
    rest = [att for att in attachments[-_PREVIEW_CANDIDATE_MAX:] if att.id not in chosen]
    return [*selected, *sorted(rest, key=attachment_sort_key)]


def _as_preview_file(att: Any, storage: Any, is_selected: bool, source: str) -> dict:
    """AS 확인 창의 파일 한 칸. ``url`` 은 화면에 보일 때만 쓰고, 보낼 때는 번호로 원본을 다시 읽는다."""
    preview_key = att.thumbnail_key or att.storage_key
    return {
        'id': att.id,
        'filename': att.filename or 'file',
        'url': list_thumb_url(att.storage_key) or storage.get_download_url(preview_key, expires_in=3600),
        'is_image': (att.file_type or 'image') == 'image',
        'selected': is_selected,
        'source': source,
    }


def as_preview_payload(order: Any, attachments: list) -> dict:
    """AS 방으로 보내기 전에 보여 줄 글과 파일을 모은다.

    글도 파일도 보낼 때와 같은 함수로 고른다. 다르면 확인 창에서 본 것과 다른 것이 나간다.

    Args:
        order: 보낼 주문.
        attachments: 그 주문의 AS 첨부. 올린 차례대로다.

    Returns:
        ``{success, text, resend, files:[{id, filename, url, is_image, selected, source}]}``.
        ``resend`` 는 같은 AS 건을 다시 보내는 것인지다. 다시 보낼 때는 무엇이 바뀌었는지 적어야 한다.
    """
    sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    selected = select_as_push_attachments(sd, attachments, sd.get('channeltalk_push_as'))
    selected_ids = {att.id for att in selected}
    labels = _as_log_labels(sd)
    storage = get_storage()
    files = [
        _as_preview_file(
            att, storage, att.id in selected_ids,
            labels.get(str(getattr(att, 'as_log_id', None) or ''), '이전 첨부'),
        )
        for att in _preview_order(attachments, selected)
        if att.storage_key
    ]
    text, verdict = compose_as_push(order)
    return {'success': True, 'text': text, 'resend': verdict.resend, 'files': files}


def _drawing_room_preview_files(selected: list, storage: Any) -> list[dict]:
    """도면방 확인 창에 보일 파일. 도면방은 직원이 파일을 고르지 않으므로 보낼 것만 준다.

    Args:
        selected: ``select_drawing_room_push_attachments`` 가 고른 파일. 보내는 차례대로다.
        storage: 파일 보관함.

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
    """도면방으로 보내기 전에 보여 줄 글과 파일을 모은다. 보낼 때와 같은 함수로 고른다.

    담당자 개인방도 보낼 때와 같은 함수로 찾아 보여 준다. 보내지 않고 어느 방으로 나가는지
    확인할 수 있는 자리는 여기뿐이다.

    Args:
        order: 보낼 주문.
        attachments: 그 주문의 도면 첨부.
        storage: 파일 보관함.
        db: 담당자 개인방을 찾을 세션. 없으면 개인방 정보를 넣지 않는다.

    Returns:
        ``{success, text, files, files_count, manager_name, manager_room_group_id,
        manager_room_group_ids, manager_room_note}``.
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
