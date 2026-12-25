"""도면 상세 화면의 수정 요청 카드: 누가 한 요청인지 · 안 본 수 · 강조할 줄."""

from __future__ import annotations

from typing import Any, Mapping

from foms.areas.drawing_base.service.fix import unhandled_requests
from foms.areas.drawing_confirm.service.revision_source import request_rounds, revision_source_tag, staff_request_tag
from foms.areas.drawing_detail.queries.detail_page import teams_by_user_id
from foms.areas.drawing_detail.service.detail_desk import DetailAsk, DetailDesk
from foms.areas.drawing_detail.service.detail_page import _history_event_after
from foms.areas.drawing_fix.service.requests_view import factory_requests_view, mark_focus


def _is_checked(request: Mapping[str, Any]) -> bool:
    """도면팀이 반영했다고 표시한 요청인지."""
    review = request.get('review_check')
    return bool(review.get('checked')) if isinstance(review, dict) else False


def tagged_requests(desk: DetailDesk) -> list[dict[str, Any]]:
    """수정 요청을 최신 것부터 준다. 줄마다 "고객 요청 · 1차" 나 "수정 요청 · 영업" 표를 붙인다.

    이력과 같은 dict 를 고치므로 기록 탭에도 같은 표가 보인다.
    """
    round_by_index = request_rounds(desk.history)
    requests = []
    for index, event in enumerate(desk.history):
        if event.get('action') == 'REQUEST_REVISION':
            event['source_tag'] = revision_source_tag(event, round_by_index.get(index, 0))
            requests.append(event)
    requests.reverse()
    staff_ids = sorted({
        int(row['by_user_id']) for row in requests
        if not row.get('source_tag') and str(row.get('by_user_id') or '').isdigit()
    })
    teams = teams_by_user_id(desk.db, staff_ids)
    for row in requests:
        user_id = row.get('by_user_id')
        row['staff_tag'] = staff_request_tag(row, teams.get(int(user_id)) if str(user_id or '').isdigit() else None)
    return requests


def _mark_revised_files(drawing_files: list[Any], latest_transfer: Any, requests: list[dict[str, Any]]) -> None:
    """마지막 요청 뒤에 다시 전달한 도면에 '수정본' 표시를 한다."""
    if not latest_transfer or not requests or not _history_event_after(latest_transfer, requests[0]):
        return
    latest_keys = {f.get('key') for f in (latest_transfer.get('files') or []) if isinstance(f, dict) and f.get('key')}
    for file in drawing_files:
        if isinstance(file, dict) and file.get('key') in latest_keys:
            file['is_revision'] = True


def _mark_highlights(ask: DetailAsk, history: list[dict[str, Any]], requests: list[dict[str, Any]]) -> None:
    """주소가 가리키는 기록과 요청을 강조한다."""
    for event in history:
        event['is_highlight'] = bool(ask.event_id) and event.get('event_key') == ask.event_id
    for row in requests:
        row['is_highlight'] = row['is_highlight'] or (
            ask.target_no and int(row.get('target_no') or 0) == ask.target_no
        )


def _highlight_newest_unchecked(requests: list[dict[str, Any]]) -> None:
    """강조한 요청이 없으면 아직 반영하지 않은 가장 최근 요청을 강조한다."""
    if any(row.get('is_highlight') for row in requests):
        return
    newest = next((row for row in requests if not _is_checked(row)), None)
    if newest is not None:
        newest['is_highlight'] = True


def request_context(desk: DetailDesk, ask: DetailAsk) -> dict[str, Any]:
    """수정 요청 카드와 마지막 전달. ``unread_count`` 는 영업 요청만, ``unread_total`` 은 공장 요청까지 센다."""
    requests = tagged_requests(desk)
    unread_count = sum(not _is_checked(row) for row in requests)
    unread_total = unread_count + len(unhandled_requests(desk.s_data))
    transfers = [event for event in desk.history if event.get('action') == 'TRANSFER']
    latest_transfer = transfers[-1] if transfers else None
    _mark_revised_files(desk.drawing_files, latest_transfer, requests)
    _mark_highlights(ask, desk.history, requests)
    factory_requests = factory_requests_view(desk.order, desk.s_data, desk.user)
    fix_focused = mark_focus(factory_requests, ask.fix_id)
    # 알림을 눌러 요청 탭으로 오면 어느 요청인지 적혀 있지 않다. 공장 요청 카드를 강조했을 때는 그것만 둔다.
    if ask.wants_requests and not fix_focused:
        _highlight_newest_unchecked(requests)
    return {
        'revision_requests': requests,
        'latest_transfer': latest_transfer,
        'prev_transfer': transfers[-2] if len(transfers) > 1 else None,
        'active_tab': ask.tab,
        'highlight_event_id': ask.event_id,
        'highlight_target_no': ask.target_no,
        'unread_count': unread_count,
        'unread_total': unread_total,
        'factory_requests': factory_requests,
    }
