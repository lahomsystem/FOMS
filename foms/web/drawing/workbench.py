"""ERP 도면 작업실 (ERP-SLIM-5; canonical, SFC-B11B). /erp/drawing-workbench."""
import re
import time
from typing import Any, Mapping

from flask import Blueprint, make_response, render_template, request, url_for, redirect, flash, g
from sqlalchemy import and_

from db import get_db
from models import Order, User, OrderAttachment
from foms.web.auth import login_required
from foms.services.auth.freelancer_lists import is_list_freelancer
from foms.services.common.erp_mine_filter import erp_mine_only_from_request
from foms.services.common.partner_order_filter import partner_filter_value, partner_order_clause
from foms.services.datetime_kst import format_datetime_kst, parse_datetime_utc
from foms.services.drawing.sales_side_rights import is_sales_side
from foms.services.erp_permissions import (
    build_mine_sql_filter,
    mine_membership_clause,
    can_edit_erp,
    is_order_related_to_user,
    resolve_mine_scope_for_user,
)
from foms.services.erp_quest_display import load_assignee_user_map_batch, resolve_order_role_assignees
from foms.services.erp_policy import (
    STAGE_NAME_TO_CODE,
    can_transfer_drawing,
    get_assignee_ids,
    has_pending_unchecked_drawing_revision_requests,
    is_drawing_workbench_participant,
)
from foms.services.erp_display import (
    _ensure_dict,
    _erp_get_stage,
    _erp_alerts,
    _can_modify_sales_domain,
    _drawing_status_label,
    _drawing_next_action_text,
    _normalize_date_to_yyyymmdd,
)
from foms.services.erp_product_items import build_product_items_for_order
from foms.services.orders.confirm_drawing_gate import effective_drawing_status
from foms.web.drawing.workbench_handover_badge import handover_badge_fields
from foms.web.drawing.workbench_board import board_b4_for_request, remake_card_view
from foms.services.orders.final_pen_guard import mark_older_than_pen
from foms.services.orders.drawing_customer_send import drawing_round_info, round_text
from foms.services.orders.drawing_customer_send_view import build_customer_send_view
from foms.services.orders.drawing_remove_one import can_remove_drawing_before_confirm
from foms.services.orders.order_mutation_policy import POLICY_REGISTRY, evaluate_policy
from foms.services.orders.drawing_confirm_partial import active_items
from foms.services.orders.drawing_confirm_partial_view import build_confirm_result_view, build_ok_scope
from foms.services.orders.drawing_key_safety import is_own_order_key
from foms.services.orders.drawing_fix import unhandled_requests
from foms.services.orders.drawing_fix_transfer import can_send_drawing, can_upload_final_drawing
from foms.services.orders.drawing_transfer import is_drawing_hotfix_stage, sends_only_other_sheets
from foms.services.orders.drawing_factory_view import pending_split_text, workbench_factory_view
from foms.services.drawing.tablet_pc_same import applies as drawing_tablet_pc_same
from foms.services.orders.erp_policy_permissions import can_set_sheet_factory
from foms.services.orders.state_axes import erp_row_is_on_hold, read_main_stage
from foms.services.partners.schedule_request import pending_request, request_text
from foms.services.orders.drawing_revision_files import revision_reference_display_rows
from foms.services.files.list_thumb import list_thumb_url
from foms.services.orders.drawing_revision_source import (
    is_customer_request,
    request_rounds,
    revision_source_tag,
    staff_request_tag,
)
from foms.services.notifications.drawing_order_change import (
    _change_parts,
    drawing_work_started,
    humanize_order_change_changes,
    is_order_change_pending,
    join_changes_text,
    summarize_changes,
)
from foms.services.common.dashboard_cache import (
    KEY_VERSION,
    TTL_PANEL_ROWS,
    build_dashboard_cache_key,
    get_or_compute_dashboard_slice,
)
from foms.services.drawing_workbench_as_rows import (
    as_round_row_fields,
    as_search_hit_row_fields,
    build_as_drawing_detail,
    build_as_media,
)
from foms.services.erp_dashboard_search import search_query_tokens, visible_order_search_clause
from foms.services.orders.as_drawing import current_round as current_as_round
from foms.services.orders.as_drawing_views import needs_reception_first
from foms.services.orders.as_drawing import AS_DRAWING_STAGES, is_as_drawing_stage
from foms.services.drawing_workbench_read_model import (
    fetch_drawing_seed_order_ids,
    fetch_production_tab_order_ids,
    hydrate_with_production_count,
    count_confirmed_drawing_orders,
    is_unassigned_for,
    with_unassigned,
)
from foms.services.drawing_workbench_production import (
    PRODUCTION_TAB_STATUS,
    attach_progress_lines,
    fix_progress_view,
    production_row_fields,
    production_sort_key,
)
from foms.services.datetime_kst import get_today_kst
from foms.services.drawing_fix_requests_view import factory_requests_view, mark_focus
from foms.services.production.drawing_item_link import item_link_view
from foms.services.production.home_access import can_view_production_home
from foms.services.common.erp_shell_http import apply_erp_shell_fragment_headers, wants_erp_shell_tab_body
from foms.services.common.ept_b7_profile import apply_ept_b7_render_headers, record_phase
from foms.services.request_utils import get_search_query_arg
from foms.services.drawing_workbench_display import (
    build_stray_drawing_files,
    pick_row_thumbnail_url,
    resolve_row_image_list,
)
from foms.services.feature_flags import is_mobile_v2_shell, resolve_shell_variant_cached
from foms.services.orders.manager_names import manager_label_from_parties

erp_drawing_workbench_bp = Blueprint('erp_drawing_workbench', __name__, url_prefix='/erp')

_DRAWING_IMAGE_EXTENSIONS = ('.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp', '.svg', '.heic', '.heif')


def _is_drawing_image(filename: str) -> bool:
    """Return True when a drawing filename can be previewed as an image."""
    return (filename or '').lower().endswith(_DRAWING_IMAGE_EXTENSIONS)


def _drawing_file_key(file_obj: Any, index: int) -> str:
    """Resolve a stable drawing file key for URL/query selection."""
    if isinstance(file_obj, Mapping):
        return str(file_obj.get('key') or f'drawing-{index + 1}')
    return f'drawing-{index + 1}'


def _resolve_construction_date_display(order: Any, sd: dict[str, Any]) -> str:
    """Return normalized construction date text for workbench list rows."""
    raw = (((sd.get('schedule') or {}).get('construction') or {}).get('date'))
    if raw:
        if isinstance(raw, str):
            parts = [part.strip() for part in raw.split(',') if part.strip()]
            normalized = [_normalize_date_to_yyyymmdd(part) for part in parts]
            dates = [value for value in normalized if value]
            if dates:
                return ', '.join(dates)
        else:
            single = _normalize_date_to_yyyymmdd(raw)
            if single:
                return single
    fallback = _normalize_date_to_yyyymmdd(getattr(order, 'erp_construction_date', None))
    return fallback or ''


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


def _history_event_at_raw(event: Mapping[str, Any]) -> str:
    """Return the raw instant-ish timestamp from drawing history."""
    return str(event.get('transferred_at') or event.get('at') or event.get('updated_at') or '').strip()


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


def _drawing_next_action_tone(drawing_status: str, has_assignee: bool) -> str:
    """다음 액션 턴 주체 톤(목록 셀 강조용).

    Args:
        drawing_status: 도면 상태 코드.
        has_assignee: 도면 담당자 지정 여부.

    Returns:
        ``'assign'``(담당 미지정) / ``'mine'``(도면팀 차례) / ``'other'``(상대 차례).
    """
    if not has_assignee:
        return 'assign'
    return 'mine' if (drawing_status or 'PENDING').upper() in ('PENDING', 'RETURNED') else 'other'


# 파이프라인 bar 의 열린 큐 네 칸. '전체' = 이 네 칸의 합(누적 완료는 따로 뗀 칸).
WORKBENCH_OPEN_BUCKETS = ('WAITING', 'IN_PROGRESS', 'RETURNED', 'TRANSFERRED')

# 휴대폰 칩 '최종 도면 기다림'(?status=HANDOVER_WAIT) — 고객컨펌 뒤 도면팀이 최종 도면을 올리는 중인 줄.
# 판정은 줄의 handover_badge('waiting') 하나라 PC 판 배지와 같다(화면 == 서버).
HANDOVER_WAIT_STATUS = 'HANDOVER_WAIT'

_WORKBENCH_BUCKET_LABELS = {'WAITING': '대기중', 'IN_PROGRESS': '작업중'}


def _drawing_wizard_has_saved_work(sd: Mapping[str, Any]) -> bool:
    """도면 마법사에 저장된 작업이 있는가(담당 지정 없이 그리기만 시작한 주문 판별).

    Args:
        sd: 주문 structured_data.

    Returns:
        ``drawing_wizard.pending``(전달 대기 시트)이 비어 있지 않거나, ``drawing_wizard.sheets``
        중 객체(``objects``)가 하나라도 있는 시트가 있으면 ``True``. 빈 캔버스만 저장된 경우는
        작업으로 보지 않는다.
    """
    wizard = sd.get('drawing_wizard') if isinstance(sd, Mapping) else None
    if not isinstance(wizard, Mapping):
        return False
    if wizard.get('pending'):
        return True
    sheets = wizard.get('sheets')
    if not isinstance(sheets, list):
        return False
    return any(isinstance(sheet, Mapping) and sheet.get('objects') for sheet in sheets)


def _workbench_bucket(row: Mapping[str, Any]) -> str:
    """작업실 행의 파이프라인 칸 — 타일 숫자·상태 필터·행 상태 라벨이 함께 쓰는 단일 판정.

    - ``RETURNED``(수정요청) / ``TRANSFERRED``(확정대기) / ``CONFIRMED``(누적 완료)는 그대로.
    - ``PENDING``·레거시 ``IN_PROGRESS`` 는 도면 담당 지정 **또는** 마법사 저장 작업이 있으면
      ``IN_PROGRESS``(작업중), 둘 다 없으면 ``WAITING``(대기중).
    - 그 밖의 모르는 상태값은 ``WAITING`` — 열린 큐 네 칸의 합이 항상 '전체'와 같게 한다.

    Args:
        row: ``drawing_status``·``no_assignee``·``has_saved_work`` 를 가진 행 dict.

    Returns:
        ``WAITING`` / ``IN_PROGRESS`` / ``RETURNED`` / ``TRANSFERRED`` / ``CONFIRMED`` 중 하나.
    """
    status = str(row.get('drawing_status') or '').strip().upper()
    if status in ('RETURNED', 'TRANSFERRED', 'CONFIRMED'):
        return status
    if status in ('PENDING', 'IN_PROGRESS') and (
        not row.get('no_assignee') or row.get('has_saved_work')
    ):
        return 'IN_PROGRESS'
    return 'WAITING'


def _drawing_row_status_label(bucket: str, drawing_status: str) -> str:
    """목록 행 상태 라벨: 파이프라인 칸(``_workbench_bucket``)과 같은 말을 한다.

    ``_drawing_status_label`` 은 다른 소비처(상세·퀘스트) 계약이라 무변경으로 두고,
    작업실 행 레벨에서만 오버라이드한다.

    Args:
        bucket: ``_workbench_bucket`` 결과.
        drawing_status: 도면 상태 코드(열린 두 칸 밖의 라벨 폴백용).

    Returns:
        표시용 상태 라벨.
    """
    if bucket in _WORKBENCH_BUCKET_LABELS:
        return _WORKBENCH_BUCKET_LABELS[bucket]
    return _drawing_status_label(drawing_status)


def _drawing_row_sla_level(construction_days: Any, drawing_status: str) -> str:
    """도면작업실 전용 SLA: 시공일 대비 미전달 여부로 재정의.

    스테이지 진입 48h 기준(``_erp_alerts.drawing_overdue``)은 도면 지연 신호로
    쓸모가 없어 행 레벨에서만 시공일 기준으로 대체한다(전역 alerts 는 무변경).

    Args:
        construction_days: 시공일까지 영업일수(경과 시 음수, 미정이면 None).
        drawing_status: 도면 상태 코드.

    Returns:
        ``'지연'`` / ``'임박'`` / ``'정상'``.
    """
    if construction_days is None:
        return '정상'
    # 레거시 데이터의 'IN_PROGRESS' 리터럴도 미전달 작업분이므로 판정 대상에 포함.
    if (drawing_status or '').upper() not in ('PENDING', 'RETURNED', 'IN_PROGRESS'):
        return '정상'
    if construction_days < 0:
        return '지연'
    if construction_days <= 3:
        return '임박'
    return '정상'


def _construction_badge_level(construction_days: Any) -> str:
    """시공일 뱃지 색상 레벨(임박도 3단 + 무일정).

    SLA 뱃지(``_drawing_row_sla_level``)와 달리 도면 상태를 보지 않는 순수 일정 축이다
    (전달 완료분도 시공일이 코앞이면 시각적으로 구분돼야 한다).

    Args:
        construction_days: 시공일까지 영업일수(경과 시 음수, 미정이면 None).

    Returns:
        ``'none'``(미정) / ``'danger'``(D-2 이내·경과) / ``'warn'``(D-4 이내) / ``'info'``.
    """
    if construction_days is None:
        return 'none'
    if construction_days <= 2:
        return 'danger'
    if construction_days <= 4:
        return 'warn'
    return 'info'


def _build_drawing_turn(
    drawing_status: str,
    has_assignee: bool,
    can_transfer: bool,
    can_confirm_receipt: bool,
    file_count: int,
    transfer_round: int,
    gated: bool = False,
    handover: str = '',
) -> dict[str, str]:
    """Build order-level turn ribbon copy for the mobile handoff UI.

    ``handover`` = 생산 넘김 배지 값(``handover_badge_fields`` 의 ``'waiting'``/``'ready'``). 영업이 고객컨펌을 마쳐
    CONFIRMED 가 돼도 단계가 아직 고객컨펌이라 도면팀이 최종 도면을 올리고 생산으로 넘길 차례다 — '완료'가 아니다.
    생산으로 넘어간 뒤(배지가 없을 때)에만 '완료'. 도면팀(전달 권한자)이 보면 내 차례(mine) 톤.

    ``gated`` = 반영 체크가 남아 수정본 전달이 막힌 상태(``transfer_gated_by_revision_checklist``).
    그때는 전달 권한이 있어도 지금 누를 수 있는 일이 아니므로 '내 차례' 색을 쓰지 않는다(원장 M14-b).
    라벨은 보는 사람 기준이다 — 전달 권한자에게는 할 일("수정요청 반영 체크 필요"), 그 밖의 사람(영업 등)
    에게는 움직일 주체("도면팀 반영 체크 대기"). 목록 카드와 상세 리본이 이 함수 하나를 함께 쓴다.
    """
    status = (drawing_status or 'PENDING').upper()
    if gated:
        return {
            'label': '수정요청 반영 체크 필요' if can_transfer else '도면팀 반영 체크 대기',
            'sub': (f'도면팀 {transfer_round}차 전달' if transfer_round else '도면 전달 대기') + f' · 도면 {file_count}장',
            'tone': 'other',
        }
    if status == 'TRANSFERRED':
        label = '영업 확인 차례'
    elif status == 'RETURNED':
        label = '도면팀 수정 차례'
    elif status == 'CONFIRMED' and handover == 'waiting':
        label = '도면팀 최종 도면 차례'
    elif status == 'CONFIRMED' and handover == 'ready':
        label = '도면팀 생산 넘김 차례'
    elif status == 'CONFIRMED':
        label = '완료'
    else:
        label = '도면팀 작업 차례' if has_assignee else '도면 담당 지정 필요'
    awaiting_handover = status == 'CONFIRMED' and handover in ('waiting', 'ready')
    is_mine = (
        (status == 'TRANSFERRED' and can_confirm_receipt)
        or (status in ('PENDING', 'IN_PROGRESS', 'RETURNED') and can_transfer)
        or (awaiting_handover and can_transfer)
    )
    if status == 'CONFIRMED' and not awaiting_handover:
        tone = 'done'
    else:
        tone = 'mine' if is_mine else 'other'
    round_text = f'도면팀 {transfer_round}차 전달' if transfer_round else '도면 전달 대기'
    return {
        'label': label,
        'sub': f'{round_text} · 도면 {file_count}장',
        'tone': tone,
    }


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


def _workbench_row_in_queue(
    as_open: bool,
    as_search_hit: bool,
    is_confirmed: bool,
    include_confirmed: bool,
    is_drawing_stage: bool,
    is_active_revision: bool,
    is_post_drawing_receipt: bool,
    is_handover: bool = False,
) -> bool:
    """주문이 도면 작업실 기본 큐에 드는지 가른다.

    ``is_handover`` = 생산 넘김 배지가 붙는 주문(고객컨펌 + 도면 확정 + 협력사 아님). 도면팀이 최종 도면을 올리고
    생산으로 넘길 일이 남았으므로 컨펌 포함이 아니어도 기본 큐에 둔다(배지와 같은 판정 함수 ``handover_badge_fields``).
    """
    # 수령확정 주문은 도면 단계에 남아 있어도(전달·수령확정은 stage 를 안 바꾼다) 기본 목록에서
    # 뺀다 — '전체' 타일(열린 큐 합)과 '전체' 목록 건수가 같은 모집단을 보게 한다.
    # 컨펌 포함(토글·완료 칸·검색)일 때만 단계와 무관하게 넣는다.
    # '생산 중' 칸 모집단 주문은 기본 큐 밖이어도 줄을 만든다(in_queue=False — 다른 칸 숫자 · 목록에는 안 셈).
    in_queue = True
    if as_open or as_search_hit:
        pass
    elif is_confirmed:
        if not include_confirmed and not is_handover:
            in_queue = False
    elif not (is_drawing_stage or is_active_revision or is_post_drawing_receipt):
        in_queue = False
    return in_queue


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
            except Exception:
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
    # 최근 이벤트 note 는 write-time 고정본이라 2026-07-16 이전 엔트리에 raw JSON 이 박제돼 있다.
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
    # 협력사(라운즈 등) 주문은 우리 시공일 전엔 보낸 희망 시공일을 보인다(사용자 11-05). sd 는 이미 읽었다.
    _req = None if construction_date else pending_request(sd, o.erp_stage_code or '')
    construction_requested = request_text(_req)
    # 날짜 없는 희망(예: '시공일 미정')은 회색, 날짜 있으면 파란색(사용자 11-05).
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
        'is_on_hold': erp_row_is_on_hold(o, stage_code),  # 상태 배지 옆 '보류' 표(사장님 답 2026-11-29, 쿼리 0)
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


@erp_drawing_workbench_bp.route('/drawing-workbench')
@login_required
def erp_drawing_workbench_dashboard():
    """도면 작업실 대시보드: 도면 단계 협업 전용 화면(목록형)"""
    db = get_db()
    current_user = getattr(g, 'current_user', None)
    q_raw = get_search_query_arg('q', 'search')
    q = q_raw.lower()
    status_filter = (request.args.get('status') or '').strip().upper()
    # ERP 공통: mine은 URL 쿼리 + erp_mine_only 쿠키 SSOT (foms.services.common.erp_mine_filter)
    mine_only = erp_mine_only_from_request(request)
    partner_org = partner_filter_value(request)
    unread_only = (request.args.get('unread') or '').strip() == '1'
    due_today_only = (request.args.get('due_today') or '').strip() == '1'
    # 프로세스 맵 '지연' 타일 전용 필터(due_today 와 별개 축 — 시공일 경과 미전달).
    overdue_only = (request.args.get('overdue') or '').strip() == '1'
    # 태블릿 도면 작업실 필터(추가, 부재 시 무영향): D-3 이내(시공 임박)만 / 전달 대기(마법사 저장분)만.
    dday3_only = (request.args.get('dday3') or '').strip() == '1'
    pending_only = (request.args.get('pending') or '').strip() == '1'
    # 컨펌 포함 토글: 기본 목록은 노이즈 방지로 컨펌(수령확정) 주문 제외. =1 일 때만 추가.
    include_confirmed = (request.args.get('include_confirmed') or '').strip() == '1'
    # '완료' 필터를 고르면 모집단에도 컨펌 주문이 있어야 한다. 이 결합이 없으면 파이프라인
    # '완료' 타일·모바일 필터 서랍이 status 만 붙여 보내 seed 밖을 거르게 되고 항상 0건이 된다
    # (수령확정 직후 주문이 도면 작업실에서 통째로 사라지는 증상의 정체).
    if status_filter == 'CONFIRMED':
        include_confirmed = True
    # 검색어를 넣으면 수령확정 건도 찾는다. 검색은 모집단 **안에서만** 돈다
    # (아래 행 필터 `q in (r['search_hay'])`). 수령확정 주문은 기본 모집단 밖이라
    # 고객 이름을 정확히 쳐도 결과가 0 이었다 — 2026-09-15 주문 5177(임인경):
    # 전날 수령확정을 한 뒤 `?q=임인경` 으로 찾을 수 없었고, `include_confirmed=1` 을
    # 손으로 붙이면 나왔다. 위 status 결합과 같은 축이다: 노이즈를 줄이려는 기본값이
    # 사용자가 명시한 조회 의도(검색어)보다 앞서면 안 된다.
    if q:
        include_confirmed = True
    assignee_filter_raw = (request.args.get('assignee') or '').strip()
    assignee_filter = assignee_filter_raw.lower()
    sort_by = (request.args.get('sort') or '').strip().lower()
    page = max(1, request.args.get('page', type=int) or 1)
    per_page = 25
    mine_scope = resolve_mine_scope_for_user(current_user)
    mobile_v2_active = is_mobile_v2_shell(
        resolve_shell_variant_cached(current_user.id if current_user else None)
    )
    # '생산 중' 칸(설계서 2026-11-25 §2-1, D3) — 생산 단계 + 시공일이 오늘이거나 남은 시공 대기. 다른 칸 · 기본 목록은 그대로.
    production_tab = status_filter == PRODUCTION_TAB_STATUS
    _today = get_today_kst().isoformat()

    orders_query = (
        db.query(Order)
        .filter(Order.active_filter(), Order.is_erp_order.is_(True), partner_order_clause(partner_org))
    )
    if mine_only:
        mine_clause = with_unassigned(
            current_user, mine_membership_clause(build_mine_sql_filter(current_user, scope=mine_scope)))
        orders_query = (
            orders_query.filter(mine_clause)
            if mine_clause is not None
            else orders_query.filter(Order.id == -1)
        )

    # seed 는 도면 모집단(단계 ∪ RETURNED [∪ CONFIRMED])으로 SQL 선스코프한 뒤 cap 을
    # 적용한다. 슬라이스명이 workbench_queue_ids 인 이유: 과거 workbench_seed_ids 블롭은
    # '최신 250건'이라 의미가 다르다 — 이름을 유지하면 배포 직후 TTL 동안 옛 id 묶음이
    # 그대로 서빙돼 누락이 이어진다.
    _seed_fp = {
        "v": KEY_VERSION,
        "uid": current_user.id if current_user else None,
        "role": getattr(current_user, "role", None) if current_user else None,
        "team": getattr(current_user, "team", None) if current_user else None,
        "mine": bool(mine_only),
        "partner_org": partner_org,
        "confirmed": bool(include_confirmed),
    }
    # 켜진 프리랜서는 "내 것"이 연결 표라(FCOMM-01 §6.1) 표시를 하나 더 넣는다 — 같은 계정이 프리랜서로 지정된
    # 직후 TTL 동안 직원 범위로 센 '누적 완료' 숫자를 받지 않게. 다른 사용자의 키는 그대로다.
    if is_list_freelancer(current_user):
        _seed_fp["freelancer"] = True
    # 완료 주문 AS 도면(설계서 2026-11-11-as-drawing-after-completion §6.1): 검색어가 있으면 시공이 끝난
    # 주문도 SQL 로 찾는다(검색어 술어로 좁힌 뒤라 완료 주문 전체를 불러오지 않는다). 키에 검색어를 넣는다.
    _as_tokens = search_query_tokens(q_raw) if q else []
    as_search_clause = (
        and_(*[visible_order_search_clause(tok) for tok in _as_tokens]) if _as_tokens else None
    )
    if as_search_clause is not None:
        _seed_fp["q"] = q
    _seed_key = build_dashboard_cache_key("drawing", "workbench_queue_ids", _seed_fp)
    # EPT-B7 구간(원장 P3-2): 이 화면은 서버 시간 헤더가 없어 어느 몫이 큰지 갈라 볼 수 없었다.
    # 블록을 다시 들여쓰지 않으려고 phase() 대신 시각을 찍어 record_phase 로 넘긴다.
    _t_phase = time.perf_counter()
    _seed_blob = get_or_compute_dashboard_slice(
        _seed_key,
        TTL_PANEL_ROWS,
        lambda: {
            "order_ids": fetch_drawing_seed_order_ids(
                orders_query, include_confirmed=include_confirmed, as_search_clause=as_search_clause
            ),
            # '완료' 타일 숫자는 모집단(컨펌 제외)과 무관한 전체 큐 기준이라 따로 센다.
            # seed 와 같은 캐시 슬라이스에 담아 요청당 추가 쿼리가 생기지 않게 한다.
            "confirmed_count": count_confirmed_drawing_orders(orders_query),
        },
        page="drawing",
        slice_name="workbench_queue_ids",
    )
    order_ids = [int(x) for x in (_seed_blob.get("order_ids") or [])]
    # '생산 중' 칸: 모집단 SQL 두 번(요청 · 고치는 중 전부 + 나머지 시공일 순 1,000건) — 하이드레이트는 기본 큐와 한 번에
    # (프로세스 맵 다른 칸 숫자는 기본 큐 줄로 그대로 센다). 다른 칸 · 기본 목록은 이 길을 타지 않는다(쿼리 0 증가).
    # 캐시에 두지 않는다 — 생산 · 시공 단계 쓰기는 도면 캐시 갈래를 지우지 않아 5분까지 낡는다(D3 검토 4).
    _production_blob = fetch_production_tab_order_ids(orders_query, today=_today) if production_tab else {}
    production_ids = [int(x) for x in (_production_blob.get("order_ids") or [])]
    production_id_set = set(production_ids)
    record_phase("seed", (time.perf_counter() - _t_phase) * 1000)
    _t_phase = time.perf_counter()
    # '생산 중' 칸 숫자는 하이드레이트 문장의 스칼라 하위 질의로 — 요청마다 새 값(캐시 밖), 쿼리 수 그대로.
    orders, production_count = hydrate_with_production_count(
        orders_query, list(dict.fromkeys(order_ids + production_ids)), today=_today)

    # 검색 카드 딥링크(?focus_order=)는 seed 캡·필터와 무관하게 해당 주문이 착지해야 한다.
    # orders/construction/measurement 대시보드와 동일한 deep-link SSOT.
    focus_order_id = request.args.get('focus_order', type=int)
    if focus_order_id and focus_order_id not in {o.id for o in orders}:
        focus_order = (
            db.query(Order)
            .filter(Order.id == focus_order_id, Order.active_filter(), Order.is_erp_order.is_(True),
                    partner_order_clause(partner_org))
            .first()
        )
        if focus_order is not None and (
            not mine_only
            or is_order_related_to_user(focus_order, current_user, scope=mine_scope)
        ):
            orders = [focus_order] + orders
    record_phase("hydrate", (time.perf_counter() - _t_phase) * 1000)
    _t_phase = time.perf_counter()

    rows = _build_workbench_rows(
        orders,
        db=db,
        current_user=current_user,
        mine_scope=mine_scope,
        mobile_v2_active=mobile_v2_active,
        include_confirmed=include_confirmed,
        as_search_clause=as_search_clause,
        production_id_set=production_id_set,
    )
    record_phase("rows", (time.perf_counter() - _t_phase) * 1000)
    _t_phase = time.perf_counter()

    stats = _workbench_stats(rows, _seed_blob, production_count)
    # PC 첫 화면 새 판(스위치 drawing_board_b4) — 25건 자르기 전 줄 전부 + '생산 넘어감' 줄 SQL 한 번. 꺼져 있으면 None.
    board_b4 = board_b4_for_request(request, current_user, rows, orders, production_count=production_count,
                                    orders_query=orders_query)

    rows = _filter_workbench_rows(
        rows,
        focus_order_id=focus_order_id,
        mine_only=mine_only,
        unread_only=unread_only,
        due_today_only=due_today_only,
        overdue_only=overdue_only,
        dday3_only=dday3_only,
        pending_only=pending_only,
        assignee_filter=assignee_filter,
        q=q,
        production_tab=production_tab,
        status_filter=status_filter,
    )
    _sort_workbench_rows(rows, sort_by, production_tab)

    total_count = len(rows)
    total_pages = max(1, (total_count + per_page - 1) // per_page) if per_page > 0 else 1
    page = min(page, total_pages)
    start_idx = (page - 1) * per_page
    rows = rows[start_idx:start_idx + per_page]
    if production_tab:
        # 한 쪽 줄의 공장 진행 요약 — 생산 단계 주문의 파트 표시를 한 번에(쿼리 1, N+1 없음).
        attach_progress_lines(db, rows, {int(o.id): _ensure_dict(o.structured_data) for o in orders})

    template_name = (
        'drawing/partials/workbench_dashboard_fragment.html'
        if wants_erp_shell_tab_body(request)
        else 'drawing/workbench_dashboard.html'
    )
    record_phase("filter_sort", (time.perf_counter() - _t_phase) * 1000)
    # render_template 인자로 바로 부르면 그 시간이 렌더 구간에 섞인다(인자 선평가) — 먼저 계산.
    _can_edit_erp = can_edit_erp(current_user)
    _t0 = time.perf_counter()
    response = make_response(
        render_template(
            template_name,
            rows=rows,
            stats=stats,
            pagination={'page': page, 'per_page': per_page, 'total_count': total_count, 'total_pages': total_pages, 'has_prev': page > 1, 'has_next': page < total_pages},
            sort_by=request.args.get('sort') or '',
            filters={'q': q_raw, 'status': status_filter, 'mine': '1' if mine_only else '', 'unread': '1' if unread_only else '', 'due_today': '1' if due_today_only else '', 'overdue': '1' if overdue_only else '', 'assignee': assignee_filter_raw, 'dday3': '1' if dday3_only else '', 'pending': '1' if pending_only else '', 'include_confirmed': '1' if include_confirmed else ''},
            can_edit_erp=_can_edit_erp,
            erp_mine_only=mine_only,
            # '생산 중' 칸(설계서 2026-11-25 §2-1) — 줄 값 · 상한 안내("더 있는 N건은 안 보여요.")
            production_tab=production_tab,
            production_hidden=int(_production_blob.get('hidden') or 0),
            board_b4=board_b4,
            dw_pc_same=drawing_tablet_pc_same(current_user),  # 도면팀 · 관리자 태블릿 = PC 화면(§12)
        )
    )
    apply_ept_b7_render_headers(
        response,
        route_id="erp_drawing_workbench_dashboard",
        render_ms=(time.perf_counter() - _t0) * 1000,
    )
    apply_erp_shell_fragment_headers(response, request)
    return response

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
    include_for_mine = is_order_related_to_user(o, current_user, scope=mine_scope) or is_unassigned_for(current_user, sd, draw_assignee_ids)
    can_sales = _can_modify_sales_domain(current_user, o, sd, False, None)
    # 판정 권한(순수 — 상태 미포함). 상세 라우트 can_confirm_receipt(상태 합성형)와 이름 분리.
    can_review_perm = bool(is_admin or (can_sales and not is_drawing_team))
    # 전달 권한 = 상세 라우트·서버와 같은 술어(관리자 · 지정 도면 담당, M14-a). 목록 카드와 상세 리본이
    # 같은 주문을 다르게 말하지 않게 막힘(gated)도 상세와 같은 판정으로 넘긴다(2d 리뷰).
    can_transfer_row = can_transfer_drawing(current_user, o) or can_upload_final_drawing(current_user, o)
    can_confirm_row = bool(can_sales and drawing_status == 'TRANSFERRED')
    transfer_round = drawing_round_info(sd).round  # 회차(Q2) — 수정요청 없는 추가 전달은 같은 회차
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
        row.update(as_search_hit_row_fields(not needs_reception_first(o, sd)))
    row['in_queue'] = in_queue
    if in_production:
        row.update(production_row_fields(o, sd))  # 요청 · 고치는 중 표시 · 다음 액션 · 대상 번호 · 단계(쿼리 0)


def _workbench_stats(rows: list[dict[str, Any]], _seed_blob: Mapping[str, Any], production_count: int) -> dict[str, int]:
    """프로세스 맵 칸별 숫자를 센다."""
    # 프로세스 맵 카운트는 목록 필터와 무관하게 전체 큐 기준(파이프라인 bar SSOT).
    # '전체' = 열린 큐 네 칸(대기중·작업중·수정요청·확정대기)의 합. 칸은 _workbench_bucket
    # 하나로 가르므로 네 칸 합이 늘 '전체'와 같다. 수령확정(CONFIRMED) 행은 컨펌 포함 모드
    # (토글·완료 칸·검색)에서만 rows 에 들어오므로 '전체'·보조 칸(지연·미확인·D-3·전달 대기)
    # 에서 빼야 모드에 따라 숫자가 흔들리지 않는다.
    stats = {'total': 0, 'WAITING': 0, 'IN_PROGRESS': 0, 'RETURNED': 0, 'TRANSFERRED': 0, 'CONFIRMED': 0, 'overdue': 0, 'unread': 0, 'd3': 0, 'pending_transfer': 0, HANDOVER_WAIT_STATUS: 0}
    for r in rows:
        if not r.get('in_queue', True):
            continue  # '생산 중' 칸만의 줄은 기본 큐 칸 숫자에 안 센다
        bucket = r.get('bucket') or _workbench_bucket(r)
        is_open = bucket in WORKBENCH_OPEN_BUCKETS
        if not is_open and not r.get('handover_badge'):
            continue
        # 생산 넘김 배지 줄(확정 · 고객컨펌)은 기본 목록에 들므로 '전체'에도 센다(타일과 목록 건수가 같은 모집단).
        stats['total'] += 1
        if r.get('handover_badge') == 'waiting':
            stats[HANDOVER_WAIT_STATUS] += 1
        if is_open:
            stats[bucket] += 1
        if r.get('is_overdue'):
            stats['overdue'] += 1
        if r.get('unread_count', 0) > 0:
            stats['unread'] += 1
        # 태블릿 KPI 타일 SSOT(전체 큐 기준, 목록 필터와 무관): D-3 이내 / 전달 대기(마법사 저장분).
        if r.get('construction_d3'):
            stats['d3'] += 1
        if int(r.get('pending_count') or 0) > 0:
            stats['pending_transfer'] += 1

    # '누적 완료' 칸은 열린 큐와 따로 뗀 칸이다. 단계와 무관한 전체 컨펌 수를 캐시된 SQL
    # 카운트로 읽는다(목록과 같은 최상위 우선 판정). 컨펌 포함 모드에서도 같은 값을 써서
    # 토글·검색에 따라 숫자가 바뀌지 않게 한다(구 캐시 블롭이면 0 폴백).
    stats['CONFIRMED'] = int(_seed_blob.get('confirmed_count') or 0)
    # '생산 중' 칸 숫자 = 그 사람 범위(내 것만 · 협력사 거르개)의 모집단 수 — 캐시 밖 SQL 카운트(목록 필터와 무관).
    stats['PRODUCTION'] = production_count
    return stats


def _filter_workbench_rows(
    rows: list[dict[str, Any]],
    *,
    focus_order_id: int | None,
    mine_only: bool,
    unread_only: bool,
    due_today_only: bool,
    overdue_only: bool,
    dday3_only: bool,
    pending_only: bool,
    assignee_filter: str,
    q: str,
    production_tab: bool,
    status_filter: str,
) -> list[dict[str, Any]]:
    """목록 필터(내 것 · 미확인 · 시공 임박 · 담당 · 검색어 · 칸)를 적용한다."""
    if focus_order_id:
        # 검색 카드 딥링크: 단건만 착지시키고 목록 필터·페이지는 적용하지 않는다.
        rows = [r for r in rows if r.get('id') == focus_order_id]
        if mine_only:
            rows = [r for r in rows if r.get('include_for_mine')]
    else:
        if mine_only:
            rows = [r for r in rows if r.get('include_for_mine')]
        if unread_only:
            rows = [r for r in rows if r.get('unread_count', 0) > 0]
        if due_today_only:
            rows = [r for r in rows if r.get('due_today')]
        if overdue_only:
            rows = [r for r in rows if r.get('is_overdue')]
        if dday3_only:
            rows = [r for r in rows if r.get('construction_d3')]
        if pending_only:
            rows = [r for r in rows if int(r.get('pending_count') or 0) > 0]
        if assignee_filter:
            rows = [r for r in rows if assignee_filter in (r.get('assignee_text') or '').lower()]
        if q:
            rows = [r for r in rows if q in (r.get('search_hay') or '')]

        if production_tab:
            rows = [r for r in rows if r.get('in_production_tab')]
        elif status_filter == HANDOVER_WAIT_STATUS:
            rows = [r for r in rows if r.get('in_queue', True) and r.get('handover_badge') == 'waiting']
        elif status_filter:
            def _match_status(row: dict[str, Any]) -> bool:
                """타일 숫자와 같은 판정(_workbench_bucket)으로 거른다 — 칸을 누르면 그 숫자만큼 나온다."""
                return (row.get('bucket') or _workbench_bucket(row)) == status_filter
            rows = [r for r in rows if _match_status(r)]
    return rows


def _sort_workbench_rows(rows: list[dict[str, Any]], sort_by: str, production_tab: bool) -> None:
    """목록 줄을 제자리에서 정렬한다(기본 정렬 · ?sort= · 내 차례 핀 · 생산 중 칸 정렬)."""
    rows.sort(key=lambda r: (
        0 if r.get('post_drawing_receipt') else 1,
        0 if r.get('order_change_pending') else 1,
        0 if r.get('my_todo') else 1,
        0 if r.get('is_overdue') else 1,
        -int(r.get('id') or 0),
    ))

    if sort_by:
        # sort_by 는 아래 my_todo 핀 게이트의 판정 소스라 원본 유지 — 접두사 제거본은 sort_key.
        reverse = sort_by.startswith('-')
        sort_key = sort_by[1:] if reverse else sort_by
        if sort_key == 'sla':
            # 표시 뱃지(sla_level)와 같은 축으로 정렬하고, 동급은 시공일 임박순으로 가른다.
            sla_rank = {'지연': 0, '임박': 1, '정상': 2}
            rows.sort(key=lambda r: (sla_rank.get(r.get('sla_level'), 9), r.get('construction_days') if r.get('construction_days') is not None else 9999, -int(r.get('id') or 0)), reverse=reverse)
        elif sort_key == 'status':
            # PENDING 은 표시상 대기중/작업중으로 갈리지만 drawing_status 원본은 PENDING —
            # 맵에 없으면 99로 밀려 정렬이 무의미해지므로 IN_PROGRESS 와 동급으로 둔다.
            status_order = {'RETURNED': 1, 'TRANSFERRED': 2, 'IN_PROGRESS': 3, 'PENDING': 3, 'WAITING': 4, 'CONFIRMED': 5}
            rows.sort(key=lambda r: (status_order.get(r.get('drawing_status'), 99), -int(r.get('id') or 0)), reverse=reverse)
        elif sort_key == 'updated_at':
            rows.sort(key=lambda r: r.get('latest_event_at') or '', reverse=not reverse)
        elif sort_key == 'unread':
            rows.sort(key=lambda r: (-int(r.get('unread_count') or 0), -int(r.get('id') or 0)), reverse=reverse)
        elif sort_key == 'id':
            rows.sort(key=lambda r: int(r.get('id') or 0), reverse=reverse)
        elif sort_key == 'schedule':
            # 시공일 임박순: 시공 D-day 오름차순(임박·지연 먼저), 미정은 맨 뒤.
            rows.sort(
                key=lambda r: (0, r['construction_days']) if r.get('construction_days') is not None else (1, 0),
                reverse=reverse,
            )

    # 모바일 기본 목록(무한스크롤) 전용 핀: '내 차례'를 앞으로(안정 정렬로 그룹 보존).
    # 생산 전 확정 대기 주문은 그보다 앞이다(주문 5625 — 운영에서 4쪽·8쪽 뒤에 묻혔다).
    # 명시 정렬(?sort=)이 있으면 사용자가 고른 순서를 덮지 않도록 생략한다.
    if not sort_by:
        rows.sort(key=lambda r: (
            0 if r.get('post_drawing_receipt') else 1,
            0 if r.get('my_todo') else 1,
        ))
    if production_tab and not sort_by:
        # ① 열린 요청(요청 시각 오래된 것 먼저) ② 고치는 도면이 있는 주문 ③ 나머지 시공일 빠른 순(없음은 맨 뒤) — sort= 가 이긴다.
        rows.sort(key=production_sort_key)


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


def _common_measure_photos(db, order_id, product_items):
    """도면 상세 전용: 공통 실측 이미지(항목에 매핑되지 않은 첨부) 수집 — 쿼리 1번."""
    common_measure_photos = []
    for att in db.query(OrderAttachment).filter(
        OrderAttachment.order_id == order_id,
        OrderAttachment.category.in_(['measurement', 'measure_photo', 'photo'])
    ).order_by(OrderAttachment.created_at.desc()).all():
        item_index_raw = getattr(att, 'item_index', None)
        try:
            item_index = int(item_index_raw) if item_index_raw is not None else None
            if item_index is not None and item_index < 0:
                item_index = None
        except (TypeError, ValueError):
            item_index = None
        if item_index is None or item_index < 0 or item_index >= len(product_items):
            common_measure_photos.append({
                'filename': att.filename,
                'view_url': f'/api/files/view/{att.storage_key}',
                'download_url': f'/api/files/download/{att.storage_key}',
                'key': att.storage_key,
                'item_index': item_index,
            })
    return common_measure_photos


@erp_drawing_workbench_bp.route('/drawing-workbench/<int:order_id>')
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
    from foms.api.drawing.wizard import _alive_pending_list
    drawing_pending = _alive_pending_list(s_data)
    stage = _erp_get_stage(order, s_data)
    drawing_status = effective_drawing_status(s_data, default='PENDING')  # 판정 정본(2a-2)
    drawing_files = list(s_data.get('drawing_current_files', []) or [])
    drawing_pending = mark_older_than_pen(drawing_pending, drawing_files)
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
