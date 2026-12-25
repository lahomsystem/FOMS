"""도면 작업판의 규칙."""

import re
from typing import Any, Mapping

from foms.areas.drawing_base.service.confirm_partial import active_items
from foms.areas.drawing_base.service.key_safety import is_own_order_key
from foms.areas.drawing_base.service.order_change_diff import drawing_work_started
from foms.areas.drawing_base.service.order_change_text import humanize_order_change_changes, summarize_changes
from foms.areas.drawing_base.service.sales_side_rights import is_sales_side
from foms.areas.drawing_base.service.turn import _history_event_at_raw, _resolve_construction_date_display
from foms.areas.drawing_confirm.service.revision_files import revision_reference_display_rows
from foms.areas.drawing_confirm.service.revision_source import request_rounds, revision_source_tag
from foms.areas.drawing_fix.service.transfer import can_send_drawing
from foms.services.datetime_kst import format_datetime_kst, parse_datetime_utc
from foms.services.erp_policy import has_pending_unchecked_drawing_revision_requests, is_drawing_workbench_participant
from foms.services.files.list_thumb import list_thumb_url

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


_ORDER_CHANGE_ITEM_PREFIX = re.compile(r'^항목\s*\d+\s+')


def _build_order_change_line(events: list[Mapping[str, Any]]) -> dict[str, Any]:
    """상태 리본 한 줄용 요약 — 값은 빼고 '무엇이 몇 줄 바뀌었는지'만 만든다.

    모바일 상단 배너를 걷어낸 자리를 대신하는 줄이다. 타임라인이 이미 전량으로 보여 주는
    실수치(1170 → 1165*620*2311)는 일부러 담지 않는다 — 같은 값을 두 번 읽히지 않기 위해서다.
    리본은 목록/상세 분기 바깥에 있어 도면 목록 화면에서는 이 줄이 유일한 변경 신호가 된다.

    Args:
        events: humanize 를 거친 ERP_ORDER_CHANGED 이벤트(최신 우선).

    Returns:
        ``state``('pending'/'acked'/''), ``field_text``(바뀐 항목 이름 2개 + '외 N개'),
        ``line_count``, ``acked_by``, ``acked_at`` 을 담은 dict.
    """
    empty = {'state': '', 'field_text': '', 'line_count': 0, 'acked_by': '', 'acked_at': ''}
    if not events:
        return empty
    pending = [e for e in events if not bool(e.get('acked'))]
    target = pending if pending else events[:1]
    names: list[str] = []
    line_count = 0
    for event in target:
        for change in (event.get('changes') or []):
            if not isinstance(change, Mapping):
                continue
            line_count += 1
            label = _ORDER_CHANGE_ITEM_PREFIX.sub('', str(change.get('label') or change.get('path') or '').strip())
            if label and label not in names:
                names.append(label)
    field_text = f"{', '.join(names[:2])} 외 {len(names) - 2}개" if len(names) > 2 else ', '.join(names)
    if pending:
        return {'state': 'pending', 'field_text': field_text, 'line_count': line_count,
                'acked_by': '', 'acked_at': ''}
    latest = events[0]
    return {
        'state': 'acked',
        'field_text': field_text,
        'line_count': line_count,
        'acked_by': str(latest.get('acked_by_name') or '').strip(),
        'acked_at': format_datetime_kst(latest.get('acked_at'), '%m-%d %H:%M') or '',
    }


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
            for f in files if isinstance(files, list) else []:
                if isinstance(f, Mapping) and f.get('key') and f.get('filename'):
                    names.setdefault(str(f['key']).strip(), str(f['filename']))
    return names


def _event_target_files(
    order_id: int, event: Mapping[str, Any], drawing_files: list[Any],
    history_names: Mapping[str, str] | None = None,
) -> list[dict[str, Any]]:
    """이력 이벤트의 대상 도면을 "번호 + 파일 이름 + 썸네일" 행으로 만든다.

    번호만 보이면 도면 장 안의 페이지 번호(마법사 시트 번호)와 ERP 전달 순번이 달라
    도면팀이 다른 도면을 고칠 수 있다(2026-10-12 #5600). key 를 먼저 맞추고, key 가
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
    """대상 도면 글자 — 이름이 있으면 "2번 · 보테가 슬라이딩", 없으면 "2번 대상"(#5600)."""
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


def _build_handoff_thread(
    history: list[Mapping[str, Any]], order_id: int | None = None
) -> list[dict[str, Any]]:
    """Build chat-like mobile timeline entries from order-level drawing history.

    ``order_id`` 가 있으면 수정요청 말풍선에 반영 체크 값과 이 주문 참고 파일 링크를 붙인다.
    """
    thread = []
    # 수정요청 말풍선의 "고객 요청 · 1차 · 카톡 답장"(회차 = 그 요청 시점의 회차).
    request_round_by_index = request_rounds(list(history))
    indexed_history = [
        (idx, event) for idx, event in enumerate(history) if isinstance(event, Mapping)
    ]
    newest_first = sorted(
        indexed_history,
        key=lambda item: _history_event_sort_key(item[1], item[0]),
        reverse=True,
    )
    action_labels = {
        'TRANSFER': '도면 전달',
        'REQUEST_REVISION': '수정 요청',
        'REVISION_CANCELLED': '수정요청 취소',
        'CANCEL_TRANSFER': '전달 취소',
        'CONFIRM_RECEIPT': '고객컨펌 완료',
        'ERP_ORDER_CHANGED': '주문 변경',
        'REMOVE': '도면 빼기',
    }
    for _event_index, event in newest_first:
        action = (event.get('action') or '').upper()
        targets = _event_target_numbers(event)
        if action == 'ERP_ORDER_CHANGED':
            side = 'alert'
        elif action in ('TRANSFER', 'CANCEL_TRANSFER'):
            side = 'left'
        else:
            side = 'right'
        changes = event.get('changes')
        if action == 'ERP_ORDER_CHANGED' and changes:
            # 도면 착수 전 저장의 '항목N 추가'는 접수 내용 채우기라 최초 입력으로 본다.
            changes = humanize_order_change_changes(
                changes,
                keep_item_add_rows=drawing_work_started(
                    {'drawing_transfer_history': history}, before_index=_event_index
                ),
            )
            if not changes:
                continue  # 최초 입력 줄만 있던 이벤트 — 타임라인에서도 뺀다(note 는 소음 원문).
        entry = {
            **event,
            'side': side,
            'tag': event.get('action_label') or action_labels.get(action) or action or '-',
            'target_text': _target_files_text(event, targets),
            'files': list(event.get('files') or []) if isinstance(event.get('files'), list) else [],
            'changes': changes if changes is not None else event.get('changes'),
            'acked_at_text': format_datetime_kst(event.get('acked_at'), '%m-%d %H:%M') or '',
        }
        if action == 'REQUEST_REVISION':
            entry.update(_revision_thread_fields(event, order_id))
            entry['source_tag'] = revision_source_tag(event, request_round_by_index.get(_event_index, 0))
        elif action == 'REVISION_CANCELLED':
            entry.update(_cancelled_revision_fields(event))
        thread.append(entry)
    return thread


def _detail_order_brief(o: Any, sd: Mapping[str, Any]) -> dict[str, str]:
    """상세 머리의 주문 정보 — 시공일 · 제품 · 주소(사장님 12-20 "어떤 주문 건인지도 알아야지").

    도면팀 칸은 목록 줄처럼 칸마다 따로 보이고(사장님 12-20 "리스트형으로"), 그 밖은 text 한 줄로 보인다.
    """
    names = [str((it.get('product_name') or '').strip()) for it in active_items(sd)
             if isinstance(it, dict) and (it.get('product_name') or '').strip()]
    product = (names[0] + (f' 외 {len(names) - 1}' if len(names) > 1 else '')) if names else ''
    when = _resolve_construction_date_display(o, sd)
    if len(when) == 10 and when[4] == '-':  # 2026-12-24 → 12/24(목록 줄과 같은 짧은 꼴)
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
            'action_label': {
                'TRANSFER': '도면 전달',
                'REQUEST_REVISION': '수정 요청',
                'REVISION_CANCELLED': '수정요청 취소',
                'CANCEL_TRANSFER': '전달 취소',
                'CONFIRM_RECEIPT': '고객컨펌 완료',
                'ERP_ORDER_CHANGED': '주문 변경',
                'REMOVE': '도면 빼기',
            }.get(h_action, h_action or '-'),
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


def _detail_button_permissions(current_user, order, s_data, drawing_status, latest_transfer):
    """상세 화면 단추 권한 판정 — 값만 읽어 11개를 한 묶음(튜플)으로 돌려준다."""
    current_user_id = current_user.id if current_user else None
    is_drawing_participant = bool(
        current_user and is_drawing_workbench_participant(current_user, order)
    )
    # 액션바 4버튼 상호배타 노출: 전달/전달취소=도면팀+관리자, 수정요청/수령확정=영업측+관리자(도면팀 제외).
    # is_drawing_team(정확히 team=='DRAWING' 리터럴 비교)은 is_drawing_workbench_participant
    # (워크벤치 접근 참여자 판정, 배정된 비도면팀 직원도 True인 더 넓은 개념)와 별개 축이다.
    is_admin = bool(current_user and current_user.role == 'ADMIN')
    is_drawing_team = bool(
        current_user and (getattr(current_user, 'team', None) or '').strip() == 'DRAWING'
    )
    # 전달 버튼 = 서버 전달 권한과 같은 술어(관리자 · 지정 도면 담당, M14-a 화면 == 서버).
    # 담당 아닌 도면팀은 버튼 대신 "담당자만 전달할 수 있어요" 한 줄.
    # 생산·시공 단계는 도면팀 누구나 · 관리자(설계서 2026-11-25 §4-1 — 전달 API 와 같은 술어).
    # 고객컨펌 단계 최종 도면 올리기도 도면팀 누구나(사장님 12-20).
    can_transfer = can_send_drawing(current_user, order)
    # 전달 취소 표시는 도면팀+관리자로 한정(아래 최종 게이트) — 전달 버튼과 별개 축.
    is_transfer_authorized_team = bool(is_admin or is_drawing_team)
    show_transfer_assignee_only_hint = bool(is_drawing_team and not is_admin and not can_transfer)
    transfer_gated_by_revision_checklist = bool(
        drawing_status == 'RETURNED'
        and has_pending_unchecked_drawing_revision_requests(s_data)
    )
    can_open_transfer = bool(can_transfer and not transfer_gated_by_revision_checklist)
    can_toggle_revision_check = is_drawing_participant
    sales_side = is_sales_side(current_user, order, s_data)
    # 수정요청/수령확정=영업측 전용(도면팀에는 안 보임). 관리자는 예외로 무조건 통과.
    can_request_revision = sales_side
    # 고객컨펌 완료는 도면팀도 모든 주문에서 한다(2026-12-21 사장님 — 서버 판정과 같은 잣대).
    can_confirm_receipt = bool(
        (sales_side or is_drawing_team) and drawing_status == 'TRANSFERRED'
    )
    # 수정요청 취소=영업측 전용(전달취소의 대칭축). 상태 게이트(RETURNED)는 템플릿에서 처리.
    can_cancel_revision_request = sales_side
    can_cancel_transfer = False
    if latest_transfer:
        if current_user is not None and current_user.role == 'ADMIN':
            can_cancel_transfer = True
        elif can_transfer:
            can_cancel_transfer = True
        else:
            try:
                by_user_raw = latest_transfer.get('by_user_id')
                can_cancel_transfer = (
                    by_user_raw is not None
                    and current_user_id is not None
                    and int(by_user_raw) == int(current_user_id)
                )
            except Exception:
                pass  # failopen: intentional: 전달취소 권한 파싱 실패 시 False 유지
    # 전달취소는 표시상 도면팀+관리자로 한정 — self-cancel 레거시 분기(by_user_id 일치)가
    # 팀 무관하게 통과시키던 문제를 최종 게이트로 봉합(과거 데이터 호환은 위 분기가 유지).
    # 서버(cancel-transfer)는 TRANSFERRED 에서만 받는다 — 수정요청(RETURNED)·확정(CONFIRMED)
    # 에서 버튼을 그리면 누르는 순간 400 이다(원장 M11). PC·모바일 두 표면이 이 값 하나만 본다.
    can_cancel_transfer = bool(
        can_cancel_transfer and is_transfer_authorized_team and drawing_status == 'TRANSFERRED'
    )
    return (
        is_drawing_participant, is_admin, can_transfer, show_transfer_assignee_only_hint,
        transfer_gated_by_revision_checklist, can_open_transfer, can_toggle_revision_check,
        can_request_revision, can_confirm_receipt, can_cancel_revision_request, can_cancel_transfer,
    )


def _collect_order_change_events(history):
    """주문 변경 이벤트(최신 먼저)와 가장 최근 변경 요약 — (이벤트 목록, 요약 글)."""
    latest_order_change_note = ''
    order_change_events = []
    for _idx, h in sorted(
        [(i, x) for i, x in enumerate(history) if x.get('action') == 'ERP_ORDER_CHANGED'],
        key=lambda pair: pair[0],
        reverse=True,
    ):
        # 그 이벤트 시점에 도면이 실제로 전달됐는지로 '항목N 추가' 표시 여부를 가른다.
        _keep_adds = drawing_work_started(
            {'drawing_transfer_history': history}, before_index=_idx
        )
        if isinstance(h, dict) and h.get('changes'):
            h['changes'] = humanize_order_change_changes(
                h.get('changes'), keep_item_add_rows=_keep_adds
            )
            if not h['changes']:
                continue
        order_change_events.append(h)
        if not latest_order_change_note:
            latest_order_change_note = (
                summarize_changes(h.get('changes')) if h.get('changes')
                else str(h.get('note') or '').strip()
            )
    return order_change_events, latest_order_change_note


def _mark_order_change_ack_targets(order_change_events, handoff_thread):
    """확인 단추를 붙일 이벤트에 is_ack_target 표시(같은 dict 를 제자리에서 고친다)."""
    for change_event in order_change_events:
        if not bool(change_event.get('acked')):
            change_event['is_ack_target'] = True
            break
    else:
        if order_change_events:
            order_change_events[0]['is_ack_target'] = True
    # 모바일 타임라인도 같은 규칙 — 값이 있는 말풍선 바로 아래 한 개.
    fallback_ack_event = None
    for thread_event in handoff_thread:
        if (thread_event.get('action') or '').upper() != 'ERP_ORDER_CHANGED':
            continue
        if fallback_ack_event is None:
            fallback_ack_event = thread_event
        if not bool(thread_event.get('acked')):
            thread_event['is_ack_target'] = True
            break
    else:
        if fallback_ack_event is not None:
            fallback_ack_event['is_ack_target'] = True
