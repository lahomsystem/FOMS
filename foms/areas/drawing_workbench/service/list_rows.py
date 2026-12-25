"""도면 작업판의 규칙."""

from typing import Any, Mapping

from foms.areas.drawing_as.service.drawing import (
    AS_DRAWING_STAGES,
    is_as_drawing_stage,
)
from foms.areas.drawing_as.service.drawing import (
    current_round as current_as_round,
)
from foms.areas.drawing_base.service.confirm_drawing_gate import effective_drawing_status
from foms.areas.drawing_base.service.confirm_partial import active_items
from foms.areas.drawing_base.service.fix import unhandled_requests
from foms.areas.drawing_base.service.order_change_alert import is_order_change_pending
from foms.areas.drawing_base.service.order_change_diff import drawing_work_started
from foms.areas.drawing_base.service.order_change_text import _change_parts, join_changes_text, summarize_changes
from foms.areas.drawing_base.service.turn import (
    _build_drawing_turn,
    _history_event_at_raw,
    _resolve_construction_date_display,
)
from foms.areas.drawing_confirm.service.customer_send import drawing_round_info, round_text
from foms.areas.drawing_confirm.service.revision_source import is_customer_request
from foms.areas.drawing_fix.service.transfer import can_upload_final_drawing
from foms.areas.drawing_workbench.service.as_rows import as_round_row_fields, as_search_hit_row_fields
from foms.areas.drawing_workbench.service.display import pick_row_thumbnail_url, resolve_row_image_list
from foms.areas.drawing_workbench.service.handover_badge import handover_badge_fields
from foms.areas.drawing_workbench.service.list_filter import _workbench_row_in_queue
from foms.areas.drawing_workbench.service.list_status import (
    _construction_badge_level,
    _drawing_next_action_tone,
    _drawing_row_sla_level,
    _drawing_row_status_label,
    _drawing_wizard_has_saved_work,
    _workbench_bucket,
)
from foms.areas.drawing_workbench.service.production import production_row_fields
from foms.services.datetime_kst import format_datetime_kst
from foms.services.erp_display import (
    _can_modify_sales_domain,
    _drawing_next_action_text,
    _ensure_dict,
    _erp_alerts,
    _erp_get_stage,
)
from foms.services.erp_permissions import is_order_related_to_user
from foms.services.erp_policy import (
    STAGE_NAME_TO_CODE,
    can_transfer_drawing,
    get_assignee_ids,
    has_pending_unchecked_drawing_revision_requests,
)
from foms.services.erp_quest_display import load_assignee_user_map_batch, resolve_order_role_assignees
from foms.services.orders.manager_names import manager_label_from_parties
from foms.services.orders.state_axes import erp_row_is_on_hold
from foms.services.partners.schedule_request import pending_request, request_text


def _drawing_assignee_text(sd: Mapping[str, Any]) -> str:
    """도면 담당 이름을 쉼표로 이어 돌려준다. 없으면 '미지정'."""
    assignees = list(sd.get('drawing_assignees', []) or [])
    assignee_names = []
    for a in assignees:
        if isinstance(a, dict) and (a.get('name') or '').strip():
            assignee_names.append((a.get('name') or '').strip())
        elif isinstance(a, str) and a.strip():
            assignee_names.append(a.strip())
    assignee_text = ', '.join(assignee_names) if assignee_names else '미지정'
    return assignee_text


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


def _row_turn_fields(
    drawing_status: str,
    has_assignee: bool,
    can_transfer_row: bool,
    can_confirm_row: bool,
    can_sales: bool,
    file_count: int,
    transfer_round: Any,
    gated_row: bool,
    handover: str = '',
) -> dict[str, Any]:
    """줄의 차례 · 주 단추 · 다음 할 일 칸 값을 만든다."""
    turn = _build_drawing_turn(
        drawing_status,
        has_assignee,
        can_transfer_row,
        can_confirm_row,
        file_count,
        transfer_round,
        gated=gated_row,
        handover=handover,
    )
    primary_action_query = ''
    if can_confirm_row:
        primary_action = {'label': '고객컨펌 완료', 'icon': 'fa-check-double'}
    elif can_transfer_row and gated_row:
        # 막힌 전달 대신 지금 할 일(반영 체크) — 요청 탭 착지가 미체크 수정요청으로 데려간다(M14-c).
        primary_action = {'label': '반영 체크', 'icon': 'fa-list-check'}
        primary_action_query = '?tab=requests'
    elif can_transfer_row:
        primary_action = {'label': '도면 전달', 'icon': 'fa-paper-plane'}
    elif drawing_status == 'TRANSFERRED' and can_sales:
        primary_action = {'label': '수정 요청', 'icon': 'fa-undo'}
    else:
        primary_action = {'label': '작업 열기', 'icon': 'fa-external-link-alt'}
    return {
        'turn_label': turn['label'],
        'turn_sub': turn['sub'],
        'turn_tone': turn['tone'],
        'primary_action_label': primary_action['label'],
        'primary_action_icon': primary_action['icon'],
        'primary_action_query': primary_action_query,
        'next_action': _drawing_next_action_text(drawing_status, has_assignee),
        'next_action_tone': _drawing_next_action_tone(drawing_status, has_assignee),
    }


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


def _row_latest_fields(
    sd: Mapping[str, Any],
    last_event: Any,
    transfer_round: Any,
    history: list[Any],
    latest_request_note: str,
    latest_request_is_customer: bool,
) -> dict[str, Any]:
    """줄의 최근 이벤트 · 최근 전달 · 최근 수정 요청 칸 값을 만든다."""
    # 최신 전달(TRANSFER) 요약 1줄: 'N차 전달 · M/D HH:MM · 이름' (이미 로드된 history 파생, 추가 쿼리 없음).
    latest_transfer_line = ''
    for h in reversed(history):
        if isinstance(h, dict) and h.get('action') == 'TRANSFER':
            _t_at = format_datetime_kst(_history_event_at_raw(h), '%m/%d %H:%M') or ''
            _t_by = str(h.get('by_user_name') or '').strip()
            _t_seg = [f'{transfer_round}차 전달' if transfer_round else '전달']
            if _t_at:
                _t_seg.append(_t_at)
            if _t_by:
                _t_seg.append(_t_by)
            latest_transfer_line = ' · '.join(_t_seg)
            break
    h_action = (last_event or {}).get('action') or ''
    h_action_label = {
        'TRANSFER': '도면 전달', 'REQUEST_REVISION': '수정 요청',
        'REVISION_CANCELLED': '수정요청 취소',
        'CANCEL_TRANSFER': '전달 취소', 'CONFIRM_RECEIPT': '고객컨펌 완료',
        'ERP_ORDER_CHANGED': '주문 변경',
        'REMOVE': '도면 빼기',
    }.get(h_action, h_action or '-')
    # 최근 이벤트 note 는 write-time 고정본이라 이전 엔트리에 raw JSON 이 박제돼 있다.
    # 실행판(상세)과 동일하게 렌더마다 changes 를 재변환해 표시 문자열을 만든다(추가 쿼리 없음).
    # latest_event_parts: 같은 재변환 결과의 조각 리스트(PC 목록 세로 스택·접기용).
    # 비변경 이벤트는 빈 리스트 → 템플릿이 기존 note 1줄 표기로 폴백한다.
    _last_changes = (last_event or {}).get('changes')
    if h_action == 'ERP_ORDER_CHANGED' and isinstance(_last_changes, list) and _last_changes:
        _keep_adds = drawing_work_started(sd)
        latest_event_parts = _change_parts(_last_changes, keep_item_add_rows=_keep_adds)
        latest_event_note = summarize_changes(_last_changes, keep_item_add_rows=_keep_adds)
        latest_event_note_full = join_changes_text(_last_changes, keep_item_add_rows=_keep_adds)
    else:
        latest_event_parts = []
        latest_event_note = str((last_event or {}).get('note') or '')
        latest_event_note_full = latest_event_note
    return {
        # 원본은 UTC — 한국 시각(KST)으로 바꿔 내보낸다(폰 화면과 같게). 정렬(updated_at)도 같은 형식이라 그대로 맞는다.
        'latest_event_at': (
            format_datetime_kst(_history_event_at_raw(last_event or {}))
            or _history_event_at_raw(last_event or {})
            or '-'
        ),
        'latest_event_label': h_action_label,
        'latest_event_action': h_action,
        'latest_event_note': latest_event_note,
        'latest_event_note_full': latest_event_note_full,
        'latest_event_parts': latest_event_parts,
        'latest_transfer_line': latest_transfer_line,
        'latest_request_note': latest_request_note,
        'latest_request_is_customer': latest_request_is_customer,
    }


def _row_summary_fields(
    o: Any,
    sd: Mapping[str, Any],
    customer_name: str,
    manager_name: str,
    assignee_text: str,
    has_assignee: bool,
    measurement_assignee_text: str,
) -> dict[str, Any]:
    """줄의 주문 · 고객 · 시공일 · 제품 요약 · 담당 칸 값을 만든다."""
    construction_date = _resolve_construction_date_display(o, sd)
    # 협력사(라운즈 등) 주문은 우리 시공일 전엔 보낸 희망 시공일을 보인다. sd 는 이미 읽었다.
    _req = None if construction_date else pending_request(sd, o.erp_stage_code or '')
    construction_requested = request_text(_req)
    # 날짜 없는 희망(예: '시공일 미정')은 회색, 날짜 있으면 파란색.
    construction_requested_level = 'info' if str((_req or {}).get('date') or '').strip() else 'none'
    # 제품 요약(고객·제품 카드용) — 이미 로드된 sd['items']에서 파생(추가 쿼리 없음).
    _sd_items = active_items(sd)  # 취소 품목은 카드 요약에서 뺀다
    product_summary = ', '.join(
        str((it.get('product_name') or '').strip())
        for it in _sd_items
        if isinstance(it, dict) and (it.get('product_name') or '').strip()
    )[:60]
    return {
        'id': o.id,
        'is_self_measurement': getattr(o, 'is_self_measurement', False),
        'customer_name': customer_name,
        'construction_date': construction_date,
        'construction_requested': construction_requested,
        'construction_requested_level': construction_requested_level,
        'product_summary': product_summary,
        'manager_name': manager_name,
        'assignee_text': assignee_text,
        'no_assignee': not has_assignee,
        'measurement_assignee_text': measurement_assignee_text,
    }


def _row_queue_scope(
    o: Any,
    sd: Mapping[str, Any],
    include_confirmed: bool,
    as_search_clause: Any,
) -> tuple[str, str, bool, bool, bool, bool, bool]:
    """주문의 단계 · 도면 상태 · 수령 대기 · AS 도면 여부와 기본 큐에 드는지를 돌려준다."""
    stage_raw = _erp_get_stage(o, sd)
    stage_code = STAGE_NAME_TO_CODE.get(stage_raw or '', stage_raw or '')
    drawing_status = effective_drawing_status(sd, default='PENDING')  # 판정 정본(2a-2)
    is_drawing_stage = (stage_code == 'DRAWING')
    is_active_revision = (drawing_status == 'RETURNED')
    # 고객컨펌·생산 단계에서 새 도면이 와 영업 고객컨펌 완료를 기다리는 주문(build_drawing_queue_filter 와 같은 축).
    is_post_drawing_receipt = (
        drawing_status == 'TRANSFERRED' and stage_code in ('CONFIRM', 'PRODUCTION')
    )
    is_confirmed = (drawing_status == 'CONFIRMED')
    # 완료 주문 AS 도면: 열린 차수가 있으면 늘 넣고, 검색으로 찾은 완료 주문도 넣는다.
    as_open = current_as_round(sd) is not None
    as_search_hit = bool(as_search_clause is not None) and not as_open and is_as_drawing_stage(o)
    is_handover = bool(handover_badge_fields(o, sd, stage_code)['handover_badge'])
    # 시공까지 끝난 주문(CS · 완료)의 옛 '수정 요청됨'은 기본 큐에서 뺀다. 이 주문이 도면을 다시 그리는 길은 AS 도면(as_open)뿐이다.
    is_finished_stage = stage_code in AS_DRAWING_STAGES
    in_queue = _workbench_row_in_queue(
        as_open, as_search_hit, is_confirmed, include_confirmed,
        is_drawing_stage, is_active_revision and not is_finished_stage, is_post_drawing_receipt, is_handover,
    )
    return (
        stage_code, drawing_status, is_active_revision, is_post_drawing_receipt,
        as_open, as_search_hit, in_queue,
    )


def _row_status_fields(
    o: Any,
    stage_code: str,
    drawing_status: str,
    bucket: str,
    has_saved_work: bool,
    drawing_files: list[Any],
    transfer_round: Any,
    pending_count: int,
    image_files: list[Any],
    can_review_perm: bool,
    latest_request_no: int | None,
) -> dict[str, Any]:
    """줄의 상태 · 도면 파일 · 판정 권한 · 대상 번호 칸 값을 만든다."""
    return {
        'drawing_status': drawing_status,
        'has_saved_work': has_saved_work,
        'bucket': bucket,
        'drawing_status_label': _drawing_row_status_label(bucket, drawing_status),
        'is_on_hold': erp_row_is_on_hold(o, stage_code),  # 상태 배지 옆 '보류' 표(쿼리 0)
        'file_count': len(drawing_files),
        'transfer_round': transfer_round,
        'round_text': round_text(transfer_round),
        'pending_count': pending_count,
        'thumbnail_url': pick_row_thumbnail_url(image_files),
        # 뷰어 파일 목록(이미지만 — 비이미지 전달본은 뷰어 대상 밖, 카드 탭=시트 폴백).
        'drawing_files': image_files,
        'can_confirm_receipt_perm': can_review_perm,
        'can_request_revision': can_review_perm,
        'target_no': latest_request_no,
    }


def _row_schedule_fields(o: Any, sd: Mapping[str, Any], drawing_status: str) -> dict[str, Any]:
    """줄의 시공 D-day · 지연 · 오늘 마감 칸 값을 만든다."""
    alerts = _erp_alerts(o, sd, 0)
    due_today = (alerts.get('measurement_days') == 0 or alerts.get('construction_days') == 0)
    sla_level = _drawing_row_sla_level(alerts.get('construction_days'), drawing_status)
    return {
        'sla_level': sla_level,
        'is_overdue': sla_level == '지연',
        'due_today': due_today,
        # 시공 D-day(영업일 기준, 미정=None) + D-3 이내 플래그(시공 임박순 정렬·KPI·필터 소스).
        'construction_days': alerts.get('construction_days'),
        'construction_d3': bool(alerts.get('construction_d3')),
        'construction_badge_level': _construction_badge_level(alerts.get('construction_days')),
    }


def _row_search_hay(
    o: Any,
    customer_name: str,
    manager_name: str,
    assignee_text: str,
    last_event: Any,
    order_change_pending: bool,
) -> str:
    """목록 검색어를 견줄 한 줄 글을 만든다."""
    return ' '.join([
        str(o.id), str(customer_name), str(manager_name), str(assignee_text),
        str((last_event or {}).get('note') or ''),
        '주문변경' if order_change_pending else '',
    ]).lower()


def _build_workbench_rows(
    orders: list[Any],
    *,
    db: Any,
    current_user: Any,
    mine_scope: Any,
    mobile_v2_active: bool,
    include_confirmed: bool,
    as_search_clause: Any,
    production_id_set: set[int],
) -> list[dict[str, Any]]:
    """주문마다 작업실 목록 줄을 만든다(기본 큐에도 생산 중 칸에도 안 드는 주문은 뺀다)."""
    # 판정 권한 축(요청당 1회 — 주문 무관). 상세 라우트의 동일 판정과 같은 조건이며
    # `not is_drawing_team` 누락 금지: 누락 시 상세에선 숨는 버튼이 태블릿에서만 노출된다.
    is_admin = bool(current_user and current_user.role == 'ADMIN')
    is_drawing_team = bool(
        current_user and (getattr(current_user, 'team', None) or '').strip() == 'DRAWING'
    )

    rows = []
    order_sds = [_ensure_dict(o.structured_data) for o in orders]
    assignee_user_map = load_assignee_user_map_batch(db, order_sds)
    for o in orders:
        row = _build_workbench_row(
            o,
            db=db,
            current_user=current_user,
            mine_scope=mine_scope,
            mobile_v2_active=mobile_v2_active,
            include_confirmed=include_confirmed,
            as_search_clause=as_search_clause,
            production_id_set=production_id_set,
            is_admin=is_admin,
            is_drawing_team=is_drawing_team,
            assignee_user_map=assignee_user_map,
        )
        if row is not None:
            rows.append(row)
    return rows


def _build_workbench_row(
    o: Any, *, db: Any, current_user: Any, mine_scope: Any, mobile_v2_active: bool,
    include_confirmed: bool, as_search_clause: Any, production_id_set: set[int],
    is_admin: bool, is_drawing_team: bool, assignee_user_map: Any,
) -> dict[str, Any] | None:
    """주문 하나의 작업실 목록 줄 값을 만든다. 기본 큐에도 생산 중 칸에도 안 들면 None."""
    sd = _ensure_dict(o.structured_data)
    (
        stage_code, drawing_status, is_active_revision, is_post_drawing_receipt,
        as_open, as_search_hit, in_queue,
    ) = _row_queue_scope(o, sd, include_confirmed, as_search_clause)
    if not in_queue and o.id not in production_id_set:
        return None

    customer_name = (((sd.get('parties') or {}).get('customer') or {}).get('name')) or '-'
    manager_name = manager_label_from_parties(sd.get('parties')) or '-'
    drawing_files = list(sd.get('drawing_current_files', []) or [])
    # 전달 대기 도면(마법사 저장분): structured_data['drawing_wizard']['pending'] 길이.
    # 이미 로드된 sd 에서 계산(추가 쿼리 없음). 작업실 일괄 전송 UI의 행 배지/판별 소스.
    drawing_wizard = sd.get('drawing_wizard') or {}
    pending_count = len(drawing_wizard.get('pending') or {})
    has_saved_work = _drawing_wizard_has_saved_work(sd)
    history = list(sd.get('drawing_transfer_history', []) or [])
    last_event = history[-1] if history else {}
    assignee_text = _drawing_assignee_text(sd)
    role_assignees = resolve_order_role_assignees(sd, order=o, user_map=assignee_user_map)
    measurement_assignee_text = role_assignees.get('measurement_assignee') or '-'

    draw_assignee_ids = get_assignee_ids(o, 'DRAWING_DOMAIN')
    has_assignee = bool(draw_assignee_ids)
    bucket = _workbench_bucket({
        'drawing_status': drawing_status,
        'no_assignee': not has_assignee,
        'has_saved_work': has_saved_work,
    })
    user_id = current_user.id if current_user else None
    is_drawing_assignee = bool(user_id and user_id in draw_assignee_ids)
    is_sales_owner = is_order_related_to_user(o, current_user, scope='sales')
    include_for_mine = is_order_related_to_user(o, current_user, scope=mine_scope)
    can_sales = _can_modify_sales_domain(current_user, o, sd, False, None)
    # 판정 권한(순수 — 상태 미포함). 상세 라우트 can_confirm_receipt(상태 합성형)와 이름 분리.
    can_review_perm = bool(is_admin or (can_sales and not is_drawing_team))
    # 전달 권한 = 상세 라우트·서버와 같은 술어(관리자 · 지정 도면 담당, M14-a). 목록 카드와 상세 리본이
    # 같은 주문을 다르게 말하지 않게 막힘(gated)도 상세와 같은 판정으로 넘긴다(2d 리뷰).
    can_transfer_row = can_transfer_drawing(current_user, o) or can_upload_final_drawing(current_user, o)
    can_confirm_row = bool(can_sales and drawing_status == 'TRANSFERRED')
    transfer_round = drawing_round_info(sd).round  # 회차 — 수정요청 없는 추가 전달은 같은 회차
    # 미확인 = 영업 요청(반영 체크 전) + 생산팀이 보낸 공장 요청(반영 완료 · 반려 전). 공장 요청은 이력(history)이 아니라 drawing_fix 표에 있다.
    unchecked_requests = _unchecked_revision_request_count(history) + len(unhandled_requests(sd))
    gated_row = bool(drawing_status == 'RETURNED' and has_pending_unchecked_drawing_revision_requests(sd))
    my_todo = (
        (drawing_status in ('PENDING', 'RETURNED') and is_drawing_assignee)
        or (drawing_status == 'TRANSFERRED' and is_sales_owner)
    )

    latest_request_no, latest_request_note, latest_request_is_customer = _latest_request_info(history)
    order_change_pending = is_order_change_pending(sd)

    # 태블릿 전체화면 뷰어용 이미지 목록. 행당 OrderAttachment 조회는 최대 1회로 불변
    # (썸네일은 이 목록에서 파생).
    image_files = resolve_row_image_list(
        o.id, drawing_files, db, mobile_v2_active=mobile_v2_active
    )
    handover_fields = handover_badge_fields(o, sd, stage_code)  # 차례 리본과 생산 넘김 배지가 같은 값을 쓴다

    row = {
        **_row_summary_fields(
            o, sd, customer_name, manager_name, assignee_text, has_assignee, measurement_assignee_text,
        ),
        **_row_status_fields(
            o, stage_code, drawing_status, bucket, has_saved_work, drawing_files,
            transfer_round, pending_count, image_files, can_review_perm, latest_request_no,
        ),
        **_row_turn_fields(
            drawing_status, has_assignee, can_transfer_row, can_confirm_row, can_sales,
            len(drawing_files), transfer_round, gated_row,
            handover=handover_fields['handover_badge'],
        ),
        **_row_latest_fields(
            sd, last_event, transfer_round, history, latest_request_note, latest_request_is_customer,
        ),
        **_row_schedule_fields(o, sd, drawing_status),
        **handover_fields,
        'unread_count': unchecked_requests,
        'order_change_pending': order_change_pending,
        # 고객컨펌·생산 단계에서 새 도면 확정을 기다리는 주문 — 다음 단계가 멈춰 있어 맨 앞에 둔다.
        'post_drawing_receipt': is_post_drawing_receipt,
        'my_todo': my_todo,
        'include_for_mine': include_for_mine,
        'search_hay': _row_search_hay(
            o, customer_name, manager_name, assignee_text, last_event, order_change_pending,
        ),
    }
    _row_add_queue_extras(
        row, o, sd, as_open=as_open, as_search_hit=as_search_hit, is_active_revision=is_active_revision,
        is_drawing_assignee=is_drawing_assignee, is_sales_owner=is_sales_owner, in_queue=in_queue,
        in_production=o.id in production_id_set,
    )
    return row


def _row_add_queue_extras(
    row: dict[str, Any], o: Any, sd: dict[str, Any], *, as_open: bool, as_search_hit: bool,
    is_active_revision: bool, is_drawing_assignee: bool, is_sales_owner: bool, in_queue: bool,
    in_production: bool,
) -> None:
    """줄에 AS 회차 · 검색 적중 · 큐 소속 · 생산 중 칸 값을 덧붙인다(쿼리 0)."""
    if as_open:
        row.update(as_round_row_fields(
            sd, is_drawing_assignee=is_drawing_assignee, is_sales_owner=is_sales_owner) or {})
    elif as_search_hit and not is_active_revision:
        row.update(as_search_hit_row_fields())
    row['in_queue'] = in_queue
    if in_production:
        row.update(production_row_fields(o, sd))  # 요청 · 고치는 중 표시 · 다음 액션 · 대상 번호 · 단계(쿼리 0)
