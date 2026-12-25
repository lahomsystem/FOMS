"""도면 작업판의 규칙."""

from typing import Any, Mapping

from foms.areas.drawing_base.service.confirm_partial import active_items
from foms.areas.drawing_base.service.key_safety import is_own_order_key
from foms.areas.drawing_base.service.order_change_diff import drawing_work_started
from foms.areas.drawing_base.service.order_change_text import humanize_order_change_changes
from foms.areas.drawing_base.service.turn import _history_event_at_raw, _resolve_construction_date_display
from foms.areas.drawing_confirm.service.revision_files import revision_reference_display_rows
from foms.areas.drawing_confirm.service.revision_source import request_rounds, revision_source_tag
from foms.services.datetime_kst import format_datetime_kst, parse_datetime_utc
from foms.services.files.list_thumb import list_thumb_url

#: 이력에 적힌 일 → 화면에 보이는 이름.
_ACTION_LABELS = {
    'TRANSFER': '도면 전달',
    'REQUEST_REVISION': '수정 요청',
    'REVISION_CANCELLED': '수정요청 취소',
    'CANCEL_TRANSFER': '전달 취소',
    'CONFIRM_RECEIPT': '고객컨펌 완료',
    'ERP_ORDER_CHANGED': '주문 변경',
    'REMOVE': '도면 빼기',
}
_DRAWING_IMAGE_EXTENSIONS = ('.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp', '.svg', '.heic', '.heif')


def _is_drawing_image(filename: str) -> bool:
    """Return True when a drawing filename can be previewed as an image."""
    return (filename or '').lower().endswith(_DRAWING_IMAGE_EXTENSIONS)


def _drawing_file_key(file_obj: Any, index: int) -> str:
    """Resolve a stable drawing file key for URL/query selection."""
    if isinstance(file_obj, Mapping):
        return str(file_obj.get('key') or f'drawing-{index + 1}')
    return f'drawing-{index + 1}'


def _event_target_numbers(event: Mapping[str, Any]) -> list[int]:
    """Normalize drawing target numbers from transfer/revision history events."""
    raw = event.get('target_drawing_numbers') or event.get('replace_target_numbers') or []
    if not isinstance(raw, list):
        raw = [raw]
    if not raw:
        raw = [event.get('target_drawing_number') or event.get('replace_target_number')]
    numbers = []
    for value in raw:
        try:
            number = int(value)
        except (TypeError, ValueError):
            continue
        if number > 0:
            numbers.append(number)
    return numbers


def _history_event_at_text(event: Mapping[str, Any]) -> str:
    raw = _history_event_at_raw(event)
    return format_datetime_kst(raw) or raw or '-'


def _history_event_sort_key(event: Mapping[str, Any], index: int) -> tuple[float, int]:
    parsed = parse_datetime_utc(_history_event_at_raw(event))
    if parsed is None:
        return (0.0, index)
    return (parsed.timestamp(), index)


def _history_event_after(left: Mapping[str, Any], right: Mapping[str, Any]) -> bool:
    left_dt = parse_datetime_utc(_history_event_at_raw(left))
    right_dt = parse_datetime_utc(_history_event_at_raw(right))
    if left_dt is not None and right_dt is not None:
        return left_dt > right_dt
    return _history_event_at_raw(left) > _history_event_at_raw(right)


def _build_handoff_viewer_files(handoff_files: list[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Build the GlobalImageViewer payload for the mobile handoff detail viewer.

    도면이 여러 장이면 뷰어가 좌우로 넘어가야 하므로(실측 이미지와 동일), 선택된 한 장이
    아니라 같은 주문의 도면 전체를 넘긴다. 순서는 `mobile_handoff_files` 와 같아서
    뷰어 카운터(i / N)가 페이저의 "도면 N / M" 과 일치한다.

    Args:
        handoff_files: `_build_handoff_files` 결과 행 목록.

    Returns:
        `{key, view_url, download_url, filename}` 목록. view_url 이 없는 행은 제외한다.
    """
    viewer_files = []
    for row in handoff_files:
        view_url = str(row.get('view_url') or '')
        if not view_url:
            continue
        viewer_files.append({
            'key': str(row.get('key') or ''),
            'view_url': view_url,
            'download_url': str(row.get('download_url') or view_url),
            'filename': str(row.get('filename') or '도면'),
        })
    return viewer_files


def _history_file_names(history: list[Any]) -> dict[str, str]:
    """이력에 한 번이라도 실린 도면 key → 파일 이름(전달 파일·교체 전 목록)."""
    names: dict[str, str] = {}
    for event in history:
        if not isinstance(event, Mapping):
            continue
        for bucket in ('files', 'previous_current_files'):
            files = event.get(bucket)
            named = [f for f in files if isinstance(f, Mapping) and f.get('key') and f.get('filename')] if isinstance(files, list) else []
            for f in named:
                names.setdefault(str(f['key']).strip(), str(f['filename']))
    return names


def _event_target_files(
    order_id: int, event: Mapping[str, Any], drawing_files: list[Any],
    history_names: Mapping[str, str] | None = None,
) -> list[dict[str, Any]]:
    """이력 이벤트의 대상 도면을 "번호 + 파일 이름 + 썸네일" 행으로 만든다.

    번호만 보이면 도면 장 안의 페이지 번호(마법사 시트 번호)와 ERP 전달 순번이 달라
    도면팀이 다른 도면을 고칠 수 있다. key 를 먼저 맞추고, key 가
    지금 목록에 없으면(수정본으로 교체됨) 이력에 남은 옛 파일 이름·그림을 저장된 번호로
    보여 준다 — 요청은 그 옛 판을 보고 쓴 것이다. 그것도 없으면 번호만.
    """
    raw_keys = event.get('target_drawing_keys') or event.get('replace_target_keys') or []
    if not isinstance(raw_keys, list):
        raw_keys = [raw_keys]
    if not raw_keys:
        raw_keys = [event.get('target_drawing_key') or event.get('replace_target_key')]
    keys = [str(k).strip() for k in raw_keys if k and str(k).strip()]
    index_by_key = {_drawing_file_key(f, i): i for i, f in enumerate(drawing_files)}
    stored_numbers = _event_target_numbers(event)
    rows: list[dict[str, Any]] = []
    for pos, key in enumerate(keys):
        idx = index_by_key.get(key)
        if idx is not None:
            file_map = drawing_files[idx] if isinstance(drawing_files[idx], Mapping) else {}
            filename = str(file_map.get('filename') or key.rsplit('/', 1)[-1])
            no = idx + 1
        elif (history_names or {}).get(key) and pos < len(stored_numbers):
            filename = str(history_names[key])
            no = stored_numbers[pos]
        else:
            continue
        own = is_own_order_key(order_id, key)
        view_url = f'/api/files/view/{key}' if own and _is_drawing_image(filename) else ''
        rows.append({
            'no': no,
            'name': filename.rsplit('.', 1)[0],
            'view_url': view_url,
            # 44x32 칩 칸 — 작은 그림 길(만들 수 없는 key 면 빈 값 → 원본). 크게 보기는 버튼 data-view-url(원본).
            'thumb_url': (list_thumb_url(key) or '') if view_url else '',
        })
    if not rows:
        rows = [{'no': n, 'name': '', 'view_url': ''} for n in stored_numbers]
    return rows


def _revision_reference_files(order_id: int | None, files: Any) -> tuple[list[dict[str, Any]], int]:
    """수정요청 참고 파일 중 이 주문 도면 창구 경로의 것만 열람 행으로 만든다.

    판정 정본은 :func:`~foms.services.orders.drawing_revision_files.revision_reference_display_rows`
    (수정요청 저장과 같은 ``is_revision_reference_key``)다. 이력의 저장 URL 은 쓰지 않는다.

    Returns:
        ``(열 수 있는 파일 행 목록, 열 수 없어 개수만 세는 파일 수)``.
    """
    return revision_reference_display_rows(order_id, files)


def _revision_thread_fields(event: Mapping[str, Any], order_id: int | None) -> dict[str, Any]:
    """수정요청 말풍선 전용 값 — 반영 체크 상태·요청 식별값·열 수 있는 참고 파일.

    요청 식별값(``request_at``·``by_user_id``)은 PC 요청사항 칸의 토글(``.js-revision-check``)이
    ``POST /api/orders/<id>/request-revision-check`` 에 보내는 두 값과 같은 규칙으로 만든다.
    """
    review_raw = event.get('review_check')
    review = review_raw if isinstance(review_raw, Mapping) else {}
    ref_files, ref_hidden_count = _revision_reference_files(order_id, event.get('files'))
    return {
        'revision_check': {
            'request_at': str(event.get('at') or event.get('transferred_at') or '').strip(),
            'by_user_id': event.get('by_user_id') or '',
            'checked': bool(review.get('checked')),
            'checked_by_name': str(review.get('checked_by_name') or '').strip(),
            'checked_at_text': format_datetime_kst(review.get('checked_at'), '%m-%d %H:%M') or '',
        },
        'ref_files': ref_files,
        'ref_hidden_count': ref_hidden_count,
    }


def _target_files_text(event: Mapping[str, Any], targets: list[int]) -> str:
    """대상 도면 글자 — 이름이 있으면 "2번 · 보테가 슬라이딩", 없으면 "2번 대상"."""
    named = [
        f"{t.get('no')}번 · {t.get('name')}"
        for t in (event.get('target_files') or []) if isinstance(t, Mapping) and t.get('name')
    ]
    if named:
        return ', '.join(named)
    return f"{', '.join(str(n) for n in targets)}번 대상" if targets else ''


def _cancelled_revision_fields(event: Mapping[str, Any]) -> dict[str, Any]:
    """수정요청 취소 기록(``REVISION_CANCELLED``) 표시값 — 취소 이유 + 원래 요청 메모(흐리게).

    원래 요청의 참고 파일은 다시 싣지 않는다(요청 말풍선이 이미 사라졌으므로 개수만 남긴다).
    """
    request_raw = event.get('request')
    request_entry = request_raw if isinstance(request_raw, Mapping) else {}
    reason = str(event.get('reason') or '').strip()
    targets = _event_target_numbers(request_entry)
    return {
        'note': f'취소 이유: {reason}' if reason else '',
        'cancelled_request_note': str(request_entry.get('note') or '').strip(),
        'target_text': f"{', '.join(str(n) for n in targets)}번 대상" if targets else '',
        'files': [],
    }


def _thread_side(action: str) -> str:
    """말풍선이 붙는 쪽. 주문 변경은 가운데 알림, 도면팀이 한 일은 왼쪽이다."""
    if action == 'ERP_ORDER_CHANGED':
        return 'alert'
    return 'left' if action in ('TRANSFER', 'CANCEL_TRANSFER') else 'right'


def _thread_changes(history: list[Mapping[str, Any]], index: int, action: str) -> Any:
    """말풍선에 보일 바뀐 줄. 주문 변경은 사람이 읽는 줄로 다듬는다."""
    changes = history[index].get('changes')
    if action != 'ERP_ORDER_CHANGED' or not changes:
        return changes
    # 도면을 그리기 전에 저장한 '항목N 추가'는 접수 내용을 채운 것이라 처음 입력으로 본다.
    keep_adds = drawing_work_started({'drawing_transfer_history': history}, before_index=index)
    return humanize_order_change_changes(changes, keep_item_add_rows=keep_adds)


def _thread_entry(event: Mapping[str, Any], action: str, changes: Any, order_id: int | None, request_round: int) -> dict[str, Any]:
    """이력 한 줄을 말풍선 하나로 만든다."""
    entry = {
        **event,
        'side': _thread_side(action),
        'tag': event.get('action_label') or _ACTION_LABELS.get(action) or action or '-',
        'target_text': _target_files_text(event, _event_target_numbers(event)),
        'files': list(event.get('files') or []) if isinstance(event.get('files'), list) else [],
        'changes': changes,
        'acked_at_text': format_datetime_kst(event.get('acked_at'), '%m-%d %H:%M') or '',
    }
    if action == 'REQUEST_REVISION':
        entry.update(_revision_thread_fields(event, order_id))
        entry['source_tag'] = revision_source_tag(event, request_round)
    elif action == 'REVISION_CANCELLED':
        entry.update(_cancelled_revision_fields(event))
    return entry


def _build_handoff_thread(
    history: list[Mapping[str, Any]], order_id: int | None = None
) -> list[dict[str, Any]]:
    """휴대폰 화면의 대화 꼴 기록을 최신 것부터 만든다.

    ``order_id`` 가 있으면 수정요청 말풍선에 반영 체크 값과 이 주문 참고 파일 링크를 붙인다.
    """
    thread = []
    # 수정요청 말풍선의 "고객 요청 · 1차 · 카톡 답장"(회차 = 그 요청 시점의 회차).
    request_round_by_index = request_rounds(list(history))
    newest_first = sorted(
        ((index, event) for index, event in enumerate(history) if isinstance(event, Mapping)),
        key=lambda item: _history_event_sort_key(item[1], item[0]),
        reverse=True,
    )
    for index, event in newest_first:
        action = (event.get('action') or '').upper()
        changes = _thread_changes(history, index, action)
        if action == 'ERP_ORDER_CHANGED' and event.get('changes') and not changes:
            continue  # 처음 입력한 줄만 있던 이벤트는 보여 줄 것이 없다.
        thread.append(_thread_entry(event, action, changes, order_id, request_round_by_index.get(index, 0)))
    return thread


def _detail_order_brief(o: Any, sd: Mapping[str, Any]) -> dict[str, str]:
    """상세 머리의 주문 정보 — 시공일 · 제품 · 주소("어떤 주문 건인지도 알아야지").

    도면팀 칸은 목록 줄처럼 칸마다 따로 보이고("리스트형으로"), 그 밖은 text 한 줄로 보인다.
    """
    names = [str((it.get('product_name') or '').strip()) for it in active_items(sd)
             if isinstance(it, dict) and (it.get('product_name') or '').strip()]
    product = (names[0] + (f' 외 {len(names) - 1}' if len(names) > 1 else '')) if names else ''
    when = _resolve_construction_date_display(o, sd)
    if len(when) == 10 and when[4] == '-':  # 연-월-일 → 월/일(목록 줄과 같은 짧은 꼴)
        when = f'{int(when[5:7])}/{int(when[8:10])}'
    address = str(getattr(o, 'address', '') or '').strip()
    parts = [f'시공 {when}' if when else '시공일 미정', product, address]
    return {'when': when, 'product': product, 'address': address,
            'text': ' · '.join(p for p in parts if p)}


def _build_detail_history(order_id, history_raw, drawing_files):
    """상세 화면 이력 줄 — 저장된 전달 이력을 줄마다 화면용 dict 로 만든다(읽기 전용)."""
    history_names = _history_file_names(history_raw)
    history = []
    for idx, h in enumerate(history_raw):
        if not isinstance(h, dict):
            continue
        h_action = (h.get('action') or '').strip()
        event_key = f"{idx}:{h_action}:{_history_event_at_raw(h)}:{h.get('by_user_id') or ''}"
        entry = {
            **h,
            'event_key': event_key,
            'action_label': _ACTION_LABELS.get(h_action, h_action or '-'),
            'at_text': _history_event_at_text(h),
            'by_text': h.get('by_user_name') or '-',
            'by_user_id': h.get('by_user_id'),
            'target_no': h.get('target_drawing_number') or h.get('replace_target_number'),
            'target_files': _event_target_files(order_id, h, drawing_files, history_names),
            'files': list(h.get('files') or []) if isinstance(h.get('files'), list) else [],
        }
        # PC 타임라인 갤러리 — 수정요청 참고 파일은 이 주문 창구 key 만 링크(저장 URL 불신),
        # 나머지는 개수만. 'files' 는 모바일 스레드가 원본 개수를 세므로 그대로 둔다.
        entry['gallery_files'], entry['gallery_hidden_count'] = (
            _revision_reference_files(order_id, h.get('files')) if h_action == 'REQUEST_REVISION'
            else (entry['files'], 0)
        )
        if h_action == 'REVISION_CANCELLED':
            entry.update(_cancelled_revision_fields(h))
        history.append(entry)
    return history
