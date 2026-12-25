"""도면 작업판의 주소."""

from typing import Any, Mapping

from flask import flash, g, make_response, redirect, render_template, request, url_for

from foms.areas.drawing_base.service.confirm_drawing_gate import effective_drawing_status
from foms.areas.drawing_base.service.fix import unhandled_requests
from foms.areas.drawing_base.service.key_safety import is_own_order_key
from foms.areas.drawing_base.service.order_change_alert import is_order_change_pending
from foms.areas.drawing_base.service.transfer import is_drawing_hotfix_stage, sends_only_other_sheets
from foms.areas.drawing_base.service.turn import _build_drawing_turn
from foms.areas.drawing_confirm.service.customer_send import drawing_round_info
from foms.areas.drawing_confirm.service.customer_send_view import build_customer_send_view
from foms.areas.drawing_confirm.service.partial_view import build_confirm_result_view, build_ok_scope
from foms.areas.drawing_confirm.service.remove_one import can_remove_drawing_before_confirm
from foms.areas.drawing_confirm.service.revision_source import request_rounds, revision_source_tag, staff_request_tag
from foms.areas.drawing_detail.queries.detail_page import _common_measure_photos
from foms.areas.drawing_detail.service.detail_page import (
    _build_detail_history,
    _build_handoff_thread,
    _build_handoff_viewer_files,
    _build_order_change_line,
    _collect_order_change_events,
    _detail_button_permissions,
    _detail_order_brief,
    _drawing_file_key,
    _event_target_numbers,
    _history_event_after,
    _is_drawing_image,
    _mark_order_change_ack_targets,
)
from foms.areas.drawing_fix.service.factory_view import pending_split_text, workbench_factory_view
from foms.areas.drawing_fix.service.requests_view import factory_requests_view, mark_focus
from foms.areas.drawing_wizard.service.pending_versions import _alive_pending_list
from foms.areas.drawing_workbench.queries.as_rows import build_as_media
from foms.areas.drawing_workbench.service.as_rows import build_as_drawing_detail
from foms.areas.drawing_workbench.service.board import remake_card_view
from foms.areas.drawing_workbench.service.display import build_stray_drawing_files
from foms.areas.drawing_workbench.service.handover_badge import handover_badge_fields
from foms.areas.drawing_workbench.service.production import fix_progress_view
from foms.areas.drawing_workbench.service.tablet_pc_same import applies as drawing_tablet_pc_same
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.common.erp_shell_http import apply_erp_shell_fragment_headers, wants_erp_shell_tab_body
from foms.services.erp_display import _drawing_next_action_text, _drawing_status_label, _ensure_dict, _erp_get_stage
from foms.services.erp_permissions import can_edit_erp
from foms.services.erp_policy import STAGE_NAME_TO_CODE, get_assignee_ids
from foms.services.erp_product_items import build_product_items_for_order
from foms.services.feature_flags import is_mobile_v2_shell, resolve_shell_variant_cached
from foms.services.files.list_thumb import list_thumb_url
from foms.services.orders.erp_policy_permissions import can_set_sheet_factory
from foms.services.orders.manager_names import manager_label_from_parties
from foms.services.orders.order_mutation_policy import POLICY_REGISTRY, evaluate_policy
from foms.services.orders.state_axes import read_main_stage
from foms.services.production.drawing_item_link import item_link_view
from foms.services.production.home_access import can_view_production_home
from models import Order, User


def _build_handoff_files(order_id: int, drawing_files: list[Any], history: list[Mapping[str, Any]], selected_key: str) -> list[dict[str, Any]]:
    """Build drawing file rows for the mobile handoff list/detail surfaces."""
    # 회차 = 설계서 2026-09-29 Q2 규칙(1 + 마지막 전달 앞 수정요청 수) — 화면의 모든 "N차" 가 같은 함수.
    latest_transfer_round = drawing_round_info({'drawing_transfer_history': history}).round
    latest_transfer_note = ''
    revision_targets: set[int] = set()
    revision_applied: set[int] = set()
    target_notes: dict[int, str] = {}
    for event in history:
        action = (event.get('action') or '').upper()
        targets = _event_target_numbers(event)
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
        key = _drawing_file_key(file_obj, idx)
        filename = str(file_map.get('filename') or key.rsplit('/', 1)[-1] or f'{idx + 1}번 도면')
        # 저장된 view_url·download_url 은 쓰지 않는다(SPEC §4.3.4) — key 로만 만들고,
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
            'is_image': _is_drawing_image(filename),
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
    file_keys = [_drawing_file_key(f, idx) for idx, f in enumerate(drawing_files)]
    handoff_invalid_drawing_key = ''
    selected_key = requested_drawing_key if requested_drawing_key in file_keys else ''
    # 모바일 스레드는 상세 보기에만 있다 — 요청 탭 착지도 딥링크로 봐야 여러 장 주문에서 스레드가 보인다.
    deep_link_requested = bool(highlight_event_id or highlight_target_no or requests_tab_landing)
    if requested_drawing_key and requested_drawing_key not in file_keys:
        handoff_invalid_drawing_key = '선택한 도면을 찾을 수 없습니다.'
    if not selected_key and highlight_target_no and 1 <= highlight_target_no <= len(file_keys):
        selected_key = file_keys[highlight_target_no - 1]
    # 강조된 수정요청(요청 탭 착지의 최근 미체크 · event_id)이 가리키는 도면을 연다 — 1번 도면 고정이 아니라(2d 리뷰).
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


@login_required
def erp_drawing_workbench_detail(order_id):
    """도면 작업실 상세: 도면팀↔주문담당 협업 실행판."""
    db = get_db()
    current_user = getattr(g, 'current_user', None)
    mobile_v2_active = is_mobile_v2_shell(
        resolve_shell_variant_cached(current_user.id if current_user else None)
    )
    order = db.query(Order).filter(Order.id == order_id, Order.active_filter(), Order.is_erp_order.is_(True)).first()
    if not order:
        flash('주문을 찾을 수 없습니다.', 'warning')
        return redirect(url_for('erp_drawing_workbench.erp_drawing_workbench_dashboard'))

    s_data = _ensure_dict(order.structured_data)
    # 도면 마법사 [저장]본(전달 대기) 목록 — 상세 상단 패널·전달 모달 카드에서 사용.
    drawing_pending = _alive_pending_list(s_data)
    stage = _erp_get_stage(order, s_data)
    drawing_status = effective_drawing_status(s_data, default='PENDING')  # 판정 정본(2a-2)
    drawing_files = list(s_data.get('drawing_current_files', []) or [])
    history_raw = list(s_data.get('drawing_transfer_history', []) or [])
    requested_drawing_key = (request.args.get('drawing_key') or '').strip()

    history = _build_detail_history(order_id, history_raw, drawing_files)

    # 요청사항 카드·타임라인 배지 "고객 요청 · 1차 · 카톡 답장"(revision_requests 는 같은 dict 를 공유한다).
    request_round_by_index = request_rounds(history)
    for h_index, h in enumerate(history):
        if h.get('action') == 'REQUEST_REVISION':
            h['source_tag'] = revision_source_tag(h, request_round_by_index.get(h_index, 0))
    revision_requests = [h for h in history if h.get('action') == 'REQUEST_REVISION']
    revision_requests.reverse()
    # 직원이 한 요청 줄의 표 "수정 요청 · 영업"(사장님 2026-11-26 — 공장 요청 줄 "수정 요청 · 공장"과 같은 꼴). 요청한 사람 팀을 한 번에 읽는다.
    _staff_ids = sorted({int(r['by_user_id']) for r in revision_requests if not r.get('source_tag') and str(r.get('by_user_id') or '').isdigit()})
    _teams = dict(db.query(User.id, User.team).filter(User.id.in_(_staff_ids)).all()) if _staff_ids else {}  # perf-ok: 요청한 사람 id IN 한 번
    for r in revision_requests:
        _uid = r.get('by_user_id')
        r['staff_tag'] = staff_request_tag(r, _teams.get(int(_uid)) if str(_uid or '').isdigit() else None)
    unread_count = 0
    for h in revision_requests:
        review_raw = h.get('review_check')
        review = review_raw if isinstance(review_raw, dict) else {}
        if not bool(review.get('checked')):
            unread_count += 1
    unread_total = unread_count + len(unhandled_requests(s_data))  # 머리 줄 · 체크리스트용(공장 요청 포함). unread_count 는 영업 요청만(모바일 막힘 글이 쓴다)
    transfer_events = [h for h in history if h.get('action') == 'TRANSFER']
    latest_transfer = transfer_events[-1] if transfer_events else None
    prev_transfer = transfer_events[-2] if len(transfer_events) > 1 else None

    if latest_transfer and revision_requests:
        latest_req = revision_requests[0]
        if _history_event_after(latest_transfer, latest_req):
            latest_keys = {f.get('key') for f in (latest_transfer.get('files') or []) if isinstance(f, dict) and f.get('key')}
            for df in drawing_files:
                if isinstance(df, dict) and df.get('key') in latest_keys:
                    df['is_revision'] = True

    active_tab = (request.args.get('tab') or 'timeline').strip().lower()
    if active_tab not in ('timeline', 'requests', 'compare'):
        active_tab = 'timeline'
    highlight_event_id = (request.args.get('event_id') or '').strip()
    try:
        highlight_target_no = int(request.args.get('target_no') or 0) or None
    except (TypeError, ValueError):
        highlight_target_no = None

    for h in history:
        h['is_highlight'] = bool(highlight_event_id) and h.get('event_key') == highlight_event_id
    for h in revision_requests:
        h['is_highlight'] = (bool(highlight_event_id) and h.get('event_key') == highlight_event_id) or (highlight_target_no and int(h.get('target_no') or 0) == int(highlight_target_no))
    # 알림 착지(`?tab=requests` — 웹푸시·실시간 창)는 어느 요청인지 안 싣는다. 그 뜻은 "수정요청을 봐라"
    # 이므로 가장 최근 미체크 요청을 강조한다(원장 M14-c). 명시 강조(event_id·target_no)가 있으면 그것만.
    requests_tab_landing = active_tab == 'requests'
    # 서랍의 공장 요청 줄은 `?fix=<요청 번호>` 를 싣는다 — 그 공장 카드가 맞으면 영업 요청 강조는 켜지 않는다(공장 카드 쪽이 강조).
    factory_requests = factory_requests_view(order, s_data, current_user)
    fix_focused = mark_focus(factory_requests, request.args.get('fix'))
    if requests_tab_landing and not fix_focused and not any(h.get('is_highlight') for h in revision_requests):
        first_unchecked = next(
            (h for h in revision_requests
             if not bool((h.get('review_check') if isinstance(h.get('review_check'), dict) else {}).get('checked'))),
            None,
        )
        if first_unchecked is not None:
            first_unchecked['is_highlight'] = True

    draw_assignee_ids = get_assignee_ids(order, 'DRAWING_DOMAIN')
    has_assignee = bool(draw_assignee_ids)
    (
        is_drawing_participant, is_admin, can_transfer, show_transfer_assignee_only_hint,
        transfer_gated_by_revision_checklist, can_open_transfer, can_toggle_revision_check,
        can_request_revision, can_confirm_receipt, can_cancel_revision_request, can_cancel_transfer,
    ) = _detail_button_permissions(current_user, order, s_data, drawing_status, latest_transfer)

    customer_name = (((s_data.get('parties') or {}).get('customer') or {}).get('name')) or '-'
    manager_name = manager_label_from_parties(s_data.get('parties')) or (order.manager_name or '-') or '-'
    users_by_id = {
        u.id: u for u in db.query(User).filter(User.id.in_(draw_assignee_ids)).all()  # perf-ok
    } if draw_assignee_ids else {}
    assignee_names = []
    for uid in draw_assignee_ids:
        u = users_by_id.get(uid)
        if u is not None and u.name is not None:
            assignee_names.append(u.name)
    assignee_text = ', '.join(assignee_names) if assignee_names else '미지정'
    next_action = _drawing_next_action_text(drawing_status, has_assignee)
    status_label = _drawing_status_label(drawing_status)
    checklist = [
        {'label': '도면 담당자 지정', 'ok': has_assignee},
        {'label': '최신 전달본 확인', 'ok': bool(drawing_files)},
        {'label': '요청사항 확인', 'ok': unread_total == 0},
    ]
    transfer_round = drawing_round_info(s_data).round  # 회차(Q2)
    (
        handoff_invalid_drawing_key, handoff_view, handoff_files, selected_file,
        selected_index, handoff_prev_url, handoff_next_url,
    ) = _pick_handoff_drawing(
        order, drawing_files, history, revision_requests, requested_drawing_key,
        highlight_event_id, highlight_target_no, requests_tab_landing,
    )
    handoff_turn = _build_drawing_turn(
        drawing_status,
        has_assignee,
        can_transfer,
        can_confirm_receipt,
        len(handoff_files),
        transfer_round,
        gated=transfer_gated_by_revision_checklist,
        handover=handover_badge_fields(
            order, s_data, STAGE_NAME_TO_CODE.get(_erp_get_stage(order, s_data) or '', ''),
        )['handover_badge'],
    )
    handoff_thread = _build_handoff_thread(history, order_id=order.id)

    product_items = build_product_items_for_order(db, order)
    order_change_pending = is_order_change_pending(s_data)
    # 최초 입력 줄(빈칸·'상담' → 첫 값)은 humanize 단계에서 걷힌다. 걷고 나서 남는 줄이 없는
    # 이벤트는 통째로 소음이므로 피드에서 뺀다(과거에 쌓인 이력도 읽기 시점에 함께 정리된다).
    order_change_events, latest_order_change_note = _collect_order_change_events(history)
    order_change_line = _build_order_change_line(order_change_events)
    # 확인(ack) 권한은 API 게이트와 같은 축이다(도면 작업 참여자 + 관리자). 권한이 없는
    # 영업 시점에는 버튼을 아예 그리지 않는다 — 옛 배너는 그려 놓고 403 을 만들었다.
    can_ack_order_change = bool(is_drawing_participant or is_admin)
    if order_change_pending and can_ack_order_change:
        # 확인은 주문 단위다. 데스크톱 변경 이력 카드에서도 가장 최근 미확인 건 하나에만 버튼을 붙인다.
        _mark_order_change_ack_targets(order_change_events, handoff_thread)
    # 주문 변경 이력은 도면 쪽(도면 작업 참여자 + 관리자)만 본다 — 영업 아이디는 자기가 바꾼
    # 주문을 도면 화면에서 다시 읽을 까닭이 없다(2026-09-30 사용자 결정). 확인 권한과 같은 축.
    history_for_view = history
    history_json_for_view = history_raw
    if not can_ack_order_change:
        history_json_for_view = [
            h for h in history_raw
            if not (isinstance(h, Mapping) and (h.get('action') or '').upper() == 'ERP_ORDER_CHANGED')
        ]
        handoff_thread = [
            e for e in handoff_thread if (e.get('action') or '').upper() != 'ERP_ORDER_CHANGED'
        ]
        history_for_view = [
            h for h in history if (h.get('action') or '').upper() != 'ERP_ORDER_CHANGED'
        ]
        order_change_pending = False
        latest_order_change_note = ''
        order_change_events = []
        order_change_line = _build_order_change_line([])

    # 도면 상세 전용: 공통 실측 이미지(항목에 매핑되지 않은 첨부) 수집
    common_measure_photos = _common_measure_photos(db, order_id, product_items)
    measure_photos = []  # 템플릿 호환용 (미사용)
    # 완료 주문 AS 도면 카드(설계서 §4.4 2판): 값은 조회 0, 사진 · 동영상은 카드가 보일 때만 조회 1번.
    as_drawing_detail = build_as_drawing_detail(order, s_data, current_user)
    if as_drawing_detail.get("show"):
        as_drawing_detail["media"] = build_as_media(db, order_id, s_data)
    # 도면 칸에 따로 올라온 파일(사본) — 도면팀이 여기서 지운다(주문 5690). 도면팀은 ERP 주문
    # 화면을 못 연다(can_edit_erp). PC 상세만 그린다.
    stray_drawing_files = build_stray_drawing_files(db, order, s_data, current_user)
    # 장의 공장(설계서 2026-11-23 §8-5) — 2공장 장이 없고 고를 수도 없으면 None(현재 버전 · 보낼 시트 칸 그대로). 조회 0.
    sheet_factory = workbench_factory_view(
        s_data, order_id=order.id, can_set=bool(current_user and can_set_sheet_factory(current_user)),
        stage=read_main_stage(order))
    # '공장 진행' 칸 · 머리 "생산 작업 시트 열기"(설계서 2026-11-25 §2-2, D3) — 생산 · 시공 단계만(그 밖 None · 조회 0, 생산은 표시 1번).
    fix_progress = fix_progress_view(db, order, s_data, current_user)
    production_sheet_url = (
        url_for('erp_production_page.erp_production_sheet_page', order_id=order.id)
        if is_drawing_hotfix_stage(order) and can_view_production_home(current_user) else ''
    )

    ctx = dict(
        order=order,
        stage=stage,
        drawing_status=drawing_status,
        drawing_status_label=status_label,
        next_action=next_action,
        customer_name=customer_name,
        order_brief=_detail_order_brief(order, s_data),
        manager_name=manager_name,
        assignee_text=assignee_text,
        drawing_files=drawing_files,
        drawing_pending=drawing_pending,
        history=history_for_view,
        revision_requests=revision_requests,
        latest_transfer=latest_transfer,
        prev_transfer=prev_transfer,
        active_tab=active_tab,
        highlight_event_id=highlight_event_id,
        highlight_target_no=highlight_target_no,
        unread_count=unread_count,
        unread_total=unread_total,
        order_change_pending=order_change_pending,
        latest_order_change_note=latest_order_change_note,
        order_change_events=order_change_events,
        order_change_line=order_change_line,
        can_ack_order_change=can_ack_order_change,
        checklist=checklist,
        mobile_handoff_view=handoff_view,
        mobile_handoff_files=handoff_files,
        mobile_handoff_viewer_files=_build_handoff_viewer_files(handoff_files),
        mobile_handoff_selected_file=selected_file,
        mobile_handoff_selected_index=selected_index,
        mobile_handoff_prev_url=handoff_prev_url,
        mobile_handoff_next_url=handoff_next_url,
        mobile_handoff_list_url=url_for('erp_drawing_workbench.erp_drawing_workbench_detail', order_id=order.id),
        mobile_handoff_turn=handoff_turn,
        mobile_handoff_thread=handoff_thread,
        mobile_handoff_invalid_drawing_key=handoff_invalid_drawing_key,
        mobile_handoff_active=mobile_v2_active,
        can_transfer=can_transfer,
        show_transfer_assignee_only_hint=show_transfer_assignee_only_hint,
        can_open_transfer=can_open_transfer,
        transfer_gated_by_revision_checklist=transfer_gated_by_revision_checklist,
        can_toggle_revision_check=can_toggle_revision_check,
        can_request_revision=can_request_revision,
        can_confirm_receipt=can_confirm_receipt,
        can_cancel_revision_request=can_cancel_revision_request,
        can_cancel_transfer=can_cancel_transfer,
        can_edit_erp=can_edit_erp(current_user),
        dw_pc_same=drawing_tablet_pc_same(current_user),  # 도면팀 · 관리자 태블릿 = PC 화면(§12)
        my_id=current_user.id if current_user else 0,
        my_role=current_user.role if current_user else '',
        my_team=current_user.team if current_user else '',
        my_name=current_user.name if current_user else '',
        history_json=history_json_for_view,
        product_items=product_items,
        measure_photos=measure_photos,
        common_measure_photos=common_measure_photos,
        stray_drawing_files=stray_drawing_files,
        sheet_factory=sheet_factory,
        sheet_factory_send=pending_split_text(drawing_pending, sheet_factory['by_sheet']) if sheet_factory else '',
        fix_progress=fix_progress,
        # 요청사항 칸 공장 요청 줄 · [반영 완료] · [요청 반려](설계서 2026-11-25 §2-2, D4) — 조회 0, 공장 요청이 없으면 빈 목록.
        factory_requests=factory_requests,
        production_sheet_url=production_sheet_url,
        # 완료 주문 AS 도면 카드·맨 위 단추(설계서 2026-11-11-as-drawing-after-completion §6.1) — 조회 0.
        as_drawing=as_drawing_detail,
        remake=remake_card_view(db, order, s_data, current_user),  # 재시공 카드(설계서 2026-12-16 §6) — 꺼지면 None
        # 생산·시공 단계 = 보내면 영업 확인 없이 바로 최종(전달 창 안내·기본 교체).
        drawing_hotfix_stage=is_drawing_hotfix_stage(order),
        item_link=item_link_view(order, s_data),  # 제품마다 시공일이 다르면 전달 창에서 어느 제품 도면인지 묻는다 — 아니면 None
        hotfix_factory_pick=is_drawing_hotfix_stage(order) and can_set_sheet_factory(current_user),
        # 전달 창 기본 방식 = 추가: 생산·시공 단계의 한 장뿐인 최종 도면과 전달 대기 시트가 서로 다른 시트일 때
        # (서버가 방식 없는 전달을 더하는 조건과 같다 — 기본 "교체"가 다른 제품 도면을 지우지 않게).
        # 수정 요청에 답할 때(RETURNED)도 같다. 확정 전(TRANSFERRED)은 전체 교체 그대로.
        transfer_default_append=bool(
            is_drawing_hotfix_stage(order) and drawing_status in ('CONFIRMED', 'RETURNED')
            and sends_only_other_sheets(drawing_files, drawing_pending, s_data)
        ),
        # 확정 창 ①제품 ②최종 생산 도면(DRAWING-PARTIAL-CONFIRM) — 순수 계산, 조회 0.
        ok_scope=build_ok_scope(s_data),
        confirm_result=build_confirm_result_view(s_data),
        can_cancel_items=evaluate_policy(POLICY_REGISTRY['ITEM_CANCEL'], current_user).allowed if current_user else False,
        # 컨펌 전 도면 한 장 [빼기] 단추(설계서 2026-12-08) — 허용 상태 · 2장 이상 · 권한. 서버 라우트가 같은 세 가지를 다시 막는다.
        can_remove_drawing_file=can_remove_drawing_before_confirm(current_user, order),
        # 도면 탭 고객 보내기 화면값(설계서 2026-09-29 §4.5) — 모든 키가 늘 있다. 조회 2번(발송 이벤트·링크).
        customer_send=build_customer_send_view(
            db, order, s_data, current_user, drawing_status=drawing_status,
            sales_side=can_request_revision, can_confirm_receipt=can_confirm_receipt,
            can_cancel_revision=can_cancel_revision_request, is_admin=is_admin,
            is_drawing_participant=is_drawing_participant,
            # 모바일 바에 템플릿이 따로 그리는 도면 쪽 버튼(전달·전달 취소) — 넘침([더 보기]) 판정용.
            drawing_mobile_buttons=int(bool(can_transfer or show_transfer_assignee_only_hint))
            + int(bool(can_cancel_transfer)),
        ),
    )
    template_name = (
        'drawing/workbench_detail_fragment.html'
        if wants_erp_shell_tab_body(request)
        else 'drawing/workbench_detail.html'
    )
    response = make_response(render_template(template_name, **ctx))
    apply_erp_shell_fragment_headers(response, request)
    return response
