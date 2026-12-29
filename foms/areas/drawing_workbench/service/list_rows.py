"""작업실 목록의 줄 하나를 만든다: 차례 · 상태 · 날짜 · 찾기 글."""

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
from foms.areas.drawing_base.service.turn import (
    build_drawing_turn,
    resolve_construction_date_display,
)
from foms.areas.drawing_confirm.service.customer_send import drawing_round_info, round_text
from foms.areas.drawing_as.service.drawing_views import needs_reception_first
from foms.areas.drawing_workbench.service.as_rows import as_round_row_fields, as_search_hit_row_fields
from foms.areas.drawing_workbench.service.display import pick_row_thumbnail_url, resolve_row_image_list
from foms.areas.drawing_workbench.service.handover_badge import handover_badge_fields
from foms.areas.drawing_workbench.service.list_filter import workbench_row_in_queue
from foms.areas.drawing_workbench.service.list_row_events import (
    latest_request_info,
    row_latest_fields,
    unchecked_revision_request_count,
)
from foms.areas.drawing_workbench.service.list_row_rights import RowRights, row_rights
from foms.areas.drawing_workbench.service.list_status import (
    construction_badge_level,
    drawing_next_action_tone,
    drawing_row_sla_level,
    drawing_row_status_label,
    drawing_wizard_has_saved_work,
    workbench_bucket,
)
from foms.areas.drawing_workbench.service.production import production_row_fields
from foms.services.erp_display import (
    _drawing_next_action_text,
    _ensure_dict,
    _erp_alerts,
    _erp_get_stage,
)
from foms.services.erp_policy import (
    STAGE_NAME_TO_CODE,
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
    turn = build_drawing_turn(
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
        # 막힌 전달 대신 지금 할 일(반영 체크) — 요청 탭을 열어 아직 체크하지 않은 수정 요청으로 데려간다.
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
        'next_action_tone': drawing_next_action_tone(drawing_status, has_assignee),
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
    construction_date = resolve_construction_date_display(o, sd)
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
    drawing_status = effective_drawing_status(sd, default='PENDING')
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
    in_queue = workbench_row_in_queue(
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
        'drawing_status_label': drawing_row_status_label(bucket, drawing_status),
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
    sla_level = drawing_row_sla_level(alerts.get('construction_days'), drawing_status)
    return {
        'sla_level': sla_level,
        'is_overdue': sla_level == '지연',
        'due_today': due_today,
        # 시공 D-day(영업일 기준, 미정=None) + D-3 이내 플래그(시공 임박순 정렬·KPI·필터 소스).
        'construction_days': alerts.get('construction_days'),
        'construction_d3': bool(alerts.get('construction_d3')),
        'construction_badge_level': construction_badge_level(alerts.get('construction_days')),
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


def build_workbench_rows(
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
    order_sds = [_ensure_dict(o.structured_data) for o in orders]
    assignee_user_map = load_assignee_user_map_batch(db, order_sds)
    rows = []
    for o in orders:
        row = _build_workbench_row(
            o,
            db=db,
            current_user=current_user,
            mine_scope=mine_scope,
            mobile_v2_active=mobile_v2_active,
            include_confirmed=include_confirmed,
            as_search_clause=as_search_clause,
            in_production=o.id in production_id_set,
            assignee_user_map=assignee_user_map,
        )
        if row is not None:
            rows.append(row)
    return rows


def _build_workbench_row(
    o: Any, *, db: Any, current_user: Any, mine_scope: Any, mobile_v2_active: bool,
    include_confirmed: bool, as_search_clause: Any, in_production: bool, assignee_user_map: Any,
) -> dict[str, Any] | None:
    """주문 하나의 작업실 목록 줄 값을 만든다. 기본 큐에도 생산 중 칸에도 안 들면 None."""
    sd = _ensure_dict(o.structured_data)
    (
        stage_code, drawing_status, is_active_revision, is_post_drawing_receipt,
        as_open, as_search_hit, in_queue,
    ) = _row_queue_scope(o, sd, include_confirmed, as_search_clause)
    if not in_queue and not in_production:
        return None

    pending_count = len((sd.get('drawing_wizard') or {}).get('pending') or {})  # 마법사에 저장만 하고 전달하지 않은 도면
    names = row_names(o, sd, assignee_user_map)
    history = list(sd.get('drawing_transfer_history', []) or [])
    last_event = history[-1] if history else {}
    rights = row_rights(o, sd, current_user, mine_scope, drawing_status)
    transfer_round = drawing_round_info(sd).round  # 수정 요청 없이 더 보낸 도면은 같은 회차로 센다
    request_no, request_note, request_is_customer = latest_request_info(history)
    order_change_pending = is_order_change_pending(sd)
    handover_fields = handover_badge_fields(o, sd, stage_code)  # 차례 리본과 생산 넘김 배지가 같은 값을 쓴다

    row = {
        **_row_summary_fields(o, sd, has_assignee=rights.has_assignee, **names),
        **drawing_fields(
            o, sd, rights, db=db, mobile_v2_active=mobile_v2_active, stage_code=stage_code, drawing_status=drawing_status,
            transfer_round=transfer_round, pending_count=pending_count, request_no=request_no, handover=handover_fields['handover_badge'],
        ),
        **row_latest_fields(sd, last_event, transfer_round, history, request_note, request_is_customer),
        **_row_schedule_fields(o, sd, drawing_status),
        **handover_fields,
        # 영업의 수정 요청은 이력에, 생산팀의 공장 요청은 따로 적힌다. 아직 처리하지 않은 것을 더한다.
        'unread_count': unchecked_revision_request_count(history) + len(unhandled_requests(sd)),
        'order_change_pending': order_change_pending,
        # 고객컨펌·생산 단계에서 새 도면 확정을 기다리는 주문 — 다음 단계가 멈춰 있어 맨 앞에 둔다.
        'post_drawing_receipt': is_post_drawing_receipt,
        'my_todo': rights.has_todo(drawing_status),
        'include_for_mine': rights.include_for_mine,
        'search_hay': _row_search_hay(
            o, names['customer_name'], names['manager_name'], names['assignee_text'], last_event, order_change_pending,
        ),
    }
    _row_add_queue_extras(
        row, o, sd, as_open=as_open, as_search_hit=as_search_hit, is_active_revision=is_active_revision,
        is_drawing_assignee=rights.is_drawing_assignee, is_sales_owner=rights.is_sales_owner, in_queue=in_queue,
        in_production=in_production,
    )
    return row


def row_names(o: Any, sd: Mapping[str, Any], assignee_user_map: Any) -> dict[str, str]:
    """줄에 보일 고객 · 영업 담당 · 도면 담당 · 실측 담당 이름."""
    customer_name = (((sd.get('parties') or {}).get('customer') or {}).get('name')) or '-'
    manager_name = manager_label_from_parties(sd.get('parties')) or '-'
    role_assignees = resolve_order_role_assignees(sd, order=o, user_map=assignee_user_map)
    return {
        'customer_name': customer_name,
        'manager_name': manager_name,
        'assignee_text': _drawing_assignee_text(sd),
        'measurement_assignee_text': role_assignees.get('measurement_assignee') or '-',
    }


def drawing_fields(
    o: Any, sd: Mapping[str, Any], rights: RowRights, *, db: Any, mobile_v2_active: bool, stage_code: str,
    drawing_status: str, transfer_round: Any, pending_count: int, request_no: int | None, handover: str,
) -> dict[str, Any]:
    """줄의 도면 상태 · 파일 · 차례 · 단추 칸 값을 만든다."""
    drawing_files = list(sd.get('drawing_current_files', []) or [])
    has_saved_work = drawing_wizard_has_saved_work(sd)
    bucket = workbench_bucket({
        'drawing_status': drawing_status,
        'no_assignee': not rights.has_assignee,
        'has_saved_work': has_saved_work,
    })
    # 반영 체크를 마치지 않은 수정 요청이 있으면 전달이 막힌다. 상세 화면과 같은 판정이다.
    gated = bool(drawing_status == 'RETURNED' and has_pending_unchecked_drawing_revision_requests(sd))
    images = resolve_row_image_list(o.id, drawing_files, db, mobile_v2_active=mobile_v2_active)
    return {
        **_row_status_fields(
            o, stage_code, drawing_status, bucket, has_saved_work, drawing_files,
            transfer_round, pending_count, images, rights.can_review, request_no,
        ),
        **_row_turn_fields(
            drawing_status, rights.has_assignee, rights.can_transfer, rights.can_confirm, rights.can_sales,
            len(drawing_files), transfer_round, gated, handover=handover,
        ),
    }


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
        row.update(as_search_hit_row_fields(not needs_reception_first(o, sd)))
    row['in_queue'] = in_queue
    if in_production:
        row.update(production_row_fields(o, sd))  # 요청 · 고치는 중 표시 · 다음 액션 · 대상 번호 · 단계(쿼리 0)
