"""ERP 메인 대시보드 (ERP-SLIM-4; canonical, SFC-B11B). /erp/dashboard."""
import datetime
import os
import time
from flask import Blueprint, abort, flash, make_response, redirect, render_template, request, g, url_for
from db import get_db
from models import Order
from foms.web.auth import log_access, login_required, role_required
from foms.services.erp_dashboard_search import search_query_tokens, visible_order_search_clause
from foms.services.foms_unified_search import is_chosung_query
from sqlalchemy import and_
from foms.services.common.partner_order_filter import partner_filter_args, partner_filter_value, partner_order_clause
from foms.services.erp_permissions import can_edit_construction_schedule, can_edit_erp, can_view_order_amounts
from foms.services.auth.freelancer_lists import freelancer_mine_sql_filter, is_list_freelancer
from foms.services.order_hold.access import enabled as is_order_hold_on
from foms.services.order_hold.listing import CHECK_ALERT, settle_alerts
from foms.services.order_hold.listing_queries import in_check_order
from foms.services.orders.mobile_delete_guard import build_mobile_delete_context
from foms.services.erp_order_flags import is_erp_order_record
from foms.services.erp_policy import (
    STAGE_NAME_TO_CODE,
    STAGE_LABELS,
    recommend_owner_team,  # noqa: F401  # foms/web/orders/__init__.py 가 다시 내보낸다
)
from foms.services.erp_display import (
    _ensure_dict,
    _erp_get_stage,
    _erp_alerts,
    _erp_has_media,  # noqa: F401  # foms/web/orders/__init__.py 가 다시 내보낸다
    get_today_kst,
)
from foms.services.erp_mobile_order_display import (
    batch_resolve_queue_attachment_preview_items,
)
from foms.services.erp_order_deeplink import resolve_edit_return_back_endpoint
from foms.services.orders.status_constants import BULK_ACTION_STATUS
from foms.services.orders.team_labels import TEAM_LABELS
from foms.services.orders.dashboard_filters import parse_orders_dashboard_filters
from foms.services.orders.dashboard_dto import build_orders_row_dtos
from foms.services.orders.board_state_display import production_run_ids_for
from foms.services.production.defect_board_read import mark_open_defects
from foms.services.orders.dashboard_read_model import (
    build_orders_dashboard_queries,
    compute_orders_summary_slice,
    compute_orders_attachment_assignee_maps,
    compute_unassigned_intake_order_ids,
)
from foms.services.feature_flags import (
    env_bool_or_mobile_v2,
    is_mobile_v2_shell,
    resolve_shell_variant_cached,
    wants_mobile_width_surfaces,
    wants_wide_viewport_surfaces,
    wizard_new_order_enabled,
)
from foms.services.order_draft_service import count_open_drafts
from foms.services.shipment.search_list import cancelled_on_board
from foms.services.foms_split_view import build_split_master_cards, build_split_side_items
from foms.persistence.graft.models import ErpActionProposal
from foms.services import graft_flags
from foms.services.erp_actions.registry import ACTIONS as ERP_ACTIONS, REJECT_CODES, REJECT_LABELS
from foms.services.erp_actions.views import NOTICE_HEAD, open_for_orders, quick_view as graft_quick_view
from foms.services.orders.dashboard_control_tower import (
    build_mobile_control_tower,
    build_field_ops_for_day,
    build_month_calendar,
    construction_day_counts,
    build_risk_frame,
    risk_row_cta_meta,
)
from foms.services.orders.calendar_company_load import company_separate_fingerprint
from foms.services.common.dashboard_cache import (
    TTL_ATTACHMENT_COUNT_MAP,
    TTL_SUMMARY_COUNTS,
    build_dashboard_cache_key,
    get_or_compute_dashboard_slice,
)
from foms.services.common.erp_shell_http import (
    apply_erp_shell_fragment_headers,
    shell_marker_args,
    wants_erp_shell_tab_body,
)
from foms.services.common.ept_b7_profile import apply_ept_b7_render_headers, phase
from foms.services.common.erp_mine_filter import erp_tower_mine_from_request
from foms.services.integrations.kma.seoul_daily_weather import weather_version
from foms.services.orders.calendar_weather_timeline import timeline_defs, wx_timeline_band
from foms.services.orders.calendar_amount_colors import (
    CalendarColorsConflict,
    CalendarColorsError,
    colors_version as calendar_colors_version,
    load_colors as load_calendar_colors,
    save_colors as save_calendar_colors,
)


erp_dashboard_bp = Blueprint('erp_dashboard', __name__, url_prefix='/erp')
# 모바일 달력 '시간 줄' 날씨 띠 — 템플릿 전역. 그림은 화면 그릴 때 만든다(지금 선 = 지금 시각).
for _name, _fn in (("wx_timeline_band", wx_timeline_band), ("wx_timeline_defs", timeline_defs)):
    erp_dashboard_bp.add_app_template_global(_fn, _name)


def _dashboard_search_history_redirect_blocked(
    f_team: str, f_urgent: str, f_has_alert: str, f_alert_type: str, f_hold: str = '',
) -> bool:
    """Return True when a search is scoped by operations-only filters."""
    return any(
        (
            request.args.get('mine') == '1',
            bool(f_team),
            f_urgent == '1',
            f_has_alert == '1',
            bool(f_alert_type),
            f_hold == '1',
        )
    )


def _redirect_to_history_for_dashboard_search(f_q: str):
    target_args = {"q": f_q, "from_dashboard": "1", **partner_filter_args(request), **shell_marker_args(request)}
    flash("ERP 대시보드에서 결과가 없어 과거 이력 검색으로 이동했습니다.", "info")
    return redirect(url_for("erp_history.history_dashboard", **target_args))


def _history_more_link(db, f_q: str, dashboard_total: int):
    """Return {count, href} when history search finds orders the dashboard does not show."""
    if is_chosung_query(f_q):
        return None
    token_clauses = [visible_order_search_clause(tok) for tok in search_query_tokens(f_q)]
    extra = db.query(Order.id).filter(
        Order.active_filter(), *token_clauses,
        partner_order_clause(partner_filter_value(request)),
        and_(Order.is_erp_order.is_(True), Order.dashboard_active_filter(days=60)).is_not(True),
    ).count()
    if extra <= 0:
        return None
    target_args = {"q": f_q, "from_dashboard": "1", **partner_filter_args(request)}
    return {"count": extra, "href": url_for("erp_history.history_dashboard", **target_args)}


def _cancelled_matches(db, user, filters, page: int, is_freelancer: bool) -> list[dict]:
    """찾는 말에 맞는 휴지통 주문의 '취소' 줄. 첫 쪽에만 보이고, 팀 · 긴급 · 알림 · 보류 · 챙길 일로 좁혔으면 안 보인다."""
    narrowed = (filters.team or filters.urgent == '1' or filters.has_alert == '1' or filters.alert_type or filters.hold
                or filters.risk)
    if not filters.q or page > 1 or filters.focus_order_id or narrowed or is_freelancer:
        return []
    return cancelled_on_board(db, user, filters.q, partner_org=filters.partner_org, mine_only=bool(filters.mine))


def _orders_user_visibility_fingerprint(current_user, is_admin: bool) -> dict:
    """대시보드 _q_stats / mine / 팀 가시성에 쓰이는 사용자 식별자.

    켜진 프리랜서는 "내 것" 판정이 연결 표로 바뀌므로(FCOMM-01 §6.1) 표시를 하나 더 넣는다 — 같은 계정이
    프리랜서로 지정되거나 풀린 직후 TTL 동안 옛 범위로 계산한 값을 받지 않게. 다른 사용자의 키는 그대로다.
    """
    if not current_user:
        return {"user_id": None, "role": None, "username": None, "name": None, "is_admin": bool(is_admin)}
    fingerprint = {
        "user_id": getattr(current_user, "id", None),
        "role": getattr(current_user, "role", None),
        "username": getattr(current_user, "username", None),
        "name": getattr(current_user, "name", None),
        "is_admin": bool(is_admin),
    }
    if is_list_freelancer(current_user):
        fingerprint["freelancer"] = True
    return fingerprint


def _channel_desk_url() -> str:
    """채널톡 데스크 딥링크. 모바일에서 앱 설치 시 universal link로 채널톡 앱이 열린다.

    기본은 하우드(haud) 채널 데스크. 운영은 CHANNEL_DESK_URL로 특정 채널/대화로
    정밀 지정 가능.
    """
    return (os.environ.get('CHANNEL_DESK_URL') or '').strip() or 'https://desk.channel.io/haud'


def _filter_dashboard_orders(orders, f_has_alert, f_alert_type, f_team, is_admin, focus_order_id) -> list:
    """페이징된 주문을 알림 · 팀 · 검색 카드 딥링크 기준으로 거르고 화면 줄 값 목록으로 돌려준다(erp_dashboard 에서 떼어 낸 토막)."""
    filtered = []
    for o in orders:
        sd = _ensure_dict(o.structured_data)
        stage = _erp_get_stage(o, sd)
        alerts = settle_alerts(_erp_alerts(o, sd, 0), sd, o.status)

        # 검색 카드 딥링크 단건은 alert/team 필터와 무관하게 항상 통과시킨다.
        is_focus_row = bool(focus_order_id and o.id == focus_order_id)

        if f_has_alert == '1' and not is_focus_row:
            if not (alerts.get('urgent') or alerts.get(CHECK_ALERT) or alerts.get('drawing_overdue') or alerts.get('measurement_d4') or alerts.get('construction_d3') or alerts.get('production_d2')):
                continue
        if f_alert_type and not is_focus_row:
            if f_alert_type == 'urgent' and not alerts.get('urgent'):
                continue
            elif f_alert_type == 'measurement_d4' and not alerts.get('measurement_d4'):
                continue
            elif f_alert_type == 'construction_d3' and not alerts.get('construction_d3'):
                continue
            elif f_alert_type == 'production_d2' and not alerts.get('production_d2'):
                continue
            elif f_alert_type == 'drawing_overdue' and not alerts.get('drawing_overdue'):
                continue

        # --- C: f_team 인메모리 2차 확인 (CS 오버라이드 보완) ---
        if f_team and not is_admin and not is_focus_row:
            stage_code = STAGE_NAME_TO_CODE.get(stage, stage)
            if stage_code in ('MEASURE', 'CONFIRM'):
                orderer_name = (((sd or {}).get("parties") or {}).get("orderer") or {}).get("name") or ""
                is_lahom = "라홈" in orderer_name.strip()
                if is_lahom:
                    if f_team not in ('CS', 'MEASURE'):
                        continue
                else:
                    if f_team not in ('SALES', 'MEASURE'):
                        continue

        filtered.append({
            '_order': o,
            '_sd': sd,
            'stage': stage,
            'alerts': alerts,
        })
    return filtered


def _sort_dashboard_rows(filtered, f_sort, f_sort_dir, f_risk, f_hold='') -> list:
    """페이지 안 표시 순서를 정렬해 돌려준다(erp_dashboard 에서 떼어 낸 토막)."""
    _header_sort_attr = {
        'measure_date': 'erp_measurement_date',
        'construction_date': 'erp_construction_date',
    }.get(f_sort)
    if _header_sort_attr:
        # 컬럼 헤더 정렬(실측일/시공일): 페이지 내 표시 순서를 SQL order_by와 동일하게 맞춘다
        # (빈 날짜는 항상 뒤, 동률은 최신 주문 먼저).
        def _header_sort_value(item: dict) -> str:
            return str(getattr(item['_order'], _header_sort_attr, None) or '')

        filtered.sort(key=lambda item: -item['_order'].id)
        dated = [item for item in filtered if _header_sort_value(item)]
        undated = [item for item in filtered if not _header_sort_value(item)]
        dated.sort(key=_header_sort_value, reverse=(f_sort_dir == 'desc'))
        filtered = dated + undated
    elif f_hold:
        filtered = in_check_order(filtered)
    elif f_risk:
        # P1 트리아지: 페이지 내 표시도 마감/정체 오름차순으로 고정(SQL 정렬과 일치).
        def _risk_triage_key(item: dict):
            o = item['_order']
            if f_risk in ('construction_unready', 'balance_due'):
                return (str(o.erp_construction_date or '9999-99-99'), -o.id)
            if f_risk == 'measure_unassigned':
                return (str(o.erp_measurement_date or '9999-99-99'), -o.id)
            if f_risk == 'drawing_stalled':
                return ((o.erp_stage_updated_at or datetime.datetime.max).isoformat(), -o.id)
            return (str(o.id),)

        filtered.sort(key=_risk_triage_key)
    elif f_sort == 'schedule':
        def _schedule_sort_key(item: dict) -> str:
            schedule = (item.get('_sd') or {}).get('schedule') or {}
            md = (schedule.get('measurement') or {}).get('date') or '9999-99-99'
            cd = (schedule.get('construction') or {}).get('date') or '9999-99-99'
            return min(str(md), str(cd))

        filtered.sort(key=_schedule_sort_key)
    elif f_sort == 'amount':
        def _amount_sort_key(item: dict) -> int:
            sd = item.get('_sd') or {}
            total = 0
            for it in sd.get('items') or []:
                if not isinstance(it, dict):
                    continue
                raw = it.get('price') or it.get('amount') or 0
                try:
                    total += int(str(raw).replace(',', '').strip() or 0)
                except (TypeError, ValueError):
                    continue
            return total

        filtered.sort(key=_amount_sort_key, reverse=True)
    else:
        filtered.sort(key=lambda item: item['_order'].id, reverse=True)
    return filtered


@erp_dashboard_bp.route('/dashboard')
@login_required
def erp_dashboard():
    """ERP 프로세스 대시보드(MVP)"""
    db = get_db()
    is_admin = False
    current_user = getattr(g, 'current_user', None)
    if current_user and current_user.role == 'ADMIN':
        is_admin = True
    can_edit_erp_flag = can_edit_erp(current_user)
    # FCOMM-01 §6.3 겹 3: 켜진 프리랜서는 목록이 연결 표로 강제된다(mine 강제는 erp_mine_filter). 여기서는
    # mine 밖에서 계산되는 조각(이력 검색 건수 · 이력으로 보내기 · 검색 카드 강제 주입)을 끈다.
    is_freelancer_viewer = is_list_freelancer(current_user)

    # Batch 2a: request.args 파싱/정규화는 parse_orders_dashboard_filters로 분리(동작 보존).
    # 값·검증 규칙(MEASURED→MEASURE, sort 화이트리스트, date ISO, risk 키, focus_order int)은
    # dashboard_filters.py에 1:1로 이전. 아래는 다운스트림 호환을 위한 로컬 바인딩.
    _filters = parse_orders_dashboard_filters(request)
    f_stage = _filters.stage
    f_urgent = _filters.urgent
    f_has_alert = _filters.has_alert
    f_alert_type = _filters.alert_type
    f_q = _filters.q
    effective_stage = _filters.effective_stage
    f_team = _filters.team
    f_sort = _filters.sort
    f_sort_dir = _filters.sort_dir
    f_today = _filters.today
    f_tower_mine = _filters.tower_mine
    f_mine = _filters.mine
    f_date = _filters.date
    f_field = _filters.field
    f_risk = _filters.risk
    focus_order_id = _filters.focus_order_id

    # Batch 2a-2: SQL 필터·정렬·_q_stats 분기 빌드는 build_orders_dashboard_queries로 분리(동작 보존).
    # count/pagination/cache/DTO는 아래에서 라우트가 계속 담당.
    # today_iso는 다운스트림(payload date 등) 호환을 위해 반환값으로 받는다.
    _q, _q_stats, today_date, today_iso = build_orders_dashboard_queries(
        db, current_user, is_admin, _filters
    )

    # Phase D: DB 레벨 페이지네이션
    page = request.args.get('page', 1, type=int)
    if page < 1: page = 1
    per_page = 50

    # f_has_alert, f_alert_type 등의 메모리 필터가 완벽하지 않으므로 (SQL 후보군),
    # count는 SQL count를 그대로 사용 (약간의 오차 허용)
    total_orders = _q.count()
    total_pages = (total_orders + per_page - 1) // per_page

    # 위험 착지 프레임(카테고리·결함·CTA·뒤로=레이더). total_orders=len(risk_ids)=카드=칩 (SSOT).
    risk_frame = build_risk_frame(
        f_risk, total_orders, back_href=url_for('erp_dashboard.erp_dashboard')
    ) if f_risk else None

    if (
        f_q
        and page == 1
        and total_orders == 0
        and not focus_order_id
        and request.args.get('from_history') != '1'
        and request.args.get('from_dashboard') != '1'
        and not _dashboard_search_history_redirect_blocked(f_team, f_urgent, f_has_alert, f_alert_type, _filters.hold)
        and not is_freelancer_viewer  # 이력 검색은 프리랜서에게 닫혀 있고, 남의 주문까지 찾는다
    ):
        return _redirect_to_history_for_dashboard_search(f_q)

    # 대시보드 범위 밖(오래된 완료 등) 이력 검색 결과 수 — 결과 위에 '과거 이력에 N건 더' 링크.
    history_more = (
        _history_more_link(db, f_q, total_orders)
        if f_q and page == 1 and not focus_order_id and not f_risk and not is_freelancer_viewer
        and not _dashboard_search_history_redirect_blocked(f_team, f_urgent, f_has_alert, f_alert_type, _filters.hold)
        else None
    )
    cancelled = _cancelled_matches(db, current_user, _filters, page, is_freelancer_viewer)
    orders = _q.offset((page - 1) * per_page).limit(per_page).all()

    # 검색 카드 딥링크: 단건이 60일 창/페이지/술어와 무관하게 항상 페이지에 포함되도록 강제 주입.
    if focus_order_id and focus_order_id not in {o.id for o in orders}:
        # 프리랜서는 연결 표에 있는 주문만 끼워 넣는다(문지기의 주문 번호 판정과 별개로 한 번 더).
        focus_scope = freelancer_mine_sql_filter(current_user) if is_freelancer_viewer else []
        focus_o = (
            db.query(Order)
            .filter(Order.id == focus_order_id, Order.active_filter(), Order.is_erp_order.is_(True),
                    partner_order_clause(_filters.partner_org), *focus_scope)
            .first()
        )
        if focus_o is not None:
            orders = [focus_o] + orders

    # 페이징된 50건에 대해서만 파이썬 필터(CS 오버라이드 및 정확한 alert 체크) 수행
    # 단, DB 페이지네이션을 썼으므로 필터링 후 50건이 안 될 수 있음.
    filtered = _filter_dashboard_orders(orders, f_has_alert, f_alert_type, f_team, is_admin, focus_order_id)

    filtered = _sort_dashboard_rows(filtered, f_sort, f_sort_dir, f_risk, _filters.hold)

    # --- A-0. kpis / step_stats 집계 (limit 무관하게 _q_stats에서 산출) ---
    # 키 = ``_q_stats`` 를 정하는 축 전부(build_orders_dashboard_queries 가 복제 **전에** 거는 필터).
    # v4 는 date·field·risk·status 를 빠뜨려, 필터를 바꿔도 TTL(300초) 동안 먼저 계산된 숫자판이
    # 나왔다(2026-10-05 스테이징 실화면: status=ON_HOLD 목록 0건인데 단계 합계 532 = 필터 없는 값).
    # '오늘' 필터는 KST 날짜가 바뀌면 다른 집합이므로 그날 날짜도 넣는다.
    _summary_fp = {
        "v": 6 if is_order_hold_on() else 5,  # 보류를 켜면 숫자판에 전체 · 보류 · 경보 수가 더 담긴다.
        "user": _orders_user_visibility_fingerprint(current_user, is_admin),
        "filters": {
            "mine": '1' if f_mine else '',
            "q": f_q,
            "team": f_team,
            "today": today_iso if f_today == '1' else '',
            "date": f_date,
            "field": f_field if f_date else '',
            "risk": f_risk,
            "status": _filters.status,
            "partner_org": _filters.partner_org,
        },
    }
    _summary_key = build_dashboard_cache_key("orders", "summary_counts", _summary_fp)

    # Batch 2a-3: summary 집계 compute는 compute_orders_summary_slice(read-model)로 분리(동작 보존).
    # cache 키(_summary_key)·fingerprint·get_or_compute는 라우트가 유지 → cache hit/miss 불변.
    _summary_blob = get_or_compute_dashboard_slice(
        _summary_key,
        TTL_SUMMARY_COUNTS,
        lambda: compute_orders_summary_slice(_q_stats),
        page="orders",
        slice_name="summary_counts",
    )
    kpis = _summary_blob["kpis"]
    process_steps = _summary_blob["process_steps"]

    page_slice = filtered

    # 표시용 50건: Order 객체 참조로 full enrichment
    page_orders = [item['_order'] for item in page_slice]
    page_sds = {item['_order'].id: item['_sd'] for item in page_slice}

    _att_fp = {
        "v": 1,
        "user": _orders_user_visibility_fingerprint(current_user, is_admin),
        "filters": {
            "stage": f_stage,
            "urgent": f_urgent,
            "has_alert": f_has_alert,
            "alert_type": f_alert_type,
            "q": f_q,
            "team": f_team,
            "mine": '1' if f_mine else '',
        },
        "page": page,
        "order_ids": [o.id for o in page_orders],
    }
    _att_key = build_dashboard_cache_key("orders", "attachment_assignee_maps", _att_fp)

    # Batch 2a-4: attachment/assignee maps compute는 compute_orders_attachment_assignee_maps(read-model)로 분리(동작 보존).
    # cache 키(_att_key)·fingerprint(_att_fp)·get_or_compute는 라우트가 유지 → cache hit/miss 불변.
    _maps_blob = get_or_compute_dashboard_slice(
        _att_key,
        TTL_ATTACHMENT_COUNT_MAP,
        lambda: compute_orders_attachment_assignee_maps(db, page_orders, page_sds),
        page="orders",
        slice_name="attachment_assignee_maps",
    )
    att_counts = {int(k): int(v) for k, v in (_maps_blob.get("att_counts") or {}).items()}
    user_map = {int(k): str(v) for k, v in (_maps_blob.get("user_map") or {}).items()}

    # Full enrichment: 50건만 (quest_payload, assignee_names, can_modify_domain 등 표시 필드)
    # Batch 2: 표시용 row DTO 조립은 build_orders_row_dtos(dashboard_dto)로 분리(동작 보존, 캐시 아님).
    # '담당 미지정' 뱃지: 보류함 owner 는 배정 즉시 풀려야 하므로 캐시 blob 밖에서 계산한다.
    # 수집 주문이 없는 페이지에서는 쿼리를 내지 않는다(평상시 추가 비용 0).
    _unassigned_intake_ids = compute_unassigned_intake_order_ids(db, page_orders, page_sds)
    with phase("board_run_ids"):
        _run_ids = production_run_ids_for(db, page_orders, page_sds)
    with phase("row_dtos"):
        enriched = build_orders_row_dtos(page_orders, page_sds, att_counts, user_map, current_user,
                                         unassigned_intake_ids=_unassigned_intake_ids,
                                         production_run_ids=_run_ids)

    paginated_orders = enriched

    # P1: 위험 착지 행별 단일 지배 CTA. tel→고객 전화, edit→담당배정 필드 포커스,
    # channel→채널톡 데스크 앱(담당자 연락), detail→상세 폴백.
    if f_risk:
        _cta_meta = risk_row_cta_meta(f_risk)
        if _cta_meta:
            _kind = _cta_meta['kind']
            _desk_url = _channel_desk_url() if _kind == 'channel' else None
            for row in paginated_orders:
                _external = False
                if _kind == 'tel':
                    _digits = ''.join(ch for ch in str(row.get('phone') or '') if ch.isdigit())
                    _href = ('tel:' + _digits) if _digits else url_for('erp_dashboard.erp_order_mobile_detail', order_id=row['id'])
                elif _kind == 'edit':
                    _href = url_for('order_edit.edit_order', order_id=row['id'], open='erp-order', focus='assignee')
                elif _kind == 'channel':
                    _href = _desk_url
                    _external = True
                else:
                    _href = url_for('erp_dashboard.erp_order_mobile_detail', order_id=row['id'])
                row['risk_cta'] = {
                    'label': _cta_meta['label'], 'icon': _cta_meta['icon'],
                    'tone': _cta_meta['tone'], 'href': _href, 'external': _external,
                }

    _preview_items = batch_resolve_queue_attachment_preview_items(
        db, [int(r["id"]) for r in paginated_orders if r.get("id")]
    )
    for row in paginated_orders:
        oid = int(row["id"])
        items = _preview_items.get(oid, [])
        row["attachment_preview_items"] = items
        row["attachment_preview_urls"] = [item["view"] for item in items if item.get("view")]

    # 상세 payload는 서버 fragment에 선적재하지 않는다(과거 50행분 detail_payload preload가
    # fragment 크기의 최대 덩어리였음). 패널을 처음 열 때 클라이언트가
    # /api/orders/<id>/detail-payload 로 lazy fetch한다(erp_orders_structured.
    # api_get_order_detail_payload → build_order_detail_payload_map 단건 재사용).
    template_name = (
        'orders/partials/dashboard_main.html'
        if wants_erp_shell_tab_body(request)
        else 'orders/dashboard.html'
    )
    _t0 = time.perf_counter()
    uid = current_user.id if current_user else None
    shell_variant = resolve_shell_variant_cached(uid)
    mobile_v2 = is_mobile_v2_shell(shell_variant)
    # split 셸 마크업은 v2 셸 전용 (context_processors.inject_foms_flags 와 동일 계약):
    # split CSS 는 v2 전용 surfaces 번들로만 로드된다.
    # 폰(터치 + 992 미만 창)엔 split 을 그리지 않으므로(dashboard_main.html 의 wide_viewport_surfaces 게이트)
    # 목록 카드 · 옆 탭 자료도 만들지 않는다 — 그 템플릿 밖에서 이 셋을 읽는 곳이 없다.
    split_enabled = mobile_v2 and env_bool_or_mobile_v2(
        "FOMS_TABLET_SPLIT_VIEW_ENABLED",
        mobile_v2_active=mobile_v2,
    ) and wants_wide_viewport_surfaces()

    # 모바일 홈 = 오퍼레이션 컨트롤 타워. 드릴(검색/필터/단계/내것/뷰=큐)이 없을 때만 타워,
    # 드릴이 걸리면 기존 작업 큐로 전환한다. (단계 타일·위험 카드가 큐로 연결됨)
    _has_drill = any((
        f_q, effective_stage, f_urgent == '1', f_has_alert == '1', f_alert_type,
        f_team, request.args.get('mine') == '1', f_today == '1', bool(f_date), bool(f_risk), bool(_filters.hold),
        request.args.get('view') == 'queue',
        request.args.get('focus_order'),
        _filters.partner_org,
    ))
    # mobile_chunk(무한스크롤 조각 요청)은 큐 전용 → 타워 페이로드 계산을 건너뛴다.
    _is_chunk = request.args.get('mobile_chunk') == '1'
    tower_mode = bool(mobile_v2 and not _has_drill and not _is_chunk)
    control_tower = None
    # 타워 데이터의 소비처는 모바일 v2 바디(dashboard_mobile_tower.html)뿐이다. 광폭 마우스 PC 는
    # 그 바디를 렌더하지 않으므로(dashboard_main.html 의 mobile_width_surfaces 게이트) 계산도
    # 같은 판정으로 건너뛴다. tower_mode 자체는 모바일 헤더(내 할 일 토글)가 읽어 그대로 둔다.
    if tower_mode and wants_mobile_width_surfaces():
        _tower_fp = {
            # 7 = 프리랜서 달력 칸에 회사 전체 시공 건수 · 남은 자수, 8 = 그 숫자에서 별도 시공을 뺀다
            "v": 8,
            "user": _orders_user_visibility_fingerprint(current_user, is_admin),
            # 별도 시공 상자 지문(켜진 프리랜서만 — 그 밖은 빈 글, 설정을 안 읽는다)
            "separate": company_separate_fingerprint(current_user),
            "date": today_iso,
            "mine": f_tower_mine,
            # 칸 색 기준을 저장하면 새 키가 된다 — 300초 동안 옛 색을 보여 주지 않게.
            "colors": calendar_colors_version(db),
            # 새 예보가 들어오면(SIDEFX 루프가 한 시간마다 갱신) 새 키가 된다.
            "weather": weather_version(db),
        }
        _tower_key = build_dashboard_cache_key("orders", "mobile_control_tower", _tower_fp)
        control_tower = get_or_compute_dashboard_slice(
            _tower_key,
            TTL_SUMMARY_COUNTS,
            lambda: build_mobile_control_tower(
                db, current_user, today=get_today_kst(), mine_only=f_tower_mine
            ),
            page="orders",
            slice_name="mobile_control_tower",
        )

    _mobile_ctx = {
        "orders": paginated_orders,
        "filters": {
            'stage': effective_stage,
            'urgent': f_urgent,
            'has_alert': f_has_alert,
            'alert_type': f_alert_type,
            'q': f_q,
            'team': f_team,
            'mine': '1' if f_mine else '',
            'sort': f_sort,
            'dir': f_sort_dir,
            'today': f_today,
            'date': f_date,
            'field': f_field,
            'risk': f_risk,
            'hold': _filters.hold,
        },
        "kpis": kpis,
        "process_steps": process_steps,
        "page": page,
        "total_pages": total_pages,
        "total_orders": total_orders,
        "can_edit_erp": can_edit_erp_flag,
        "current_user": current_user,
    }

    # 생산 불량 ⑤(설계서 2026-12-01 §13-3-3): 폰 주문 목록 카드(큐 · 더 보기 조각)에만 '불량' 표 — 스위치 꺼짐이면 쿼리 0 · 키 0.
    # 줄 값 조립(build_orders_row_dtos)에 넣지 않는다 — PC 표 · 태블릿 표 · 태블릿 옆 창도 그 함수를 부르지만 표를 그리지 않는다.
    if mobile_v2 and not tower_mode and wants_mobile_width_surfaces():
        mark_open_defects(db, paginated_orders, today_date)

    if mobile_v2 and request.args.get('mobile_chunk') == '1':
        _chunk = render_template(
            'orders/partials/dashboard_mobile_v2_chunk.html',
            **_mobile_ctx,
        )
        response = make_response(_chunk)
        apply_erp_shell_fragment_headers(response, request)
        return response

    # 초안 띠(draft_resume_bar.html)는 모바일 v2 바디(타워 · 큐)에만 있다. 건수를 첫 그림에 실어야 띠가
    # 그린 뒤 끼어들어 아래 단추를 밀지 않는다(2026-11-16 폰 실측). 게이트는 초안 API 와 같다.
    draft_resume_count = (
        count_open_drafts(db, uid)
        if uid is not None and mobile_v2 and wants_mobile_width_surfaces() and wizard_new_order_enabled(uid)
        else 0
    )
    _mytasks_href = (
        url_for('erp_dashboard.erp_dashboard')
        if f_tower_mine
        else url_for('erp_dashboard.erp_dashboard', tower_mine='1')
    )
    _body = render_template(
        template_name,
        erp_dashboard_fragment=wants_erp_shell_tab_body(request),
        orders=paginated_orders,
        # v3→v2 이식(A1): CS 히어로 '기한 경과(접수 후 2일+)' danger 강조 임계 ISO
        # (기존 today_date 파생 — 신규 쿼리 없음). 템플릿은 received_date < 임계로 판정.
        cs_overdue_before=(today_date - datetime.timedelta(days=2)).isoformat(),
        # 태블릿 가로 상단 바(tablet_dashboard_topbar.html) sub "N건 · YYYY-MM-DD" 소비.
        # 기존 build_orders_dashboard_queries 파생값 재사용 — 신규 쿼리 없음.
        today_iso=today_iso,
        kpis=kpis,
        process_steps=process_steps,
        tower_mode=tower_mode,
        control_tower=control_tower,
        draft_resume_count=draft_resume_count,
        tower_mine_active=f_tower_mine,
        calendar_colors_editable=_can_edit_calendar_colors(current_user),
        mobile_shell_show_mytasks=tower_mode,
        mobile_shell_mytasks_active=f_tower_mine,
        mobile_shell_mytasks_href=_mytasks_href,
        risk_frame=risk_frame,
        history_more=history_more, cancelled=cancelled,
        filters={
            'stage': effective_stage,
            'urgent': f_urgent,
            'has_alert': f_has_alert,
            'alert_type': f_alert_type,
            'q': f_q,
            'team': f_team,
            'mine': '1' if f_mine else '',
            'sort': f_sort,
            'dir': f_sort_dir,
            'today': f_today,
            'date': f_date,
            'field': f_field,
            'risk': f_risk,
            'hold': _filters.hold,
        },
        team_labels=TEAM_LABELS,
        stage_labels=STAGE_LABELS,
        is_admin=is_admin,
        can_edit_erp=can_edit_erp_flag,
        # STATE-CONTROLS-01: 완료·AS 계열은 canonical 컨트롤(CS 완료·AS) 전용이라 일괄
        # 선택지에서 뺀다(templates/orders/index.html 의 같은 제외와 한 잣대) — 눌러도
        # 서버가 409 로 거부할 선택지를 화면에 두지 않는다.
        status_choices=[
            (code, label) for code, label in BULK_ACTION_STATUS.items()
            if code not in ('COMPLETED', 'AS', 'AS_RECEIVED', 'AS_COMPLETED')
        ] + [('DELETED', '삭제(휴지통)')],
        page=page,
        total_pages=total_pages,
        total_orders=total_orders,
        foms_split_enabled=split_enabled,
        master_cards=build_split_master_cards(
            paginated_orders,
            active_order_id=request.args.get('order', type=int) or None,
            can_open=can_edit_construction_schedule(current_user),
        ) if split_enabled else [],
        side_items=build_split_side_items(current_user) if split_enabled else [],
    )
    _render_ms = (time.perf_counter() - _t0) * 1000.0
    response = make_response(_body)
    apply_erp_shell_fragment_headers(response, request)
    apply_ept_b7_render_headers(response, route_id="erp_dashboard", render_ms=_render_ms)
    return response


def _graft_sheet_proposal(db, user, order) -> dict | None:
    """태블릿 상세 'AI 제안' 상자 값(접목판 판 ③ — 설계서 docs/specs/2026-11-14-foms-graft_SPEC.md 6절).

    태블릿 칸 스위치(``cell_tablet`` — 할 일 스위치까지 같이 본다)가 켜진 사람에게만, 이 주문의 가장 새 열린 제안 하나
    (:func:`open_for_orders` — 질의 하나, 볼 수 없는 제안은 질의 단계에서 빠진다). [승인] 여부 · 손님 알림톡 줄은 :func:`graft_quick_view`.
    글은 미리 보기의 '승인하면' 값과 손님 알림톡 한 줄뿐(시공 팀 · 인원 글 없음 — D211). 넣을 값 · 사유가 필요하면 [고쳐서]만.
    알림톡 보내기 할 일은 '승인하면' 값('1건 보냄')만 홀로 보이면 이미 보낸 것처럼 읽혀(승인 대기 카드는 '보낸 적 없음 →
    1건 보냄'으로 앞뒤가 있다) 상자에서는 '승인하면 1건 보내요'로 쓴다(점검 2차 w4-12).

    Args:
        db: DB 세션.
        user: 로그인 사용자.
        order: 상세를 여는 주문.

    Returns:
        ``tablet_sheet_ai_proposal.html`` 값 또는 ``None``(스위치 꺼짐 · 열린 제안 없음 — 상자를 안 그린다).
    """
    if not graft_flags.enabled("cell_tablet", user):
        return None
    item = open_for_orders(db, user, [order.id]).get(order.id)
    row = db.get(ErpActionProposal, item["id"]) if item else None
    spec = ERP_ACTIONS.get(row.action) if row is not None else None
    if row is None or spec is None:
        return None

    first = (row.preview or [{}])[0] or {}
    quick = graft_quick_view(row, order)
    after = str(first.get("after") or "")
    if str(first.get("field") or "").startswith(NOTICE_HEAD) and after.endswith(" 보냄"):
        after = f"승인하면 {after[:-len(' 보냄')]} 보내요"
    return {
        "id": row.id, "label": item["label"], "agent_label": item["agent_label"], "after": after,
        "can_decide": bool(item["can_decide"]), "base_version": row.base_version,
        "needs_input": quick["needs_input"], "notice": quick["notice"],
        "order_href": f"/erp/orders/{order.id}",
        "inbox_href": url_for("brain_web.index", tab="inbox", proposal=row.id),
        "reject_codes": [(code, REJECT_LABELS[code]) for code in REJECT_CODES],
    }


@erp_dashboard_bp.route('/dashboard/tablet-sheet/<int:order_id>')
@login_required
def erp_dashboard_tablet_sheet(order_id: int):
    """태블릿 가로 컨트롤타워 사이드 시트 목업 fragment (읽기 요약 + 액션).

    tablet-side-sheet.js 가 그리드 행의 data-foms-sheet-url 로 이 URL을 시트 본문에 로드한다
    (edit fragment 대체). 요약 데이터는 대시보드 그리드와 동일한 표시 DTO
    (build_orders_row_dtos)로 단건 파생 — 생산 단계일 때만 run 조회 1회. 파이프라인은 시트
    크롬(JS)이 행 data-stage 로 렌더하므로 이 fragment 는 포함하지 않는다.

    Args:
        order_id: 주문 PK.

    Returns:
        HTML fragment 응답(no-store, X-FOMS-Fragment). 최상위 문서 내비게이션(주소창/새 탭)은
        정본 edit 페이지로 302(비스타일 partial 노출 방지 — fragment.py 전례).
    """
    if request.headers.get("Sec-Fetch-Dest") == "document":
        if not can_edit_erp(getattr(g, 'current_user', None)):
            # 편집 권한이 없는 팀(생산 등)은 edit 페이지로 보내도 다시 막힌다 — 모바일 상세로(설계서 F7 ②, 11-09).
            return redirect(url_for('erp_dashboard.erp_order_mobile_detail', order_id=order_id))
        return redirect(url_for('order_edit.edit_order', order_id=order_id, open='erp-order'))

    db = get_db()
    order = db.query(Order).filter(Order.id == order_id, Order.not_deleted_filter()).first()
    if order is None:
        abort(404)

    current_user = getattr(g, 'current_user', None)
    if is_erp_order_record(order) and not can_edit_erp(current_user):
        abort(403)

    sd = _ensure_dict(order.structured_data)
    page_sds = {order.id: sd}
    _maps = compute_orders_attachment_assignee_maps(db, [order], page_sds)
    att_counts = {int(k): int(v) for k, v in (_maps.get("att_counts") or {}).items()}
    user_map = {int(k): str(v) for k, v in (_maps.get("user_map") or {}).items()}
    rows = build_orders_row_dtos([order], page_sds, att_counts, user_map, current_user,
                                 production_run_ids=production_run_ids_for(db, [order], page_sds))
    row = rows[0]
    row["attachment_preview_items"] = batch_resolve_queue_attachment_preview_items(
        db, [order.id]
    ).get(order.id, [])

    body = render_template(
        'orders/partials/tablet_dashboard_sheet.html',
        o=row,
        team_labels=TEAM_LABELS,
        can_edit_erp=can_edit_erp(current_user),
        graft_proposal=_graft_sheet_proposal(db, current_user, order),
    )
    response = make_response(body)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-FOMS-Fragment"] = "1"
    return response


@erp_dashboard_bp.route('/dashboard/')
@login_required
def erp_dashboard_trailing_slash():
    """Normalize mobile/browser-saved trailing-slash dashboard URLs."""
    return redirect(url_for('erp_dashboard.erp_dashboard', **request.args))


@erp_dashboard_bp.route('/dashboard/field-ops')
@login_required
def erp_dashboard_field_ops():
    """모바일 홈 '현장 일정' 인라인 swap — 특정 날짜·타입 현장 목록(JSON+HTML).

    주간 타일 클릭(날짜 변경)과 실측/시공 탭(타입 필터)이 공유하는 단일 소스.
    """
    db = get_db()
    current_user = getattr(g, 'current_user', None)
    field_type = (request.args.get('field') or 'all').strip()
    if field_type not in ('all', 'measure', 'construction', 'as'):
        field_type = 'all'
    mine_only = erp_tower_mine_from_request(request)

    date_iso = (request.args.get('date') or '').strip()
    try:
        datetime.date.fromisoformat(date_iso)
    except ValueError:
        date_iso = get_today_kst().isoformat()

    payload = build_field_ops_for_day(
        db, current_user, date_iso, field_type=field_type, mine_only=mine_only
    )
    mark_open_defects(db, payload['rows'], get_today_kst())  # 생산 불량 ⑤ — sections 안 줄과 같은 dict(꺼짐이면 쿼리 0)
    list_html = render_template(
        'orders/partials/dashboard_mobile_tower_field_list.html',
        sections=payload['sections'],
    )
    queue_args = {'date': date_iso, 'view': 'queue'}
    if field_type in ('measure', 'construction', 'as'):
        queue_args['field'] = field_type
    return {
        'success': True,
        'data': {
            'html': list_html,
            'count': payload['count'],
            'measure_count': payload['measure_count'],
            'construction_count': payload['construction_count'],
            'as_count': payload['as_count'],
            'amount_label': payload['amount_label'],
            'is_today': payload['is_today'],
            'label': payload['label'],
            'iso': date_iso,
            'queue_href': url_for('erp_dashboard.erp_dashboard', **queue_args),
        },
    }


@erp_dashboard_bp.route('/dashboard/field-calendar')
@login_required
def erp_dashboard_field_calendar():
    """모바일 홈 월간 현장 달력 — 달 이동(‹ ›) swap 용 HTML 조각(JSON).

    month=YYYY-MM. 형식 오류·오늘 기준 ±12개월 밖이면 이번 달. 타워와 같은 캐시 TTL.
    """
    db = get_db()
    current_user = getattr(g, 'current_user', None)
    is_admin = bool(current_user and current_user.role == 'ADMIN')
    mine_only = erp_tower_mine_from_request(request)
    month = (request.args.get('month') or '').strip()[:7]
    today = get_today_kst()
    cache_key = build_dashboard_cache_key("orders", "mobile_month_calendar", {
        # 6 = 프리랜서 달력 칸에 회사 전체 시공 건수 · 남은 자수, 7 = 그 숫자에서 별도 시공을 뺀다,
        # 8 = 제품별 시공자(그날 품목 이름으로 별도 · 남은 자수를 센다)
        "v": 8,
        "user": _orders_user_visibility_fingerprint(current_user, is_admin),
        "separate": company_separate_fingerprint(current_user),  # 켜진 프리랜서만 별도 상자 지문
        "date": today.isoformat(),
        "month": month,
        "mine": mine_only,
        "colors": calendar_colors_version(db),
        "weather": weather_version(db),
    })
    calendar = get_or_compute_dashboard_slice(
        cache_key,
        TTL_SUMMARY_COUNTS,
        lambda: build_month_calendar(db, current_user, month, mine_only=mine_only, today=today),
        page="orders",
        slice_name="mobile_month_calendar",
    )
    html = render_template(
        'orders/partials/dashboard_mobile_tower_calendar.html',
        cal=calendar,
        calendar_colors_editable=_can_edit_calendar_colors(current_user),
    )
    return {'success': True, 'data': {'html': html, 'month': calendar['month']}}


@erp_dashboard_bp.route('/dashboard/construction-day-counts')
@login_required
def erp_dashboard_construction_day_counts():
    """주문 화면 시공일 · 실측일 달력(flatpickr) 칸 숫자(?month=YYYY-MM) — 날짜별 시공 · 실측 건수(협력사 달력과 같은 표기)."""
    data = construction_day_counts(get_db(), getattr(g, 'current_user', None), request.args.get('month'))
    return {'success': True, 'data': data, 'error': None}


#: 달력 칸 색 기준을 바꿀 수 있는 역할(사용자 결정 2026-10-14: 관리자·팀장).
CALENDAR_COLORS_EDIT_ROLES = ("ADMIN", "MANAGER")


def _can_edit_calendar_colors(user) -> bool:
    return bool(user and getattr(user, "role", None) in CALENDAR_COLORS_EDIT_ROLES)


@erp_dashboard_bp.route('/dashboard/calendar-colors', methods=['GET'])
@login_required
def erp_dashboard_calendar_colors_get():
    """달력 칸 색 기준 + 버전(설정 시트가 열 때 읽는다). 근거 docs/specs/2026-10-14-mobile-calendar-amount-colors_SPEC.md"""
    db = get_db()
    return {
        'success': True,
        'data': {'colors': load_calendar_colors(db), 'version': calendar_colors_version(db)},
        'error': None,
    }


@erp_dashboard_bp.route('/dashboard/calendar-colors', methods=['POST'])
@login_required
@role_required(list(CALENDAR_COLORS_EDIT_ROLES))
def erp_dashboard_calendar_colors_save():
    """달력 칸 색 기준 저장 — 회사 전체가 쓰는 한 벌(관리자·팀장).

    통째로 덮어쓴다. 동시 저장은 ``version`` 으로 막는다(뒤에 누른 사람이 앞사람 기준을
    조용히 지우지 않게 409 로 돌려보내고 화면이 새로 불러온다). 주문은 건드리지 않는다.
    """
    payload = request.get_json(silent=True) or {}
    raw_version = payload.get('settings_version')
    try:
        if_match = int(raw_version) if raw_version is not None else None
    except (TypeError, ValueError):
        if_match = None

    db = get_db()
    current_user = getattr(g, 'current_user', None)
    try:
        result = save_calendar_colors(db, value=payload, if_match_version=if_match)
        db.commit()
    except CalendarColorsConflict as exc:
        db.rollback()
        return {'success': False, 'data': {'version': exc.current_version}, 'error': str(exc)}, 409
    except CalendarColorsError as exc:
        db.rollback()
        return {'success': False, 'data': None, 'error': str(exc)}, 400

    log_access(
        "모바일 달력 칸 색 기준 저장",
        getattr(current_user, 'id', None),
        action="MOBILE_CALENDAR_COLORS_SAVE",
        detail={"colors": result["colors"], "version": result["version"]},
    )
    return {'success': True, 'data': result, 'error': None}


@erp_dashboard_bp.route('/orders/<int:order_id>/mobile')
@login_required
def erp_order_mobile_detail(order_id: int):
    """P1 mockup: 모바일 주문 상세 (/erp/orders/<id>/mobile)."""
    db = get_db()
    order = (
        db.query(Order)
        .filter(Order.id == order_id, Order.is_erp_order.is_(True), Order.not_deleted_filter())
        .first()
    )
    if not order:
        flash('주문을 찾을 수 없습니다.', 'warning')
        return redirect(url_for('erp_dashboard.erp_dashboard'))

    from foms.services.erp_mobile_order_display import (
        build_mobile_queue_batch_context,
        build_mobile_queue_order_row,
    )
    from foms.services.order_timeline_v3 import load_order_timeline

    current_user = getattr(g, 'current_user', None)
    # 단건이라도 batch_ctx 없이는 ~5쿼리(첨부/미리보기/타임라인/담당자 단건조회) —
    # shipment/measurement/fragment.py 와 동일 배치 패턴.
    _batch_ctx = build_mobile_queue_batch_context(db, [order])
    order_row = build_mobile_queue_order_row(db, order, current_user, batch_ctx=_batch_ctx)
    can_edit_erp_flag = can_edit_erp(current_user)
    show_amounts = can_view_order_amounts(current_user)
    if not show_amounts:
        # 생산팀(D7): 금액 절·품목 금액을 값부터 빼서 보낸다(템플릿 가드와 함께 이중).
        order_row["amount_summary"] = None
        for _item in order_row.get("product_items") or []:
            _item["price_label"] = "-"
            _size = _item.get("size")
            _item["summary"] = _size if _size and _size != "-" else str(_item.get("title") or "")
    return_to = (request.args.get('return_to') or '').strip()
    back_endpoint = resolve_edit_return_back_endpoint(return_to)

    # AS 기준 일정 드리프트 배너(상세 최상단). 링크가 없으면 쿼리도 마크업도 없다.
    from foms.services.as_dashboard_display import build_schedule_link_drift

    # MOBILE-DELETE-01: ⋯ 메뉴 노출은 서버 정책 게이트(ORDER_SOFT_DELETE)와 같은 값.
    mobile_delete = build_mobile_delete_context(order, current_user)

    return render_template(
        'orders/mobile_order_detail.html',
        order=order_row,
        mobile_delete=mobile_delete,
        mobile_shell_more=mobile_delete['can'],
        timeline=load_order_timeline(db, order),
        as_schedule_drift=build_schedule_link_drift(order.structured_data, db, viewer=current_user),
        can_edit_erp=can_edit_erp_flag,
        show_amounts=show_amounts,
        erp_sub_nav_active='dashboard',
        mobile_shell_title='주문 상세',
        mobile_shell_show_back=True,
        mobile_shell_back_href=url_for(back_endpoint),
    )


@erp_dashboard_bp.route('/orders/<int:order_id>/label')
@login_required
def erp_order_label(order_id: int):
    """B4: 주문 QR 인쇄 라벨(고객명·주문번호·품목 1줄·QR). 새 탭 인쇄용."""
    db = get_db()
    order = (
        db.query(Order)
        .filter(Order.id == order_id, Order.not_deleted_filter())
        .first()
    )
    if not order:
        abort(404)

    sd = _ensure_dict(order.structured_data) if order.structured_data else {}
    customer_name = (
        ((sd.get('parties') or {}).get('customer') or {}).get('name')
        or order.customer_name
        or '-'
    )
    items = sd.get('items') if isinstance(sd.get('items'), list) else []
    first_item = items[0] if items else {}
    product_line = (
        first_item.get('product_name') or first_item.get('name') or order.product or '-'
    )
    if len(items) > 1:
        product_line = f"{product_line} 외 {len(items) - 1}개"

    return render_template(
        'orders/label.html',
        order=order,
        customer_name=customer_name,
        product_line=product_line,
    )
