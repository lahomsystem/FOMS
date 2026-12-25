"""도면 작업판의 주소."""

import time

from flask import g, make_response, render_template, request
from sqlalchemy import and_

from foms.areas.drawing_workbench.routes.board import board_b4_for_request
from foms.areas.drawing_workbench.service.list_filter import (
    _filter_workbench_rows,
    _sort_workbench_rows,
    _workbench_stats,
)
from foms.areas.drawing_workbench.service.list_rows import _build_workbench_rows
from foms.areas.drawing_workbench.service.production import PRODUCTION_TAB_STATUS, attach_progress_lines
from foms.areas.drawing_workbench.service.read_model import (
    count_confirmed_drawing_orders,
    fetch_drawing_seed_order_ids,
    fetch_production_tab_order_ids,
    hydrate_with_production_count,
)
from foms.areas.drawing_workbench.service.tablet_pc_same import applies as drawing_tablet_pc_same
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.auth.freelancer_lists import is_list_freelancer
from foms.services.common.dashboard_cache import (
    KEY_VERSION,
    TTL_PANEL_ROWS,
    build_dashboard_cache_key,
    get_or_compute_dashboard_slice,
)
from foms.services.common.ept_b7_profile import apply_ept_b7_render_headers, record_phase
from foms.services.common.erp_mine_filter import erp_mine_only_from_request
from foms.services.common.erp_shell_http import apply_erp_shell_fragment_headers, wants_erp_shell_tab_body
from foms.services.common.partner_order_filter import partner_filter_value, partner_order_clause
from foms.services.datetime_kst import get_today_kst
from foms.services.erp_dashboard_search import search_query_tokens, visible_order_search_clause
from foms.services.erp_display import _ensure_dict
from foms.services.erp_permissions import (
    build_mine_sql_filter,
    can_edit_erp,
    is_order_related_to_user,
    mine_membership_clause,
    resolve_mine_scope_for_user,
)
from foms.services.feature_flags import is_mobile_v2_shell, resolve_shell_variant_cached
from foms.services.request_utils import get_search_query_arg
from models import Order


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
        mine_clause = mine_membership_clause(build_mine_sql_filter(current_user, scope=mine_scope))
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
