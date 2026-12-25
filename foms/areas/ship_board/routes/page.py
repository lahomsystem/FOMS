"""출고 일정판 화면의 주소."""

import datetime
import hashlib
import json
import time
from urllib.parse import quote

from flask import g, make_response, render_template, request, url_for
from sqlalchemy import or_
from sqlalchemy.orm import load_only, selectinload

from foms.areas.ship_assign.service.change_alerts import (
    build_shipment_change_banner,
    collect_shipment_change_alerts,
)
from foms.areas.ship_assign.service.order_days import (
    _normalize_worker_name,
    extract_dashboard_target_dates,
    is_as_order,
    shipment_as_visit_condition,
    visible_items_for_dates,
)
from foms.areas.ship_assign.service.separate_install import (
    judge_order,
    known_names,
    row_names_sd,
    row_shows_main,
    separate_map,
)
from foms.areas.ship_board.queries.panel import (
    _SHIPMENT_ROW_COLUMNS,
    _erp_order_search_filter,
    _hydrate_structured_data,
    _partner_pending_orders,
    _preload_schedule_dates,
    _shipment_dashboard_order_scope,
)
from foms.areas.ship_board.schemas.filters import parse_shipment_dashboard_filters
from foms.areas.ship_board.service.balance_badge import balance_paid, sees_balance
from foms.areas.ship_board.service.day_sheet import build_tablet_day_sheet, pc_card_rows
from foms.areas.ship_board.service.list_download import (
    build_shipment_xlsx,
    export_file_names,
)
from foms.areas.ship_board.service.page_parts import (
    _date_span,
    _panel_off_names,
    _pick_shipment_search_focus_date,
    _ship_phone_v2_on,
)
from foms.areas.ship_board.service.phone_scope import VIEW_MINE, phone_scope
from foms.areas.ship_board.service.phone_scope import table_args as phone_table_args
from foms.areas.ship_board.service.phone_sheet import _is_installer
from foms.areas.ship_board.service.phone_view import (
    build_ship_phone,
    hide_balance,
    hide_outsource,
    search_pairs,
)
from foms.areas.ship_board.service.read_model import (
    compute_shipment_derived_template_payloads,
    compute_shipment_panel_aggregates,
    day_worker_names,
    our_spec_units,
)
from foms.areas.ship_board.service.readiness import attach_ship_readiness
from foms.areas.ship_board.service.request_board import build_request_board
from foms.areas.ship_board.service.rows import (
    attach_shipment_row_kinds,
    attach_shipment_separate,
    drop_sales_delivery_as_rows,
    enrich_shipment_rows,
    sort_shipment_rows,
)
from foms.areas.ship_board.service.team_groups import _compute_shipment_team_group_meta
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.auth.freelancer_lists import (
    freelancer_mine_sql_filter,
    is_list_freelancer,
)
from foms.services.auth.freelancer_lists import (
    list_user_visibility_fingerprint as _shipment_user_visibility_fingerprint,
)
from foms.services.common.business_calendar import get_holidays_kr
from foms.services.common.dashboard_cache import (
    TTL_PANEL_ROWS,
    build_dashboard_cache_key,
    get_or_compute_dashboard_slice,
)
from foms.services.common.ept_b7_profile import apply_ept_b7_render_headers
from foms.services.common.erp_shell_http import (
    apply_erp_shell_fragment_headers,
    wants_erp_shell_tab_body,
)
from foms.services.common.geocode_config import KAKAO_JS_API_KEY
from foms.services.common.partner_order_filter import (
    partner_filter_value,
    partner_order_clause,
)
from foms.services.erp_display import apply_erp_display_fields_to_orders, get_today_kst
from foms.services.erp_permissions import (
    can_edit_construction_schedule,
    can_edit_erp,
    can_edit_shipment,
    is_order_related_to_user,
)
from foms.services.erp_shipment_settings import (
    load_erp_shipment_settings,
    normalize_erp_shipment_workers,
    normalize_separate_installers,
)
from foms.services.feature_flags import (
    is_mobile_v2_shell,
    resolve_shell_variant_cached,
    wants_wide_viewport_surfaces,
)
from foms.services.partners.payments import unpaid_order_ids
from foms.services.partners.schedule_request import shipment_pending_requests
from foms.services.production.inspect_photo_field import attach_row_counts
from foms.services.shipment.remake_board import (
    attach_remake_visit_text,
    build_remake_board,
)
from foms.services.shipment.remake_board import (
    kind_condition as remake_kind_condition,
)
from models import Order, OrderScheduleDate


@login_required
def erp_shipment_dashboard():
    """ERP Order - 출고 대시보드 (날짜별 순수 시공 건수, AS 제외, 출고일지 스타일)"""
    db = get_db()
    current_user = getattr(g, 'current_user', None)
    today_kst = get_today_kst()
    today_date = today_kst.strftime('%Y-%m-%d')
    # Batch 3: request.args 파싱·range/single-day 파생·is_construction/mine_only는
    # parse_shipment_dashboard_filters로 분리(동작 보존). 아래는 다운스트림 호환 로컬 바인딩.
    _sf = parse_shipment_dashboard_filters(request, current_user, today_kst)
    search_q = _sf.search_q
    date_from = _sf.date_from
    date_to = _sf.date_to
    is_construction = _sf.is_construction
    mine_only = _sf.mine_only
    use_range = _sf.use_range
    use_single_day = _sf.use_single_day
    selected_date = _sf.selected_date
    user_locked_calendar_date = _sf.user_locked_calendar_date
    panel_range_start = today_kst.strftime('%Y-%m-%d')
    panel_range_end = (today_kst + datetime.timedelta(days=14)).strftime('%Y-%m-%d')

    # FCOMM-01(사용자 결정 2026-11-07): 켜진 프리랜서는 모든 조회의 바닥부터 연결 표의 내 주문만 — 검색 날짜 고르기 ·
    # 14일 패널 · 목록 · 협력사 희망일 주문이 모두 이 쿼리에서 나온다(아래 mine 강제 · is_order_related_to_user 와 겹친다).
    freelancer_viewer = is_list_freelancer(current_user)
    # 폰 새 화면 '내 주문 | 전체'(설계서 2026-12-03-mobile-shipment-my-schedule §4.3 · ④, 사장님 답 4) — 폰만.
    # 탭 값(ship_view)을 지금 mine_only 로 바꿔 넣어 패널 거르기 · 캐시 열쇠를 그대로 탄다('내 주문' 판정은 지금 그대로).
    # '내 주문'은 기간 보기(오늘 ~ 패널 끝)로 돌아 14일 패널에서 줄을 뽑는다(답 2 "2주만 보이기" — 추가 쿼리 없음).
    ship_phone_v2 = _ship_phone_v2_on(current_user, pc_table_only=request.args.get('ship_pc_table') == '1')
    phone_search = ship_phone_v2 and bool(search_q and search_q.strip())
    ship_scope = (
        phone_scope(current_user, freelancer=freelancer_viewer, global_mine=mine_only,
                    view_arg=request.args.get('ship_view'), day_arg=user_locked_calendar_date or use_range)
        if ship_phone_v2 else None
    )
    phone_mine_list = ship_scope is not None and ship_scope.view == VIEW_MINE and not phone_search
    if ship_scope is not None:
        mine_only = ship_scope.mine_only
    if phone_mine_list:
        date_from, date_to = panel_range_start, panel_range_end
        use_range, use_single_day = True, False
        selected_date = today_date

    partner_org = partner_filter_value(request)
    base_query = db.query(Order).filter(Order.active_filter(), partner_order_clause(partner_org))
    if freelancer_viewer:
        base_query = base_query.filter(*freelancer_mine_sql_filter(current_user))
    base_query = _erp_order_search_filter(base_query, search_q)

    scoped_for_search = base_query.filter(_shipment_dashboard_order_scope())
    # 폰 새 화면(③ 하루 출고표) — 검색은 날을 고르지 않고 맞는 일정을 날짜별로 모두 보인다(사장님 답 15, 쿼리 한 번).
    # 그래서 검색 날짜 고르기 · 검색 전용 목록 쿼리를 건너뛰고, 그날 표는 지금처럼 14일 패널에서 뽑는다.
    search_auto_date_applied = False
    if (
        search_q
        and search_q.strip()
        and not use_range
        and use_single_day
        and not user_locked_calendar_date
        and not phone_search
    ):
        picked = _pick_shipment_search_focus_date(scoped_for_search, today_kst)
        if picked:
            selected_date = picked
            search_auto_date_applied = True

    # 시공/출고 대시보드는 AS 및 시공 관련이므로 Order.status 필터를 적용
    panel_query = base_query.filter(_shipment_dashboard_order_scope())

    panel_query = panel_query.join(OrderScheduleDate, Order.id == OrderScheduleDate.order_id)
    panel_query = panel_query.filter(
        or_(
            shipment_as_visit_condition(OrderScheduleDate.kind),
            OrderScheduleDate.kind == 'construction',
            remake_kind_condition(OrderScheduleDate.kind),  # 재시공 재방문(스위치 꺼지면 거짓)
        ),
        OrderScheduleDate.date >= panel_range_start,
        OrderScheduleDate.date <= panel_range_end,
    ).distinct(Order.id)

    # Perf Fix2: panel_orders는 structured_data(64KB JSONB)를 load_only에서 제외해 light
    # 로드한다. 14일 패널 전량 역직렬화를 없애고, 실제 필요한 부분집합(선택 rows·집계
    # miss·mine_only·AS 파생)만 _hydrate_structured_data로 배치 주입한다. schedule_dates는
    # selectinload로 유지 → derive-from-panel 필터·집계 날짜는 DB 관계만 사용(structured_data 불필요).
    panel_orders = panel_query.options(
        load_only(*_SHIPMENT_ROW_COLUMNS),
        selectinload(Order.schedule_dates)
    ).order_by(Order.id.desc()).all()

    # 시공팀 또는 mine=1일 때만 목록/패널을 담당 주문으로 제한 (의도적 이중 필터: panel_orders + 아래 rows)
    # is_order_related_to_user는 structured_data가 필요하므로 이 분기 진입 시에만 panel 배치 하이드레이트.
    if mine_only and current_user:
        _hydrate_structured_data(db, panel_orders)
        panel_orders = [
            o for o in panel_orders
            if is_order_related_to_user(o, current_user)
        ]

    settings = load_erp_shipment_settings()
    worker_settings = normalize_erp_shipment_workers(settings.get('construction_workers', []))
    worker_name_map = {_normalize_worker_name(w['name']): w for w in worker_settings if w.get('name')}
    # 별도 시공(설계서 2026-12-03-separate-install-count) — 설정 '별도 시공' 상자 지도 · 설정이 아는 이름. 요청당 설정 한 번.
    sep_map = separate_map(settings)
    sep_known = known_names(settings)
    _sep_fp = hashlib.sha256(
        json.dumps(sorted(sep_map.items()), ensure_ascii=False).encode("utf-8")
    ).hexdigest()[:20]

    range_start = today_kst
    range_end = today_kst + datetime.timedelta(days=14)
    years = {range_start.year, range_end.year}
    holiday_dates = set()
    for y in years:
        holiday_dates |= get_holidays_kr(y)

    _agg_fp = {
        # 3 = 본 흐름이 열린 AS 주문의 시공일도 센다(schedule_row_kind), 4 = 도면 · 컨펌 단계 AS 주문도,
        # 5 = 그날 AS 줄 수(as_visit_counts — 날짜 단추 "10 · AS 3"), 6 = 별도 시공(separate_counts · 우리 자수만),
        # 7 = 제품별 시공자(품목마다 이름 — 인원 · 자수 셈이 그날 품목을 본다),
        # 8 = 본 시공자 칸(AS 를 받은 주문의 시공일은 시공 줄 · 본 시공자 이름 — 설계서 2026-12-15-as-main-installer-and-as-pay §2.3)
        "v": 11,  # 11 = 시공 못 마치고 AS 로 다시 가는 날은 AS 로(as_late_day), 9 = 재시공 재방문 날 표시, 10 = 날짜 단추 건수도 재방문 날을 센다(remake_board.KIND — 9 때는 안 셌다)
        "separate_fp": _sep_fp,
        "partner_org": partner_org,
        "user": _shipment_user_visibility_fingerprint(current_user),
        "filters": {
            "q": search_q,
            "mine_only": mine_only,
            "is_construction": bool(is_construction),
            "panel_range_start": panel_range_start,
            "panel_range_end": panel_range_end,
        },
        "panel_order_ids": sorted(o.id for o in panel_orders),
    }
    _agg_key = build_dashboard_cache_key("shipment", "panel_aggregates", _agg_fp)

    # Batch 3: panel aggregates compute는 compute_shipment_panel_aggregates(read-model)로 분리(동작 보존).
    # cache 키(_agg_key)·fingerprint(_agg_fp)·get_or_compute는 라우트가 유지 → cache hit/miss 불변.
    def _compute_shipment_aggregates():
        # 캐시 MISS일 때만 실행 → 이 경로에서만 panel 전량 structured_data가 필요하다.
        # HIT(핫패스)면 이 closure가 호출되지 않아 JSONB 로드 0.
        _hydrate_structured_data(db, panel_orders)
        return compute_shipment_panel_aggregates(
            panel_orders, range_start, range_end, worker_name_map, separate_map=sep_map
        )

    _agg_blob = get_or_compute_dashboard_slice(
        _agg_key,
        TTL_PANEL_ROWS,
        _compute_shipment_aggregates,
        page="shipment",
        slice_name="panel_aggregates",
    )
    construction_counts = _agg_blob["construction_counts"]
    as_visit_counts = _agg_blob["as_visit_counts"]
    separate_counts = dict(_agg_blob.get("separate_counts") or {})
    # 확정 대기 협력사 희망 시공일도 그날 시공 건수에 넣는다(캐시 밖 — 시공일 없는 주문이라 패널 집합에 없다).
    _panel_dates = [(range_start + datetime.timedelta(days=i)).isoformat()
                    for i in range((range_end - range_start).days + 1)]
    partner_pending = _partner_pending_orders(scoped_for_search, _panel_dates, current_user, mine_only)
    assigned_workers_by_date = {
        k: set(v) for k, v in _agg_blob["assigned_workers_by_date"].items()
    }
    spec_units_by_date = _agg_blob["spec_units_by_date"]
    _pending_separate: set[tuple[int, str]] = set()
    if partner_pending:
        # 자수(잔여 용량) · 배정 시공자도 우리 시공처럼 그날에 싣는다(사용자 결정 2026-10-29).
        # 별도 시공은 패널 집계와 같은 판정(설계서 2026-12-03-separate-install-count §7 2번 줄 · 답 "시공자 칸에 별도 이름이 있을 때만"):
        # 별도 줄은 시공 건수 대신 별도로 세고 자수 · 인원에 넣지 않는다, 같이 든 주문은 우리 품목 자수만.
        construction_counts = dict(construction_counts)
        spec_units_by_date = dict(spec_units_by_date)
        for _order, _day in partner_pending:
            _view = judge_order(_order, _day, sep_map)
            if not _view.counted:
                separate_counts[_day] = separate_counts.get(_day, 0) + 1
                _pending_separate.add((_order.id, _day))
                continue
            construction_counts[_day] = construction_counts.get(_day, 0) + 1
            spec_units_by_date[_day] = spec_units_by_date.get(_day, 0.0) + our_spec_units(_order, _day, _view)
            # 인원 = 그날 품목에 든 설정 시공자(제품별 시공자 §7 4번 줄 — 패널 집계와 같은 읽기).
            for _w in day_worker_names(_order, _day, _view):
                _wk = _normalize_worker_name(_w)
                if _wk in worker_name_map:
                    assigned_workers_by_date.setdefault(_day, set()).add(_wk)

    # 검색 시 광범위 일정 조회가 실패했을 때만 14일 패널 집계로 포커스 날짜 보조
    if (
        search_q
        and search_q.strip()
        and not use_range
        and use_single_day
        and not user_locked_calendar_date
        and not search_auto_date_applied
        and not phone_search
    ):
        # 출고 + 별도 > 0 인 날(설계서 2026-12-03-separate-install-count §7 6번 줄) — 별도 줄만 있는 날도 그 표가 보인다.
        dates_with_counts = [d for d in set(construction_counts) | set(separate_counts)
                             if construction_counts.get(d, 0) + separate_counts.get(d, 0) > 0]
        if dates_with_counts:
            today_d = today_kst  # datetime.date (get_today_kst)
            future_or_today = [
                d for d in dates_with_counts
                if datetime.datetime.strptime(d, '%Y-%m-%d').date() >= today_d
            ]
            past = [
                d for d in dates_with_counts
                if datetime.datetime.strptime(d, '%Y-%m-%d').date() < today_d
            ]
            if future_or_today:
                selected_date = min(future_or_today)
            else:
                selected_date = max(past)

    _ws_canon = json.dumps(worker_settings, sort_keys=True, ensure_ascii=False, default=str)
    _worker_settings_fp = hashlib.sha256(_ws_canon.encode("utf-8")).hexdigest()[:20]
    _derived_fp = {
        # 2 = 날짜 칸에 as_count(그날 AS 줄 수), 3 = separate_count(그날 별도 시공 줄 수), 4 = 제품별 시공자(그날 품목 이름)
        "v": 6,  # 5 = 재시공 재방문, 6 = AS 로 다시 가는 날은 AS 로
        "separate_fp": _sep_fp,
        "partner_org": partner_org,
        "user": _shipment_user_visibility_fingerprint(current_user),
        "filters": {
            "q": search_q,
            "mine_only": mine_only,
            "is_construction": bool(is_construction),
            "panel_range_start": panel_range_start,
            "panel_range_end": panel_range_end,
            "selected_date": selected_date,
            "date_from": date_from,
            "date_to": date_to,
            "use_range": use_range,
            "use_single_day": use_single_day,
        },
        "aggregates_key_suffix": _agg_key.rsplit(":", 1)[-1],
        "partner_pending": sorted((_day, _order.id, round(spec_units_by_date.get(_day, 0.0), 1),
                                   (_order.id, _day) in _pending_separate)
                                  for _order, _day in partner_pending),
        "worker_settings_fp": _worker_settings_fp,
    }
    _derived_key = build_dashboard_cache_key(
        "shipment", "shipment_panel_derived_template_payloads", _derived_fp
    )

    # Batch 3: derived 패널 stat 카드 compute는 compute_shipment_derived_template_payloads(read-model)로 분리(동작 보존).
    # cache 키(_derived_key)·fingerprint(_derived_fp)·get_or_compute는 라우트가 유지 → cache hit/miss 불변.
    _derived_blob = get_or_compute_dashboard_slice(
        _derived_key,
        TTL_PANEL_ROWS,
        lambda: compute_shipment_derived_template_payloads(
            range_start, range_end, holiday_dates, construction_counts,
            selected_date, worker_settings, assigned_workers_by_date, spec_units_by_date,
            as_visit_counts=as_visit_counts, separate_counts=separate_counts,
        ),
        page="shipment",
        slice_name="shipment_panel_derived_template_payloads",
    )
    construction_panel_dates = _derived_blob["construction_panel_dates"]
    remaining_panel_dates = _derived_blob["remaining_panel_dates"]

    # 패널 데이터에서 rows 추출 (쿼리 2회→1회 통합: panel_orders가 이미 14일치 + mine_only 필터 적용됨)
    # 검색 중에는 매칭이 14일 밖에 있어도 전체 rows 쿼리로 통합 (전체 검색 의미 유지)
    _derive_from_panel = False
    _search_active = bool(search_q and search_q.strip()) and not phone_search
    if not _search_active:
        if use_single_day and panel_range_start <= selected_date <= panel_range_end:
            _derive_from_panel = True
        elif use_range and date_from >= panel_range_start and date_to <= panel_range_end:
            _derive_from_panel = True

    if _derive_from_panel:
        # AS 주문은 as_visit 스케줄이 없으면 extract_as_visit_dates가 structured_data로
        # 폴백하므로(N+1 방지) 파생 필터 전에 AS 주문만 배치 하이드레이트. 비AS는
        # schedule_dates(DB 관계)만 쓰므로 structured_data 불필요.
        _hydrate_structured_data(db, [o for o in panel_orders if is_as_order(o)])
        if use_single_day:
            rows = [o for o in panel_orders
                    if selected_date in {str(d) for d in extract_dashboard_target_dates(o)}]
        else:
            rows = [o for o in panel_orders
                    if any(date_from <= str(d) <= date_to
                           for d in extract_dashboard_target_dates(o))]
    else:
        # Edge case: 패널 범위(14일) 밖 날짜 → 별도 쿼리 (fallback)
        rows_query = base_query.filter(_shipment_dashboard_order_scope())
        if use_range or use_single_day:
            rows_query = rows_query.join(OrderScheduleDate, Order.id == OrderScheduleDate.order_id)
            rows_query = rows_query.filter(
                or_(
                    shipment_as_visit_condition(OrderScheduleDate.kind),
                    OrderScheduleDate.kind == 'construction',
                    remake_kind_condition(OrderScheduleDate.kind),
                )
            )
            if use_range:
                rows_query = rows_query.filter(OrderScheduleDate.date >= date_from, OrderScheduleDate.date <= date_to)
            elif use_single_day:
                rows_query = rows_query.filter(OrderScheduleDate.date == selected_date)
            rows_query = rows_query.distinct(Order.id)
        rows_query = rows_query.options(
            load_only(*_SHIPMENT_ROW_COLUMNS, Order.structured_data),
            selectinload(Order.schedule_dates)
        ).order_by(Order.id.desc()).limit(500)
        rows = rows_query.all()
        if mine_only and current_user:
            rows = [
                r for r in rows
                if is_order_related_to_user(r, current_user)
            ]
    # 확정 대기 협력사 희망 시공일도 그날 목록에 넣는다 — 자수 · 팀 합계 · KPI 가 rows 에서 같이 따라온다
    # (사용자 결정 2026-10-29). 우리 시공 일정 행이 없어 위 패널/일정 조인에는 안 잡힌다.
    _row_pending: list[tuple] = []
    _row_ids: set[int] = set()
    if use_single_day or use_range:
        _row_dates = [selected_date] if use_single_day else _date_span(date_from, date_to)
        if set(_row_dates) <= set(_panel_dates):
            _row_pending = [(o, d) for o, d in partner_pending if d in _row_dates]
        else:
            _row_pending = _partner_pending_orders(scoped_for_search, _row_dates, current_user, mine_only)
        _row_ids = {r.id for r in rows}
        rows = rows + [o for o, _d in _row_pending if o.id not in _row_ids]
    rows = rows[:300]

    # 렌더되는 rows(≤300)만 structured_data 배치 주입. derive-from-panel 경로의 rows는
    # light(structured_data deferred)이고, fallback rows_query 경로는 이미 로드돼 있어
    # 헤더의 unloaded 검사로 이중 로드가 방지된다. 이후 enrich/display/kpi/정렬/모바일큐가
    # 안전하게 structured_data에 접근한다.
    _hydrate_structured_data(db, rows)

    # 품목별 시공일 필터: 행은 주문 단위 날짜(합집합)로 떴어도, 제품/규격 셀과 자수는
    # 선택 날짜에 실제 출고되는 품목만 보여야 한다. 날짜 판정은 헬퍼 1곳에만 두고
    # 결과 리스트를 행에 부착한다(템플릿·KPI·팀 합계가 같은 리스트를 공유).
    for r in rows:
        r.shipment_visible_items = visible_items_for_dates(
            r,
            target_date=selected_date if use_single_day else None,
            date_from=date_from if use_range else None,
            date_to=date_to if use_range else None,
        )
    # 그날(기간) 줄 종류 — 본 흐름이 열린 AS 주문의 시공일 줄은 시공 줄, 같은 날 AS 방문도 있으면 "AS 방문도".
    # 정렬 · PC 표 · 하루치 출고표 · 폰 화면이 줄에 붙은 이 값을 읽는다.
    _preload_schedule_dates(db, rows)
    attach_shipment_row_kinds(
        rows,
        target_date=selected_date if use_single_day else None,
        date_from=date_from if use_range else None,
        date_to=date_to if use_range else None,
    )
    attach_remake_visit_text(  # 그날 재시공 재방문 줄 — '재시공 방문'(사장님 "맨 위 재시공 묶음" · 그날 표에도)
        rows,
        target_date=selected_date if use_single_day else None,
        date_from=date_from if use_range else None,
        date_to=date_to if use_range else None,
    )
    rows = drop_sales_delivery_as_rows(rows)  # 옛 AS 주문의 시공일 AS 줄까지 영업/택배 전달 건은 뺀다(사장님 2026-12-16)
    # 그날(기간) 별도 시공 판정 — 줄에 한 번 붙이고 표 · 하루치 출고표 · 폰 화면 · 이미지 저장이 이 값만 읽는다(쿼리 0,
    # 설계서 2026-12-03-separate-install-count §7 끝). 기간 보기는 judge_span(§4.2 끝 제안).
    attach_shipment_separate(
        rows, sep_map=sep_map, known=sep_known, today=today_kst,
        target_date=selected_date if use_single_day else None,
        date_from=date_from if use_range else None,
        date_to=date_to if use_range else None,
    )
    # 표 시공자 칸 글 — 시공 줄은 본 시공자, AS 줄은 지금 시공자 칸(설계서 2026-12-15-as-main-installer-and-as-pay §2.3).
    # 본 시공자를 보이는 줄은 칸 글을 고치지 않는다(고치면 지금 시공자 칸이 본 시공자 이름으로 덮인다).
    for r in rows:
        _row_sd = row_names_sd(r)
        r.ship_row_workers = [str(w).strip() for w in ((_row_sd.get('shipment') or {}).get('construction_workers') or [])
                              if str(w or '').strip()]
        r.ship_row_main = row_shows_main(r)

    enrich_shipment_rows(rows)
    if freelancer_viewer:
        # AS 추천 연결(추천 취소 단추)은 기준 출고 주문 번호(남의 주문일 수 있다)를 싣고, 추천 API 는 닫혀 있다.
        for r in rows:
            r.shipment_as_recommendation_link = None
    # 협력사 주문 "입금 대기"(설계서 2026-11-03-partner-statement §5.7) — 발행 명세서만큼 다 받지 못했으면 표시만(막지 않음).
    _unpaid = unpaid_order_ids(db, [r.id for r in rows if getattr(r, 'partner_org_id', None)])
    for r in rows:
        r.partner_payment_pending = r.id in _unpaid
        r.balance_paid = balance_paid(r, current_user)  # '잔금 완료' 배지 — 볼 수 없는 사람은 None(쿼리 0)

    apply_erp_display_fields_to_orders(rows)

    sort_shipment_rows(rows, target_date=selected_date if use_single_day else None)

    # 폰(모바일 셸 · 터치 + 992 미만 창)엔 PC 출고 표면(.erp-shipment-desktop-shell 안 필터 · 날짜 패널 · 변경 배너 ·
    # 협력사 판 · PC 표)을 그리지 않는다 — 셸 CSS(foms-shipment-mobile.css 의 max-width 991.98px)가 그 표면째 숨겨
    # 폰 세로 · 가로 모두 안 보인다. 표는 폰 [저장](image-export.js)이 그 줄을 읽어 그림을 만들 때만 필요해, 자리표의
    # 주소(ship_pc_table=1)로 그때 받아 끼운다 — 서버는 그 값이면 창 구간과 무관하게 다 그린다(AS as_pc_table 선례).
    # 창이 992 이상이 되면 넓은 창 표식(wide_surface_omitted_marker.html)이 화면을 다시 받는다. 판정 · 표 줄 키는 아래.
    mobile_v2_active = is_mobile_v2_shell(
        resolve_shell_variant_cached(current_user.id if current_user else None)
    )
    ship_force_pc_table = request.args.get('ship_pc_table') == '1'
    ship_omit_pc_table = mobile_v2_active and not wants_wide_viewport_surfaces() and not ship_force_pc_table
    # PC 출고표 '준비' 칸 · 줄 왼쪽 띠(설계서 2026-12-03-mobile-shipment-my-schedule §4.4 · ② 단계) — PC 표에만.
    # 판정은 이미 읽은 줄 칸에서(쿼리 0). 폰(PC 표 생략)은 붙이지 않는다.
    # 캐시 두 조각(panel_aggregates · derived)은 날짜 칸 숫자만 담고 이 값을 담지 않아 지문에 넣지 않는다.
    ship_ready_col = not ship_omit_pc_table
    # 폰 새 화면(③)도 같은 판정을 줄에 붙인다(배지 · 왼쪽 띠 · 요약 줄 — 쿼리 0).
    if ship_ready_col or ship_phone_v2:
        attach_ship_readiness(
            rows, today=today_kst,
            target_date=selected_date if use_single_day else None,
            date_from=date_from if use_range else None,
            date_to=date_to if use_range else None,
        )

    # ── 시공일 변경 알림(T4/T5) — 정렬 **후**, 캐시 **밖**.
    # 캐시 밖인 이유: 위 두 슬라이스(panel_aggregates / shipment_panel_derived_template_payloads)
    # 는 TTL 300s 라 여기에 넣으면 확인(ack) 직후에도 최대 5분간 stale 경고가 남는다
    # (생산 칸반 선례가 명시적으로 캐시 밖에 뒀다 — 스펙 §4.1).
    # 정렬 후인 이유: 배너 칩 순서가 화면 목록 순서와 같아야 점프가 자연스럽다.
    # 비용은 렌더되는 행(≤300)에 대한 **배치 1쿼리**뿐이다(N+1 금지 · fragment TTFB 예산 291ms
    # 상향 금지 — 스펙 §6). 배너는 그 결과에서 순수 파생이라 추가 쿼리가 없다.
    # 배지 · 배너는 PC 표 · 태블릿 하루치 출고표에만 있다 — 폰(PC 표 생략)엔 조회하지 않는다.
    _shipment_change_alerts = (
        {} if ship_omit_pc_table
        else collect_shipment_change_alerts(db, rows, getattr(current_user, 'id', None))
    )
    shipment_change_banner = build_shipment_change_banner(rows, _shipment_change_alerts)
    for r in rows:
        # 행 배지는 공유 매크로가 r.shipment_change_alerts 만 읽는다(shipment_visible_items 와
        # 같은 행 부착 패턴 — PC 테이블·태블릿 그리드가 dict 조회 없이 같은 값을 본다).
        r.shipment_change_alerts = (_shipment_change_alerts.get(r.id) or {}).get('alerts') or []

    # 태블릿 가로 하루치 출고표(시공자 묶음 · 이름판 사람별 집계) — 이미 있는 rows · 설정만 쓴다(추가 쿼리 0).
    # 소비처(tablet_ship_grid.html · 위 줄 '시공자 없음' 알약)는 둘 다 `wide_viewport_surfaces or not erp_mobile_v2_enabled`
    # 게이트 안이라 모바일 셸 폰(터치 + 992 미만 창)엔 안 만든다.
    tablet_day_sheet = (
        build_tablet_day_sheet(
            rows, worker_settings, selected_date if use_single_day else None,
            as_technicians=settings.get('as_technicians'), separate=True,
            # 이름판 '별도 시공' 묶음(설계서 2026-12-03-separate-install-count §8.1 '이름판') — 별도 상자 이름에 sep 표식.
            separate_installers=normalize_separate_installers(settings.get('separate_installers')),
        )
        if wants_wide_viewport_surfaces() or not mobile_v2_active or not ship_omit_pc_table
        else None
    )
    # PC 표 안쪽 카드 모양(설계서 2026-11-23-pc-shipment-card-table) — 같은 묶음 순서 · 번호 · 사람 색을 줄에 붙인다.
    # 폰(PC 표 생략)엔 만들지 않는다. rows 순서는 그대로 둔다(배너 · 폰 AS 추천 키가 쓴다).
    _pc_card_rows = [] if ship_omit_pc_table else pc_card_rows(tablet_day_sheet)
    # 팀 묶음 머리(합계 · 잔여)는 PC 표 줄 사이에만 그린다.
    shipment_team_group_meta = {} if ship_omit_pc_table else _compute_shipment_team_group_meta(rows, worker_settings,
                                                                                               tablet_day_sheet)
    # 폰 [AS 추천](shipment-dashboard.js collectTargetOrderIds)은 PC 표 줄에서 주문 번호를 읽었다 — 표가 없으면 이 키로
    # 같은 순서를 만든다: [주문 번호, 첫 시공자, 담당자] = 표 줄의 data-order-id · 시공자 칸 첫 값 · data-manager.
    # 이 키는 AS **상태** 주문을 뺀다(추천 API 가 AS 상태 주문을 기준에서 버린다 — recommendations._is_valid_shipment_target).
    # PC 표는 줄 종류(data-as)로 빼므로 본 흐름이 열린 AS 주문의 시공 줄이 PC 요청에는 들지만 서버가 같은 주문을 버려 결과는 같다.
    # 별도 시공 줄도 표 · 이 키 모두 그대로 보내고 추천 API 가 기준에서 뺀다(recommendations._is_separate_line — 사장님 12-03 답).
    # 폰 '내 주문' 화면엔 [AS추천]이 없다([전체] 머리에만 — 설계서 §4.2) — 2주치 줄로 키를 만들지 않는다.
    ship_as_rec_rows = []
    if ship_omit_pc_table and can_edit_shipment(current_user) and not freelancer_viewer and not phone_mine_list:
        for r in rows:
            if is_as_order(r):
                continue
            _sd = r.structured_data if isinstance(r.structured_data, dict) else {}
            _workers = (_sd.get('shipment') or {}).get('construction_workers') or []
            _first = next((str(w).strip() for w in _workers if str(w or '').strip()), '')
            ship_as_rec_rows.append([r.id, _first, r.manager_name or ''])
    _pc_table_args = {
        k: v for k, v in request.args.items(multi=False) if k not in ('ship_pc_table', 'foms_shell', 'view')
    }
    if ship_scope is not None and (ship_scope.tabs or ship_scope.view == VIEW_MINE):
        # 폰 [저장] — '내 주문' 화면은 오늘 하루, '전체'는 보는 날 그대로 · 탭과 같은 범위(사장님 답 13 "오늘 전체 출고표").
        _pc_table_args = phone_table_args(ship_scope, _pc_table_args, today=today_date)
    ship_pc_table_src = url_for(
        'erp_shipment_page.erp_shipment_dashboard', **_pc_table_args, ship_pc_table='1', foms_shell='fragment'
    )

    # 폰 새 화면(③)은 카드 빌더(첨부 · 미리보기 · 타임라인 · 담당 이름 배치)를 부르지 않는다 — 줄은 순수 함수가 만들고
    # 세부는 줄을 누를 때 받는다(설계서 §3 쿼리 표 "폰은 오히려 준다").
    ship_phone = None
    if ship_phone_v2:
        ship_phone = build_ship_phone(
            rows=rows, search_q=search_q, selected_date=selected_date,
            date_range=(date_from, date_to) if use_range else None, today=today_kst,
            worker_settings=worker_settings, settings=settings, sep_map=sep_map, known=sep_known,
            search=lambda: search_pairs(scoped_for_search, today=today_kst, columns=_SHIPMENT_ROW_COLUMNS),
            preload=lambda orders: _preload_schedule_dates(db, orders),
            mine_user=current_user if (mine_only and current_user and not freelancer_viewer) else None,
            scope=ship_scope,
            # 시공일 없는 협력사 주문(희망일) — '내 주문' 화면이 그날 줄로 편다(일정 줄을 읽지 않게 따로 넘긴다).
            pending=[(o, d) for o, d in _row_pending if o.id not in _row_ids] if phone_mine_list else (),
        )
        if _is_installer(current_user):  # 기사님 목록 줄엔 외주 시공 표시를 뺀다(세부 창은 그대로 — 사장님 2026-12-11)
            hide_outsource(ship_phone)
        if not sees_balance(current_user):
            hide_balance(ship_phone)
        attach_row_counts(db, ship_phone, current_user, selected_date)  # 줄마다 검수 사진 장수

    # 엑셀 내려받기(사장님 2026-12-21) — 화면 출고 표와 같은 줄 · 같은 순서로 일자 · 대리점 · 현장 주소 · 고객 연락처.
    if request.args.get('export') == 'xlsx':
        return _shipment_xlsx_response(
            _pc_card_rows or rows, selected_date if use_single_day else None,
            (date_from, date_to) if use_range else None, dict(_row_pending),
        )

    # 협력사 희망일 판은 회사 전체 확정 대기 협력사 주문 · 최근 정한 기록 · 회사 잔여 용량을 싣는다 — 프리랜서는 끈다.
    # 내 주문이 확정 대기면 위 목록 줄(partner_request_text)에 그대로 보인다.
    # 판은 PC 표면(.erp-shipment-desktop-shell) 안 · 태블릿 위 줄 단추에만 있다 — 폰(PC 표 생략)엔 만들지 않는다.
    _pending_requests = [] if (freelancer_viewer or ship_omit_pc_table) else shipment_pending_requests(db)
    template_name = (
        'shipment/partials/dashboard_fragment.html'
        if wants_erp_shell_tab_body(request)
        else 'shipment/dashboard.html'
    )
    _t0 = time.perf_counter()
    _body = render_template(
        template_name,
        selected_date=selected_date,
        search_q=search_q,
        date_from=date_from,
        date_to=date_to,
        use_date_range=use_range,
        rows=rows,
        construction_panel_dates=construction_panel_dates,
        ship_off_names=_panel_off_names(worker_settings, construction_panel_dates),
        remaining_panel_dates=remaining_panel_dates,
        today_date=today_date,
        can_edit_erp=can_edit_erp(current_user),
        # 출고 배정 · 시공시간 · AS 추천 편집 칸(D31 — 관리자 · CS · 출고팀, 영업팀은 보기만). 저장 API 문지기와 같은 함수.
        can_edit_shipment=can_edit_shipment(current_user),
        # 주문 수정 링크 · 시공일 변경 [확인] — 주문 편집 팀 판정 그대로(시공팀 제외, 출고 배정 권한과 따로).
        can_edit_order_here=bool(can_edit_erp(current_user)) and not is_construction,
        erp_mine_only=mine_only,
        is_construction_team=is_construction,
        tablet_day_sheet=tablet_day_sheet,
        pc_card_rows=_pc_card_rows,
        shipment_team_group_meta=shipment_team_group_meta,
        # 상단 배너 요약({count, chips, overflow}). 행 배지는 r.shipment_change_alerts.
        shipment_change_banner=shipment_change_banner,
        # 협력사 희망 시공일 · 확정 대기(우리 시공일 없는 협력사 주문 — 출고 담당자가 정한다).
        partner_pending_requests=_pending_requests,
        # 협력사 희망 2주 판(설계서 2026-11-04-shipment-partner-request-board) — 날짜 칸은 위 잔여 패널 값 그대로.
        partner_request_board=(
            None if (freelancer_viewer or ship_omit_pc_table)
            else build_request_board(db, _pending_requests, partner_pending, remaining_panel_dates, today_kst)
        ),
        can_set_construction_schedule=can_edit_construction_schedule(current_user),
        # 켜진 프리랜서 — 회사 전체로 세는 칸(날짜별 잔여 시공 · 잔여 자수 띠) · AS 일정 추천 · 출고 설정 링크를 숨긴다.
        shipment_freelancer_view=freelancer_viewer,
        # AS 일정추천 모달의 기준↔AS 지도(#scheduleMapContainer[data-kakao-js-key]).
        # fragment/full 두 템플릿이 같은 컨텍스트를 받으므로 여기 1곳이면 된다.
        kakao_js_key=KAKAO_JS_API_KEY,
        # 폰 PC 표 생략 · 늦게 받기(위 판정) — 자리표 주소와 [AS 추천] 줄 키.
        ship_omit_pc_table=ship_omit_pc_table,
        ship_pc_table_src=ship_pc_table_src,
        # [엑셀 저장] — 지금 보는 날짜 · 검색 그대로 받는다(셸 조각 · 표 조각 표식은 뺀다).
        ship_xlsx_url=url_for(
            'erp_shipment_page.erp_shipment_dashboard',
            **{k: v for k, v in request.args.items(multi=False)
               if k not in ('ship_pc_table', 'foms_shell', 'view', 'export')},
            export='xlsx',
        ),
        ship_as_rec_rows=ship_as_rec_rows,
        # PC 출고표 '준비' 칸 — 줄마다 r.ship_ready.
        ship_ready_col=ship_ready_col,
        # 폰 새 화면(③ 하루 출고표 · 검색 결과) 자료 — 폰 요청만, 그 밖 None.
        ship_phone=ship_phone,
        # 맨 위 재시공 묶음(사장님 "맨 위 재시공 묶음") — 스위치 · PC 표면만, 프리랜서는 끈다.
        remake_board=(None if (freelancer_viewer or ship_omit_pc_table)
                      else build_remake_board(db, [w.get('name') for w in worker_settings])),
    )
    _render_ms = (time.perf_counter() - _t0) * 1000.0
    response = make_response(_body)
    apply_erp_shell_fragment_headers(response, request)
    apply_ept_b7_render_headers(response, route_id="erp_shipment_dashboard", render_ms=_render_ms)
    return response


def _shipment_xlsx_response(rows: list, day: str | None, span: tuple | None, pending_days: dict):
    """출고 엑셀 응답. 기간 보기면 줄마다 기간 안 첫 일정 날(협력사 확정 대기 줄은 희망일)."""
    def _day_of(order) -> str:
        if day:
            return day
        lo, hi = span or ('', '')
        dates = sorted(str(d) for d in extract_dashboard_target_dates(order) if lo <= str(d) <= hi)
        return dates[0] if dates else str(pending_days.get(order, '') or lo)

    if day:
        korean, ascii_name = export_file_names(day)
    else:
        korean, ascii_name = export_file_names(*(span or ('', '')))
    response = make_response(build_shipment_xlsx(rows, _day_of))
    response.mimetype = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    response.headers['Content-Disposition'] = (
        f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(korean, safe='')}"
    )
    response.headers['Cache-Control'] = 'private, no-store'
    return response


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "erp_shipment_page.erp_shipment_dashboard": erp_shipment_dashboard,
}
