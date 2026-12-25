"""도면 상세 화면에 보이는 주문 변경: 이력 카드 · 한 줄 요약 · 확인 단추."""

from __future__ import annotations

import re
from typing import Any, Mapping

from foms.areas.drawing_base.service.order_change_alert import is_order_change_pending
from foms.areas.drawing_base.service.order_change_diff import drawing_work_started
from foms.areas.drawing_base.service.order_change_text import humanize_order_change_changes, summarize_changes
from foms.areas.drawing_detail.service.detail_desk import DetailDesk
from foms.areas.drawing_detail.service.detail_page import _build_handoff_thread
from foms.services.datetime_kst import format_datetime_kst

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


def _without_order_changes(rows: list[Any]) -> list[Any]:
    """주문 변경 줄을 뺀 목록. 꼴이 깨진 줄은 그대로 둔다."""
    return [
        row for row in rows
        if not (isinstance(row, Mapping) and (row.get('action') or '').upper() == 'ERP_ORDER_CHANGED')
    ]


def order_change_context(desk: DetailDesk, can_ack: bool) -> dict[str, Any]:
    """주고받은 기록과 주문 변경 값. 확인할 수 없는 사람에게는 주문 변경을 아예 보이지 않는다.

    영업은 자기가 바꾼 주문을 도면 화면에서 다시 읽을 까닭이 없고, 단추를 그려 놓으면 눌러도 거절된다.
    """
    thread = _build_handoff_thread(desk.history, order_id=desk.order.id)
    pending = is_order_change_pending(desk.s_data)
    events, latest_note = _collect_order_change_events(desk.history)
    line = _build_order_change_line(events)
    if not can_ack:
        return {
            'history': _without_order_changes(desk.history),
            'history_json': _without_order_changes(desk.history_raw),
            'mobile_handoff_thread': _without_order_changes(thread),
            'can_ack_order_change': False,
            'order_change_pending': False,
            'latest_order_change_note': '',
            'order_change_events': [],
            'order_change_line': _build_order_change_line([]),
        }
    if pending:
        # 확인은 주문 단위라, 가장 최근의 확인하지 않은 것 하나에만 단추를 붙인다.
        _mark_order_change_ack_targets(events, thread)
    return {
        'history': desk.history,
        'history_json': desk.history_raw,
        'mobile_handoff_thread': thread,
        'can_ack_order_change': True,
        'order_change_pending': pending,
        'latest_order_change_note': latest_note,
        'order_change_events': events,
        'order_change_line': line,
    }
