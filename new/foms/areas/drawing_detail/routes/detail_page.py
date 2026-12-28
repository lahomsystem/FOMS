"""도면 작업판의 주소."""

from typing import Any, Mapping

from flask import flash, g, make_response, redirect, render_template, request, url_for

from foms.areas.drawing_base.service.key_safety import is_own_order_key
from foms.areas.drawing_base.service.transfer import is_drawing_hotfix_stage
from foms.areas.drawing_base.service.turn import build_drawing_turn
from foms.areas.drawing_confirm.service.customer_send import drawing_round_info
from foms.areas.drawing_detail.queries.detail_page import find_detail_order
from foms.areas.drawing_detail.service.detail_buttons import DetailButtons, detail_button_permissions
from foms.areas.drawing_detail.service.detail_cards import card_context, send_context
from foms.areas.drawing_detail.service.detail_desk import (
    DetailAsk,
    DetailDesk,
    head_context,
    open_desk,
    read_ask,
    viewer_context,
)
from foms.areas.drawing_detail.service.detail_order_change import order_change_context
from foms.areas.drawing_detail.service.detail_page import (
    build_handoff_viewer_files,
    drawing_file_key,
    event_target_numbers,
    is_drawing_image,
)
from foms.areas.drawing_detail.service.detail_requests import request_context
from foms.areas.drawing_workbench.service.handover_badge import handover_badge_fields
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.common.erp_shell_http import apply_erp_shell_fragment_headers, wants_erp_shell_tab_body
from foms.services.erp_policy import STAGE_NAME_TO_CODE
from foms.services.feature_flags import is_mobile_v2_shell, resolve_shell_variant_cached
from foms.services.files.list_thumb import list_thumb_url
from foms.services.production.home_access import can_view_production_home
from models import Order


def _build_handoff_files(order_id: int, drawing_files: list[Any], history: list[Mapping[str, Any]], selected_key: str) -> list[dict[str, Any]]:
    """휴대폰 화면의 도면 줄을 만든다."""
    # 회차 = 1 + 마지막 전달 앞 수정요청 수 — 화면의 모든 "N차" 가 같은 함수.
    latest_transfer_round = drawing_round_info({'drawing_transfer_history': history}).round
    latest_transfer_note = ''
    revision_targets: set[int] = set()
    revision_applied: set[int] = set()
    target_notes: dict[int, str] = {}
    for event in history:
        action = (event.get('action') or '').upper()
        targets = event_target_numbers(event)
        if action == 'TRANSFER':
            latest_transfer_note = event.get('note') or latest_transfer_note
            for number in targets:
                revision_applied.add(number)
                target_notes[number] = event.get('note') or target_notes.get(number, '')
        elif action == 'REQUEST_REVISION':
            for number in targets:
                revision_targets.add(number)
                target_notes[number] = event.get('note') or target_notes.get(number, '')
    rows = []
    for idx, file_obj in enumerate(drawing_files):
        file_map = file_obj if isinstance(file_obj, Mapping) else {}
        key = drawing_file_key(file_obj, idx)
        filename = str(file_map.get('filename') or key.rsplit('/', 1)[-1] or f'{idx + 1}번 도면')
        # 저장된 view_url·download_url 은 쓰지 않는다 — key 로만 만들고,
        # 이 주문 폴더 key 가 아니면 비운다(템플릿은 빈 값이면 링크·이미지를 그리지 않는다).
        own = is_own_order_key(order_id, key)
        view_url = f'/api/files/view/{key}' if own else ''
        download_url = f'/api/files/download/{key}' if own else ''
        number = idx + 1
        chip = '수정 반영' if number in revision_applied else ('수정요청 대상' if number in revision_targets else '')
        rows.append({
            'no': number,
            'key': key,
            'filename': filename,
            'view_url': view_url,
            # 56px 도면 줄 칸 — 320px 작은 그림 길(만들 수 없는 key 면 빈 값 → 템플릿이 원본). 큰 그림 · 뷰어는 view_url.
            'thumb_url': (list_thumb_url(key) or '') if own else '',
            'download_url': download_url,
            'is_image': is_drawing_image(filename),
            'is_selected': bool(selected_key and key == selected_key),
            'detail_url': url_for('erp_drawing_workbench.erp_drawing_workbench_detail', order_id=order_id, drawing_key=key),
            'chip': chip,
            'meta': f'{latest_transfer_round}차 전달본' if latest_transfer_round else '전달 대기',
            'note': target_notes.get(number) or latest_transfer_note or '',
        })
    return rows


def _pick_handoff_drawing(
    order, drawing_files, history, revision_requests, requested_drawing_key,
    highlight_event_id, highlight_target_no, requests_tab_landing,
):
    """모바일 스레드에서 열 도면 고르기와 앞뒤 주소 — 7개 값을 튜플로 돌려준다."""
    file_keys = [drawing_file_key(f, idx) for idx, f in enumerate(drawing_files)]
    handoff_invalid_drawing_key = ''
    selected_key = requested_drawing_key if requested_drawing_key in file_keys else ''
    # 모바일 스레드는 상세 보기에만 있다 — 요청 탭 착지도 딥링크로 봐야 여러 장 주문에서 스레드가 보인다.
    deep_link_requested = bool(highlight_event_id or highlight_target_no or requests_tab_landing)
    if requested_drawing_key and requested_drawing_key not in file_keys:
        handoff_invalid_drawing_key = '선택한 도면을 찾을 수 없습니다.'
    if not selected_key and highlight_target_no and 1 <= highlight_target_no <= len(file_keys):
        selected_key = file_keys[highlight_target_no - 1]
    # 강조된 수정요청(요청 탭 착지의 최근 미체크 · event_id)이 가리키는 도면을 연다 — 1번 도면 고정이 아니라.
    highlighted_request = next((h for h in revision_requests if h.get('is_highlight')), None)
    try:
        highlighted_target_no = int((highlighted_request or {}).get('target_no') or 0)
    except (TypeError, ValueError):
        highlighted_target_no = 0
    if not selected_key and 1 <= highlighted_target_no <= len(file_keys):
        selected_key = file_keys[highlighted_target_no - 1]
    if not selected_key and (len(file_keys) == 1 or deep_link_requested):
        selected_key = file_keys[0] if file_keys else ''
    handoff_view = 'detail' if (len(file_keys) <= 1 or selected_key or deep_link_requested) else 'list'
    if handoff_invalid_drawing_key and len(file_keys) > 1 and not deep_link_requested:
        handoff_view = 'list'
    handoff_files = _build_handoff_files(order.id, drawing_files, history, selected_key)
    selected_file = next((f for f in handoff_files if f.get('is_selected')), None)
    if not selected_file and handoff_files and handoff_view == 'detail':
        selected_file = handoff_files[0]
        selected_file['is_selected'] = True
    selected_index = handoff_files.index(selected_file) if selected_file in handoff_files else -1
    handoff_prev_url = handoff_files[selected_index - 1]['detail_url'] if selected_index > 0 else ''
    handoff_next_url = handoff_files[selected_index + 1]['detail_url'] if 0 <= selected_index < len(handoff_files) - 1 else ''
    return (
        handoff_invalid_drawing_key, handoff_view, handoff_files, selected_file,
        selected_index, handoff_prev_url, handoff_next_url,
    )


def _handoff_context(
    desk: DetailDesk, ask: DetailAsk, revision_requests: list[dict[str, Any]], buttons: DetailButtons,
) -> dict[str, Any]:
    """휴대폰 화면의 도면 목록과 한 장 보기, 지금 누구 차례인지."""
    order = desk.order
    transfer_round = drawing_round_info(desk.s_data).round
    invalid_key, view, files, selected_file, selected_index, prev_url, next_url = _pick_handoff_drawing(
        order, desk.drawing_files, desk.history, revision_requests, ask.drawing_key,
        ask.event_id, ask.target_no, ask.wants_requests,
    )
    stage_code = STAGE_NAME_TO_CODE.get(desk.stage or '', '')
    return {
        'mobile_handoff_view': view,
        'mobile_handoff_files': files,
        'mobile_handoff_viewer_files': build_handoff_viewer_files(files),
        'mobile_handoff_selected_file': selected_file,
        'mobile_handoff_selected_index': selected_index,
        'mobile_handoff_prev_url': prev_url,
        'mobile_handoff_next_url': next_url,
        'mobile_handoff_list_url': url_for('erp_drawing_workbench.erp_drawing_workbench_detail', order_id=order.id),
        'mobile_handoff_turn': build_drawing_turn(
            desk.drawing_status, bool(desk.assignee_ids), buttons.can_transfer, buttons.can_confirm_receipt,
            len(files), transfer_round, gated=buttons.transfer_gated_by_revision_checklist,
            handover=handover_badge_fields(order, desk.s_data, stage_code)['handover_badge'],
        ),
        'mobile_handoff_invalid_drawing_key': invalid_key,
    }


def _production_sheet_url(order: Order, user: Any) -> str:
    """머리의 "생산 작업 시트 열기". 생산 · 시공 단계이고 생산 화면을 볼 수 있는 사람에게만 준다."""
    if is_drawing_hotfix_stage(order) and can_view_production_home(user):
        return url_for('erp_production_page.erp_production_sheet_page', order_id=order.id)
    return ''


def _page_context(desk: DetailDesk, ask: DetailAsk) -> dict[str, Any]:
    """템플릿에 넘기는 값을 묶음마다 만들어 모은다."""
    order, user = desk.order, desk.user
    requests = request_context(desk, ask)
    buttons = detail_button_permissions(user, order, desk.s_data, desk.drawing_status, requests['latest_transfer'])
    return {
        **requests,
        **buttons.for_page(),
        **head_context(desk, requests['unread_total']),
        **_handoff_context(desk, ask, requests['revision_requests'], buttons),
        **order_change_context(desk, can_ack=buttons.is_drawing_participant or buttons.is_admin),
        **card_context(desk),
        'production_sheet_url': _production_sheet_url(order, user),
        **viewer_context(user),
        **send_context(desk, buttons),
    }


@login_required
def erp_drawing_workbench_detail(order_id: int) -> Any:
    """도면 작업실 상세: 도면팀과 주문 담당이 함께 보는 화면."""
    db = get_db()
    current_user = getattr(g, 'current_user', None)
    mobile_v2_active = is_mobile_v2_shell(
        resolve_shell_variant_cached(current_user.id if current_user else None)
    )
    order = find_detail_order(db, order_id)
    if not order:
        flash('주문을 찾을 수 없습니다.', 'warning')
        return redirect(url_for('erp_drawing_workbench.erp_drawing_workbench_dashboard'))
    ctx = _page_context(open_desk(db, order, current_user), read_ask(request.args))
    template_name = (
        'drawing_detail/workbench_detail_fragment.html'
        if wants_erp_shell_tab_body(request)
        else 'drawing_detail/workbench_detail.html'
    )
    response = make_response(render_template(template_name, mobile_handoff_active=mobile_v2_active, **ctx))
    apply_erp_shell_fragment_headers(response, request)
    return response
