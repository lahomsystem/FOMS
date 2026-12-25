"""목록 줄에 보일 최근 일(전달 · 수정 요청 · 주문 변경)을 도면 이력에서 뽑는 규칙."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from foms.areas.drawing_base.service.order_change_diff import drawing_work_started
from foms.areas.drawing_base.service.order_change_text import _change_parts, join_changes_text, summarize_changes
from foms.areas.drawing_base.service.turn import _history_event_at_raw
from foms.areas.drawing_confirm.service.revision_source import is_customer_request
from foms.services.datetime_kst import format_datetime_kst

#: 이력에 적힌 일의 이름 → 화면 글.
EVENT_LABELS = {
    'TRANSFER': '도면 전달', 'REQUEST_REVISION': '수정 요청',
    'REVISION_CANCELLED': '수정요청 취소',
    'CANCEL_TRANSFER': '전달 취소', 'CONFIRM_RECEIPT': '고객컨펌 완료',
    'ERP_ORDER_CHANGED': '주문 변경',
    'REMOVE': '도면 빼기',
}


def _unchecked_revision_request_count(history: list[Any]) -> int:
    """이력에서 반영 체크를 아직 안 한 수정 요청 수를 센다."""
    unchecked_requests = 0
    for h in history:
        if not isinstance(h, dict) or h.get('action') != 'REQUEST_REVISION':
            continue
        review_raw = h.get('review_check')
        review = review_raw if isinstance(review_raw, dict) else {}
        if not bool(review.get('checked')):
            unchecked_requests += 1
    return unchecked_requests


def _latest_request_info(history: list[Any]) -> tuple[int | None, str, bool]:
    """이력에서 가장 최근 수정 요청의 (대상 도면번호, 메모, 고객 요청 여부)를 돌려준다."""
    latest_request_no = None
    latest_request_note = ''
    latest_request_is_customer = False
    for h in reversed(history):
        if isinstance(h, dict) and h.get('action') == 'REQUEST_REVISION':
            latest_request_is_customer = is_customer_request(h)
            try:
                target_no_raw = h.get('target_drawing_number')
                latest_request_no = int(target_no_raw) if target_no_raw is not None else None
            except Exception:  # noqa: BLE001, S110 — 번호를 못 읽으면 비워 둔다
                pass  # failopen: intentional: 도면번호 파싱 실패 시 None 유지
            latest_request_note = str(h.get('note') or '').strip()
            break
    return latest_request_no, latest_request_note, latest_request_is_customer


def latest_transfer_line(history: list[Any], transfer_round: Any) -> str:
    """가장 최근 전달을 'N차 전달 · 월/일 시:분 · 이름' 한 줄로 만든다. 전달한 적이 없으면 빈 글."""
    for h in reversed(history):
        if isinstance(h, dict) and h.get('action') == 'TRANSFER':
            head = f'{transfer_round}차 전달' if transfer_round else '전달'
            at = format_datetime_kst(_history_event_at_raw(h), '%m/%d %H:%M') or ''
            by = str(h.get('by_user_name') or '').strip()
            return ' · '.join(part for part in (head, at, by) if part)
    return ''


def latest_event_note_fields(sd: Mapping[str, Any], last_event: Mapping[str, Any]) -> dict[str, Any]:
    """최근 일의 설명을 짧은 글 · 온전한 글 · 조각으로 만든다.

    주문 변경은 옛 기록의 설명에 JSON 이 그대로 남은 것이 있어, 적힌 설명 대신 바뀐 값에서 다시 만든다.
    주문 변경이 아니면 조각은 비어 있고, 화면은 설명 한 줄만 보인다.
    """
    changes = last_event.get('changes')
    if last_event.get('action') == 'ERP_ORDER_CHANGED' and isinstance(changes, list) and changes:
        keep_adds = drawing_work_started(sd)
        parts = _change_parts(changes, keep_item_add_rows=keep_adds)
        note = summarize_changes(changes, keep_item_add_rows=keep_adds)
        full = join_changes_text(changes, keep_item_add_rows=keep_adds)
    else:
        parts = []
        note = full = str(last_event.get('note') or '')
    return {'latest_event_note': note, 'latest_event_note_full': full, 'latest_event_parts': parts}


def _row_latest_fields(
    sd: Mapping[str, Any],
    last_event: Any,
    transfer_round: Any,
    history: list[Any],
    latest_request_note: str,
    latest_request_is_customer: bool,
) -> dict[str, Any]:
    """줄의 최근 이벤트 · 최근 전달 · 최근 수정 요청 칸 값을 만든다."""
    event = last_event or {}
    action = event.get('action') or ''
    raw_at = _history_event_at_raw(event)
    return {
        # 기록은 UTC 라 한국 시각으로 바꾼다. 최근 순 정렬도 이 글로 한다.
        'latest_event_at': format_datetime_kst(raw_at) or raw_at or '-',
        'latest_event_label': EVENT_LABELS.get(action, action or '-'),
        'latest_event_action': action,
        **latest_event_note_fields(sd, event),
        'latest_transfer_line': latest_transfer_line(history, transfer_round),
        'latest_request_note': latest_request_note,
        'latest_request_is_customer': latest_request_is_customer,
    }
