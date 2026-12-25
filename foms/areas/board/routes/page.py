"""현황판 화면의 주소."""

import datetime
import os
import time

from flask import flash, g, make_response, redirect, render_template, request, url_for

from foms.areas.board.routes.history_link import _history_more_link
from foms.areas.board.service.orders import build_orders_dashboard_queries
from foms.areas.board.routes.calendar_colors import _can_edit_calendar_colors
from foms.areas.board.schemas.filters import parse_orders_dashboard_filters
from foms.areas.board.service.calendar_colors import (
    colors_version as calendar_colors_version,
)
from foms.areas.board.service.company_load import company_separate_fingerprint
from foms.areas.board.service.risk import build_risk_frame, risk_row_cta_meta
from foms.areas.board.service.rows import (
    _filter_dashboard_orders,
    _sort_dashboard_rows,
    build_orders_row_dtos,
)
from foms.areas.board.service.summary import (
    compute_orders_attachment_assignee_maps,
    compute_orders_summary_slice,
    compute_unassigned_intake_order_ids,
)
from foms.areas.board.service.tower import build_mobile_control_tower
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.auth.freelancer_lists import (
    freelancer_mine_sql_filter,
    is_list_freelancer,
)
from foms.services.common.dashboard_cache import (
    TTL_ATTACHMENT_COUNT_MAP,
    TTL_SUMMARY_COUNTS,
    build_dashboard_cache_key,
    get_or_compute_dashboard_slice,
)
from foms.services.common.ept_b7_profile import apply_ept_b7_render_headers, phase
from foms.services.common.erp_shell_http import (
    apply_erp_shell_fragment_headers,
    shell_marker_args,
    wants_erp_shell_tab_body,
)
from foms.services.common.partner_order_filter import (
    partner_filter_args,
    partner_order_clause,
)
from foms.services.erp_display import get_today_kst
from foms.services.erp_mobile_order_display import (
    batch_resolve_queue_attachment_preview_items,
)
from foms.services.erp_permissions import can_edit_construction_schedule, can_edit_erp
from foms.services.erp_policy import STAGE_LABELS
from foms.services.feature_flags import (
    env_bool_or_mobile_v2,
    is_mobile_v2_shell,
    resolve_shell_variant_cached,
    wants_mobile_width_surfaces,
    wants_wide_viewport_surfaces,
    wizard_new_order_enabled,
)
from foms.services.foms_split_view import (
    build_split_master_cards,
    build_split_side_items,
)
from foms.services.integrations.kma.seoul_daily_weather import weather_version
from foms.services.order_draft_service import count_open_drafts
from foms.services.orders.board_state_display import production_run_ids_for
from foms.services.orders.status_constants import BULK_ACTION_STATUS
from foms.services.orders.team_labels import TEAM_LABELS
from foms.services.production.defect_board_read import mark_open_defects
from models import Order


def _dashboard_search_history_redirect_blocked(f_team: str, f_urgent: str, f_has_alert: str, f_alert_type: str) -> bool:
    """Return True when a search is scoped by operations-only filters."""
    return any(
        (
            request.args.get('mine') == '1',
            bool(f_team),
            f_urgent == '1',
            f_has_alert == '1',
            bool(f_alert_type),
        )
    )


def _redirect_to_history_for_dashboard_search(f_q: str):
    target_args = {"q": f_q, "from_dashboard": "1", **partner_filter_args(request), **shell_marker_args(request)}
    flash("ERP 대시보드에서 결과가 없어 과거 이력 검색으로 이동했습니다.", "info")
    return redirect(url_for("erp_history.history_dashboard", **target_args))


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
        and not _dashboard_search_history_redirect_blocked(f_team, f_urgent, f_has_alert, f_alert_type)
        and not is_freelancer_viewer  # 이력 검색은 프리랜서에게 닫혀 있고, 남의 주문까지 찾는다
    ):
        return _redirect_to_history_for_dashboard_search(f_q)

    # 대시보드 범위 밖(오래된 완료 등) 이력 검색 결과 수 — 결과 위에 '과거 이력에 N건 더' 링크.
    history_more = (
        _history_more_link(db, f_q)
        if f_q and page == 1 and not focus_order_id and not f_risk and not is_freelancer_viewer
        and not _dashboard_search_history_redirect_blocked(f_team, f_urgent, f_has_alert, f_alert_type)
        else None
    )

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

    filtered = _sort_dashboard_rows(filtered, f_sort, f_sort_dir, f_risk)

    # --- A-0. kpis / step_stats 집계 (limit 무관하게 _q_stats에서 산출) ---
    # 키 = ``_q_stats`` 를 정하는 축 전부(build_orders_dashboard_queries 가 복제 **전에** 거는 필터).
    # v4 는 date·field·risk·status 를 빠뜨려, 필터를 바꿔도 TTL(300초) 동안 먼저 계산된 숫자판이
    # 나왔다(2026-10-05 스테이징 실화면: status=ON_HOLD 목록 0건인데 단계 합계 532 = 필터 없는 값).
    # '오늘' 필터는 KST 날짜가 바뀌면 다른 집합이므로 그날 날짜도 넣는다.
    _summary_fp = {
        "v": 5,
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
        f_team, request.args.get('mine') == '1', f_today == '1', bool(f_date), bool(f_risk),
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
        history_more=history_more,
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


@login_required
def erp_dashboard_trailing_slash():
    """Normalize mobile/browser-saved trailing-slash dashboard URLs."""
    return redirect(url_for('erp_dashboard.erp_dashboard', **request.args))


NEW_VIEWS = {
    "erp_dashboard.erp_dashboard": erp_dashboard,
    "erp_dashboard.erp_dashboard_trailing_slash": erp_dashboard_trailing_slash,
}
