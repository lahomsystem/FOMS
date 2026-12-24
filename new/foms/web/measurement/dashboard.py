"""
ERP 실측 대시보드 페이지 (canonical: foms.web.measurement.dashboard)
erp.py에서 분리: /erp/measurement
"""
from flask import Blueprint, make_response, render_template, request, redirect, url_for, g
from db import get_db
from models import Order, OrderScheduleDate
from foms.web.auth import login_required
import datetime
import logging
import time
from datetime import timedelta
from sqlalchemy import or_, and_

from foms.services.orders import regional_auto_share
from foms.services.common.ept_b7_profile import apply_ept_b7_render_headers, phase
from foms.services.common.address_region import address_region
from foms.services.common.erp_mine_filter import erp_mine_only_from_request
from foms.services.common.partner_order_filter import partner_filter_value, partner_order_clause
from foms.services.measurement.drawing_transfer_cta import build_drawing_transfer_ctas
from foms.services.orders.complete_path_policy import build_complete_ctas
from foms.services.orders.order_mutation_policy import POLICY_REGISTRY, evaluate_policy
from foms.services.orders.order_flag_permissions import can_toggle_order_flags
from foms.services.orders.regional_missing_orders import MISSING_ORDERS_RETURN_TO, visible_missing_regional_orders
from foms.services.orders.state_axes import read_main_stage
from foms.services.measurement.manager_color import load_manager_color_slots
from foms.services.measurement.site_memo import build_site_memo
from foms.services.measurement.same_day_mark import load_same_day_marks
from foms.services.measurement.visit_check import (
    build_measurement_glance_groups,
    is_visit_marked,
    normalize_visit_date,
)
from foms.services.erp_permissions import (
    build_mine_sql_filter,
    mine_membership_clause,
    can_edit_erp,
)
from foms.services.erp_display import (
    _ensure_dict,  # noqa: F401  # 시험이 모듈 속성으로 꺼내 쓴다
    _normalize_date_to_yyyymmdd,  # noqa: F401  # 시험이 모듈 속성으로 꺼내 쓴다
    apply_erp_display_fields_to_orders,
    get_today_kst,
    normalize_manager_name,
    self_measurement_four_checks_done,  # noqa: F401  # 시험이 모듈 속성으로 꺼내 쓴다
)
from foms.services.erp_shipment_settings import load_erp_shipment_settings
from foms.services.measurement_manager_colors import build_measurement_manager_color_map
from foms.services.measurement_dates import extract_all_measurement_dates  # noqa: F401  # 시험이 모듈 속성으로 꺼내 쓴다
from foms.services.orders.status_constants import (
    METRO_BOARD_STATUS,
    SELF_BOARD_STATUS,
    STATUS,
)
from foms.services.common.dashboard_cache import (
    TTL_PANEL_ROWS,
    TTL_PAYLOAD_ASSEMBLY,
    build_dashboard_cache_key,
    format_slice_observations,
    get_or_compute_dashboard_slice,
)
from foms.services.common.erp_shell_http import (
    apply_erp_shell_fragment_headers,
    wants_erp_shell_tab_body,
)
from foms.services.measurement_dashboard_filters import parse_measurement_dashboard_filters
from foms.services.measurement_read_model import (
    MEASUREMENT_MAIN_DISPLAY_CAP,
    apply_measurement_dashboard_order_scope,
    compute_measurement_panel_assembly,
    compute_measurement_product_items_build,
    compute_measurement_main_rows_blob,
    hydrate_measurement_main_rows,
)
from foms.services.erp_dashboard_search import (
    LEGACY_DASHBOARD_ORDER_LIMIT,
    apply_legacy_dashboard_search_filter,
    erp_measurement_main_search_predicate,
)
from foms.services.orders.sales_delivery_map import build_sales_delivery_by_ref
from foms.services.orders.sales_delivery_staff import assignable_manager_names
from foms.services.auth.partner_scope import partner_mark_name
from foms.services.auth.freelancer_lists import (
    is_list_freelancer,
    list_user_visibility_fingerprint as _measurement_user_visibility_fingerprint,
)
from foms.services.integrations.naver_commerce.constants import SOURCE_MARKER
from foms.services.orders.manager_names import order_manager_match_names
from foms.services.feature_flags import (
    is_mobile_v2_shell,
    is_naver_bulk_dispatch_enabled,
    resolve_shell_variant_cached,
    wants_mobile_width_surfaces,
    wants_wide_viewport_surfaces,
)

erp_measurement_dashboard_bp = Blueprint(
    'erp_measurement_dashboard', __name__, url_prefix='/erp'
)

# 동행 전달(AS 영업/택배 → 실측 일정 배정) 역방향 맵 로드 상한.
# 넘으면 화면이 "일부가 빠졌다"고 공시한다(대시보드 캡 공시 규약, 스펙 §4.2).
MEASUREMENT_SALES_DELIVERY_CAP = 300


def _erp_order_search_filter(query, q):
    """고객·담당자·주소 + ERP Beta structured_data blob (전화 제외)."""
    if not q or not q.strip():
        return query
    term = f'%{q.strip()}%'
    return query.filter(erp_measurement_main_search_predicate(term))


def _naver_dispatch_preview(selected_date: str, today_date: str) -> dict:
    """그 날짜의 네이버 발송 상황 — **보는 날짜 그대로** 채운다.

    처음에는 오늘만 채웠다. 다른 날짜를 보는 중에 "오늘 실측한 네이버 건"을 띄우면 화면이
    거짓말을 하고, 실행 버튼이 붙으면 더 나쁘다 — 옆에 다른 날짜 목록을 두고 오늘 것을
    보내게 된다. 그런데 그 규율이 **지난 날 빠진 건을 통째로 감췄다**: 수집분이 주문에 안
    붙으면 그 날 발송 대상에 아예 안 잡히는데(2026-09-01 천화진), 지난 날짜를 열어도
    화면이 아무 말을 안 했다. 운영 잔량 21묶음 중 대부분이 **실측일이 이미 지난** 건이다.

    그래서 값은 보는 날짜로 채우고, **불가역 조작만 오늘로 잠근다**(``is_today``).
    거짓말을 막던 것은 날짜 자체가 아니라 그 버튼이었다.

    값 조립은 :func:`bulk_dispatch.build_preview` 가 한다(워크벤치와 **같은 함수**).

    Args:
        selected_date: 지금 화면이 보고 있는 날짜(``YYYY-MM-DD``).
        today_date: 오늘(KST) 날짜 문자열.

    Returns:
        띠 렌더 값 + ``is_today``. 그 날 볼 것이 없으면 ``show`` 가 거짓이라 안 뜬다.
    """
    from foms.services.integrations.naver_commerce.bulk_dispatch import build_preview

    on_date = selected_date or today_date
    preview = build_preview(get_db(), on_date=on_date)
    preview["is_today"] = on_date == today_date
    return preview


def _build_panel_delivery_counts(
    db, by_ref: dict, range_start_str: str, range_end_str: str, partner_org: str = ''
) -> dict[str, int]:
    """날짜 패널 카드에 붙일 ``전달 N`` — 그 날짜에 실측이 잡힌 주문들의 전달 건수 합.

    날짜 패널 카운트는 60일 base 캐시 슬라이스(``measurement_panel_assembly``)가
    들고 있는데, 전달 배정은 AS 탭에서 수시로 바뀐다. 캐시 키에 전달 맵을 섞으면
    배정 한 번에 패널 캐시가 통째로 갈리므로(스펙 §6.2), 배지는 **렌더 시점 조인**
    으로만 붙인다.

    JSONB 역질의·N+1 금지: 기준 실측 주문 id 집합(최대 cap 건)을 ``in_`` 배치
    **1회**로 조회해 파이썬에서 날짜별로 합산한다.

    Args:
        db: 요청 스코프 DB 세션.
        by_ref: ``build_sales_delivery_by_ref`` 의 ``by_ref``(실측 주문 id -> 전달 item 목록).
        range_start_str: 패널 창 시작일(``YYYY-MM-DD``).
        range_end_str: 패널 창 종료일(``YYYY-MM-DD``).

    Returns:
        ``{'YYYY-MM-DD': 전달 건수}``. 전달 배정이 없으면 빈 dict.
    """
    if not by_ref:
        return {}
    counts: dict[str, int] = {}
    seen: set[tuple] = set()
    pair_query = db.query(OrderScheduleDate.order_id, OrderScheduleDate.date)
    if partner_org:
        pair_query = pair_query.join(Order, Order.id == OrderScheduleDate.order_id).filter(partner_order_clause(partner_org))
    pairs = (
        pair_query
        .filter(
            OrderScheduleDate.order_id.in_(list(by_ref.keys())),
            OrderScheduleDate.kind == 'measurement',
            OrderScheduleDate.date >= range_start_str,
            OrderScheduleDate.date <= range_end_str,
        )
        .all()
    )
    for order_id, date_value in pairs:
        if not date_value or (order_id, date_value) in seen:
            continue
        seen.add((order_id, date_value))
        item_count = len(by_ref.get(order_id) or [])
        if item_count:
            counts[date_value] = counts.get(date_value, 0) + item_count
    return counts


def _manager_name_for_sort(order):
    """정렬·필터에 쓰는 담당자 이름(ERP 주문은 structured_data 의 담당 우선)."""
    if order.is_erp_order and order.structured_data:
        sd = order.structured_data
        erp_manager = normalize_manager_name(
            (sd.get('parties') or {}).get('manager'),
            order.manager_name,
        )
        if erp_manager:
            return erp_manager
    return order.manager_name or ''


def _build_measurement_manager_options(_settings) -> list:
    """출고 설정의 실측 담당 목록을 이름 중복 없이 {name, sort_order} 로 만든다."""
    measurement_manager_options = []
    measurement_manager_seen = set()
    for mm in (_settings.get('measurement_manager') or []):
        if isinstance(mm, dict):
            name = str(mm.get('name') or '').strip()
            sort_order = mm.get('sort_order', 999)
        else:
            name = str(mm or '').strip()
            sort_order = 999
        if not name:
            continue
        key = name.lower()
        if key in measurement_manager_seen:
            continue
        measurement_manager_seen.add(key)
        measurement_manager_options.append({
            'name': name,
            'sort_order': sort_order,
        })
    return measurement_manager_options


def _sort_rows_by_manager(rows, measurement_manager_options) -> None:
    """담당 정렬 순서(설정) → 이름 → 주문 id 순으로 rows 를 제자리 정렬한다."""
    _mm_sort_map = {
        option['name'].strip().lower(): option.get('sort_order', 999)
        for option in measurement_manager_options
    }

    def _manager_sort_key(order):
        name = _manager_name_for_sort(order)
        key = (name or '').strip().lower()
        sort_order = _mm_sort_map.get(key, 999)
        return (sort_order, name or 'ZZZ', order.id)

    rows.sort(key=_manager_sort_key)


def _build_tablet_card_view(rows, today_kst) -> tuple:
    """태블릿 좌측 큐의 카드별 배지·남은 날 정보와 날짜 구간별 건수를 만든다.

    반환: (tablet_card_view, tablet_bucket_counts)
    """
    from foms.services.erp_display import _erp_get_stage
    from foms.services.erp_mobile_order_display import (
        stage_badge_label as _stage_badge_label,
        stage_badge_modifier as _stage_badge_modifier,
    )
    tablet_card_view: dict[int, dict] = {}
    tablet_bucket_counts = {"all": 0, "today": 0, "week": 0, "undated": 0}
    for _o in rows:
        _stage = _erp_get_stage(_o, _o.structured_data or {})
        _mdate_raw = getattr(_o, "measurement_date", None)
        _days = None
        if _mdate_raw:
            try:
                _d = datetime.datetime.strptime(
                    str(_mdate_raw).split(",")[0].strip(), "%Y-%m-%d"
                ).date()
                _days = (_d - today_kst).days
            except (ValueError, TypeError):
                _days = None
        tablet_card_view[_o.id] = {
            "stage_modifier": _stage_badge_modifier(_stage),
            "stage_label": _stage_badge_label(_stage),
            "days": _days,
            "completed": bool(
                getattr(_o, "measurement_completed", False)
                or getattr(_o, "status", "") in ("COMPLETED", "AS_COMPLETED")
            ),
        }
        tablet_bucket_counts["all"] += 1
        if _days is None:
            tablet_bucket_counts["undated"] += 1
        else:
            if _days == 0:
                tablet_bucket_counts["today"] += 1
            if 0 <= _days <= 6:
                tablet_bucket_counts["week"] += 1
    return tablet_card_view, tablet_bucket_counts


@erp_measurement_dashboard_bp.route('/measurement')
@login_required
def erp_measurement_dashboard():
    """ERP Order - 실측 대시보드 (structured_data 기반, MVP는 Order 컬럼 연동으로 운용)"""
    db = get_db()
    today_kst = get_today_kst()
    today_date = today_kst.strftime('%Y-%m-%d')
    # Batch 3: request.args 파싱·use_range/use_single_day 파생·날짜창은
    # parse_measurement_dashboard_filters로 분리(동작 보존). 아래는 다운스트림 호환 로컬 바인딩.
    _mf = parse_measurement_dashboard_filters(request, today_kst)
    search_q = _mf.search_q
    partner_org = partner_filter_value(request)
    date_from = _mf.date_from
    date_to = _mf.date_to
    open_map = _mf.open_map
    use_range = _mf.use_range
    use_single_day = _mf.use_single_day
    selected_date = _mf.selected_date
    range_start = _mf.range_start
    range_end = _mf.range_end
    range_start_str = _mf.range_start_str
    range_end_str = _mf.range_end_str
    manager_filter = _mf.manager_filter

    if open_map:
        # 지도 버튼은 대시보드를 렌더하지 않고 곧장 지도로 넘긴다. 이 분기가 아래
        # 패널/메인행/제품 슬라이스 계산 뒤에 있던 동안, 지도 한 번 여는 데 버려질
        # 대시보드 렌더가 통째로 한 번 더 돌았다(모바일 지도 진입 지연의 절반).
        # 실측 대시보드 지도는 항상 실측 주문만 표시한다.
        return redirect(url_for(
            'erp_map.map_view',
            date=selected_date, status='ALL', dashboard='measurement', q=search_q,
        ))

    # Phase H: 대시보드 운영 화면은 최근 활성 데이터만 조회 (과거 완료건 제외)
    def _build_measurement_base(days: int):
        """days 창 기준 실측 대시보드 base_query 조립(검색+scope 동일 적용)."""
        q = db.query(Order).filter(Order.dashboard_active_filter(days=days))
        if partner_org:
            q = q.filter(partner_order_clause(partner_org))
        q = _erp_order_search_filter(q, search_q)
        # 자가실측 상태는 플래그 있는 주문만 포함. 지방주문(is_regional)도 실측 대시보드에 표시.
        return apply_measurement_dashboard_order_scope(q)

    # 패널용 base는 항상 60일 창 유지(패널 fingerprint에 date_from 없음 → 넓히면 캐시 오염).
    base_query = _build_measurement_base(60)
    # 리스트 계보 전용: 과거 range 조회 시 완료 60일 컷오프로 완료건이 누락되지 않게 창을 넓힌다.
    # (_main_fp/_pi_fp에는 date_from/date_to가 포함되어 리스트 캐시는 안전.)
    list_base_query = base_query
    if use_range and date_from:
        try:
            _df_date = datetime.datetime.strptime(date_from, '%Y-%m-%d').date()
            _list_days = max(60, (today_kst - _df_date).days + 1)
        except (ValueError, TypeError):
            _list_days = 60
        if _list_days > 60:
            list_base_query = _build_measurement_base(_list_days)
    query = list_base_query

    if use_range or use_single_day:
        query = query.join(OrderScheduleDate, Order.id == OrderScheduleDate.order_id)
        query = query.filter(OrderScheduleDate.kind == 'measurement')

        if use_range:
            query = query.filter(OrderScheduleDate.date >= date_from, OrderScheduleDate.date <= date_to)
        elif use_single_day:
            query = query.filter(OrderScheduleDate.date == selected_date)

        # Due to one-to-many join, distinct is required to prevent duplicate order rows
        query = query.distinct()

    current_user = getattr(g, 'current_user', None)
    mine_filter_active = erp_mine_only_from_request(request) and current_user

    # mine 필터를 SQL WHERE로 적용 (Python 루프 대신)
    if mine_filter_active:
        # 조건 OR 대신 갈래별 주문 번호 UNION 멤버십(trgm 인덱스 사용, 설계서 §8)
        mine_clause = mine_membership_clause(build_mine_sql_filter(current_user))
        if mine_clause is not None:
            query = query.filter(mine_clause)

    list_query = query

    # 선택 날짜는 키에 넣지 않는다. 패널 범위(오늘~14일)·카운트는 날짜칩과 무관하고, 선택
    # 표시(is_selected) 하나만 달라진다 — 키에 넣으면 날짜칩을 처음 누를 때마다 패널 전체를 다시
    # 계산했다(스테이징 실측 첫 클릭 801~886ms, 다시 누르면 160~175ms, 2026-10-01 전체 성능 검사).
    # 선택 표시는 아래에서 캐시 밖으로 입힌다.
    _panel_fp = {
        "v": 4,
        "partner_org": partner_org,
        "user": _measurement_user_visibility_fingerprint(current_user),
        "filters": {
            "q": search_q,
            "mine": "1" if mine_filter_active else "",
            "range_start": range_start_str,
            "range_end": range_end_str,
            "panel_anchor": today_date,
        },
    }
    # 실행 계획 §3.1.1 measurement: panel rows + panel summary/stat + (below) fallback/product slices
    _panel_key = build_dashboard_cache_key(
        "measurement", "measurement_panel_assembly", _panel_fp
    )

    # Batch 3: panel assembly compute는 compute_measurement_panel_assembly(read-model)로 분리(동작 보존).
    # cache 키(_panel_key)·fingerprint(_panel_fp)·get_or_compute는 라우트가 유지 → cache hit/miss 불변.
    with phase("panel"):
        _panel_blob = get_or_compute_dashboard_slice(
            _panel_key,
            TTL_PANEL_ROWS,
            lambda: compute_measurement_panel_assembly(
                base_query, current_user, mine_filter_active, '',
                range_start, range_end, range_start_str, range_end_str,
            ),
            page="measurement",
            slice_name="measurement_panel_assembly",
        )
    # 캐시 값은 여러 요청이 나눠 쓴다 — 고쳐 쓰지 말고 새 dict 로 선택 표시를 입힌다.
    measurement_panel_dates = [
        {**item, "is_selected": item.get("date") == selected_date}
        for item in _panel_blob["panel_summary_stat_cards"]
    ]

    focus_order_id = request.args.get('focus_order', type=int)
    _main_fp = {
        "v": 3,
        "partner_org": partner_org,
        "user": _measurement_user_visibility_fingerprint(current_user),
        "filters": {
            "q": search_q,
            "mine": "1" if mine_filter_active else "",
            "date_from": date_from,
            "date_to": date_to,
            "selected_date": selected_date,
            "use_range": use_range,
            "use_single_day": use_single_day,
        },
        "focus_order": focus_order_id,
    }
    _main_key = build_dashboard_cache_key("measurement", "main_rows", _main_fp)
    with phase("main_rows"):
        _main_blob = get_or_compute_dashboard_slice(
            _main_key,
            TTL_PANEL_ROWS,
            lambda: compute_measurement_main_rows_blob(
                db,
                list_base_query,
                list_query,
                current_user,
                mine_filter_active,
                selected_date,
                use_range,
                use_single_day,
                date_from,
                date_to,
                focus_order_id,
                partner_org,
            ),
            page="measurement",
            slice_name="main_rows",
        )
    # 표시 상한(300) 발동 여부 — 캐시 blob 이 상한 적용 전 모집단을 들고 있다.
    # 조용한 축소 금지: 잘렸으면 화면에 그 사실을 남긴다(생산 칸반과 같은 규율).
    main_rows_total = int(_main_blob.get("total_count") or 0)
    main_rows_truncated = main_rows_total > MEASUREMENT_MAIN_DISPLAY_CAP
    with phase("hydrate"):
        rows, row_fallback_added_ids = hydrate_measurement_main_rows(
            list_base_query,
            _main_blob,
            selected_date=selected_date,
            use_range=use_range,
            use_single_day=use_single_day,
            date_from=date_from,
            date_to=date_to,
        )

    # 판매채널 출처 마크(A안). 판정 축은 출처 하나 - structured_data['source'].
    # hydrate 가 이미 structured_data 를 dict 로 만들어 실어 놨다 -> 추가 쿼리 0.
    for _o in rows:
        _o.channel_source = ('NAVER'
                             if (_o.structured_data or {}).get('source') == SOURCE_MARKER
                             else None)
        _o.partner_name = partner_mark_name(_o)

    # 담당자 필터: rows hydrate 후 Python 적용(담당자 값이 structured_data.parties.manager와
    # Order.manager_name에 분산되고 normalize_manager_name으로 정규화되므로 SQL 필터는 부정확).
    # _pi_fp(order_ids 포함) 계산 전에 적용해야 product_items 캐시 키가 올바르게 좁혀진다.
    if manager_filter:
        _mf_key = manager_filter.strip().lower()
        # MULTI-MGR-01: 대표가 아닌 담당자로 걸러도 그 주문이 나온다(묶음·색은 대표 기준 그대로).
        rows = [
            o for o in rows
            if (_manager_name_for_sort(o) or '').strip().lower() == _mf_key
            or _mf_key in order_manager_match_names(o.structured_data, o.manager_name)
        ]

    mobile_v2_active = is_mobile_v2_shell(
        resolve_shell_variant_cached(current_user.id if current_user else None)
    )
    # 폰(모바일 셸 · 터치 + 992 미만 창)엔 PC 표 펼친 줄 속과 태블릿 split 을 안 그린다(dashboard_main.html 의
    # `wide_viewport_surfaces or not erp_mobile_v2_enabled` · `erp_mobile_v2_enabled and wide_viewport_surfaces` 게이트).
    # 펼친 줄만 읽는 product_items 와 split 만 읽는 tablet_card_view · tablet_bucket_counts 를 만들지 않는다.
    wide_rows_wanted = wants_wide_viewport_surfaces() or not mobile_v2_active

    _pi_fp = {
        "v": 3,
        "partner_org": partner_org,
        "user": _measurement_user_visibility_fingerprint(current_user),
        "filters": {
            "q": search_q,
            "mine": "1" if mine_filter_active else "",
            "date_from": date_from,
            "date_to": date_to,
            "selected_date": selected_date,
            "use_range": use_range,
            "use_single_day": use_single_day,
        },
        "order_ids": sorted(o.id for o in rows),
    }
    _pi_key = build_dashboard_cache_key(
        "measurement", "measurement_product_items_build", _pi_fp
    )

    # Batch 3: product_items 빌드 compute는 compute_measurement_product_items_build(read-model)로 분리(동작 보존).
    # cache 키(_pi_key)·fingerprint(_pi_fp)·get_or_compute는 라우트가 유지 → cache hit/miss 불변.
    if wide_rows_wanted:
        _pi_blob = get_or_compute_dashboard_slice(
            _pi_key,
            TTL_PAYLOAD_ASSEMBLY,
            lambda: compute_measurement_product_items_build(db, rows, row_fallback_added_ids),
            page="measurement",
            slice_name="measurement_product_items_build",
        )
        _pi_by_id = _pi_blob.get("product_items_by_id") or {}
        for o in rows:
            o.product_items = _pi_by_id.get(str(o.id), [])

    _settings = load_erp_shipment_settings()
    measurement_manager_options = _build_measurement_manager_options(_settings)

    _sort_rows_by_manager(rows, measurement_manager_options)
    measurement_manager_color_map = build_measurement_manager_color_map(
        [
            {
                'manager_name': _manager_name_for_sort(order),
                'order_id': order.id,
            }
            for order in rows
        ],
        measurement_manager_options,
    )

    # 동행 전달(스펙 §6.2): AS 영업/택배 전달 건 -> 기준 실측 주문 역방향 맵을 **1회** 읽어
    # 렌더되는 행에 그대로 붙인다. 캐시 슬라이스 키(_panel_fp/_main_fp)에는 넣지 않는다.
    # 켜진 프리랜서는 끈다(FCOMM-01 §6.3 겹 3): 전달 항목은 **다른 주문**(AS 고객명 · 주소 · 전화)이고,
    # 날짜 칸 "전달 N" 은 사용자 무관 전체 맵에서 센다 — 둘 다 연결 표 밖이다.
    freelancer_viewer = is_list_freelancer(current_user)
    with phase("sales_delivery"):
        _sales_delivery_map = (
            {"by_ref": {}, "total": 0, "truncated": False} if freelancer_viewer
            else build_sales_delivery_by_ref(db, cap=MEASUREMENT_SALES_DELIVERY_CAP, partner_org=partner_org)
        )
    _sales_delivery_by_ref = _sales_delivery_map["by_ref"]
    for o in rows:
        o.sales_delivery_items = _sales_delivery_by_ref.get(o.id, [])
    sales_delivery_visible_total = sum(len(o.sales_delivery_items) for o in rows)
    # 전달 카드의 '전달 담당' 바꾸기 칸에 넣을 이름(실측 담당 명단 − 프리랜서). 카드가 없으면 읽지 않는다.
    sales_delivery_staff_names = (
        assignable_manager_names(db) if sales_delivery_visible_total else []
    )
    measurement_panel_delivery_counts = _build_panel_delivery_counts(
        db, _sales_delivery_by_ref, range_start_str, range_end_str, partner_org
    )

    # 모바일 v2 큐: 홈과 동일한 깔끔한 queue-card-v2용 view-model (cohort에서만 계산)
    from foms.services.erp_mobile_order_display import (
        build_mobile_queue_batch_context,
        build_mobile_queue_order_row,
    )
    mobile_queue_rows = []
    # 실측 방문 체크(스펙 2026-09-23): 단일 날짜 모드에서 엄격한 ISO 날짜일 때만 체크 기준일이
    # 된다. 기간 모드의 selected_date 는 검증되지 않은 값일 수 있어 체크를 모두 끈다.
    _visit_date = normalize_visit_date(selected_date) if (use_single_day and not use_range) else None
    # 소비처는 모바일 v2 표면(mobile_list.html)뿐 — 광폭 마우스 PC 는 그 표면을 렌더하지 않으므로
    # (dashboard_main.html 의 mobile_width_surfaces 게이트) 배치 조회·행 조립도 건너뛴다.
    if mobile_v2_active and wants_mobile_width_surfaces():
        # W2-3(N+1 제거): 행당 ~5쿼리(첨부/미리보기/타임라인/담당자) 대신 배치 1회 조회.
        # 출고 대시보드(build_shipment_mobile_queue_rows)와 동일 패턴. mobile_v2 비활성이면
        # 이 블록 자체가 실행되지 않아 불필요 쿼리가 없다.
        _batch_ctx = build_mobile_queue_batch_context(db, rows)
        for _o in rows:
            _row = build_mobile_queue_order_row(db, _o, current_user, batch_ctx=_batch_ctx)
            # 실측은 담당이 user id로 저장되는 케이스가 있어 표시명으로 정규화
            _mgr = normalize_manager_name(
                ((_o.structured_data or {}).get('parties') or {}).get('manager'),
                getattr(_o, 'manager_name', None),
            )
            if _mgr:
                _row['manager_name'] = _mgr
            # 큐 카드(erp_mobile_queue_card_v2.html:72)는 이미 매크로를 부른다 -
            # 이 키를 채우는 순간 실측 모바일 카드에도 마크가 뜬다(템플릿 편집 없음).
            _row['channel_source'] = getattr(_o, 'channel_source', None)
            _row['partner_name'] = getattr(_o, 'partner_name', None)
            # 현장 메모 5종(주소·연락처·실측 특이사항·비고·네이버 고객 요청) — 카드·목록 알약이 읽는다.
            _row.update(build_site_memo(_o))
            # 동행 전달(AS 영업/택배 → 이 실측에 태운 건): 위에서 붙인 역방향 맵 결과 재사용(쿼리 0).
            _row['sales_delivery_items'] = getattr(_o, 'sales_delivery_items', None) or []
            _row['measurement_visit_done'] = bool(_visit_date) and is_visit_marked(
                _o.structured_data, _visit_date
            )
            mobile_queue_rows.append(_row)
        # 당일 표시: 보는 날짜에 긴급 추가된 주문(목록 전체 1쿼리). 날짜가 없으면(기간 모드) 끈다.
        if _visit_date and mobile_queue_rows:
            _marks = load_same_day_marks(db, (r.get('id') for r in mobile_queue_rows), _visit_date)
            for _row in mobile_queue_rows:
                _row['same_day_mark'] = _marks.get(_row.get('id'))
    # 한눈 목록의 담당자 묶음: 행 순서 그대로 연속 구간만 묶고 묶음 안만 방문 시각순.
    # 담당 색 칸(영업팀 명부 id 순)은 모바일 목록이 있을 때만 활성 사용자를 **1회** 읽는다
    # (행 수와 무관한 상수 1쿼리 — 이미 읽은 데이터에는 팀·id 명부가 없다).
    _mgr_color_slots = load_manager_color_slots(db) if mobile_queue_rows else {}
    mobile_glance_groups = build_measurement_glance_groups(mobile_queue_rows, _mgr_color_slots)

    # 태블릿 가로 코호트 좌측 큐(W12): 스테이지 색배지 + 날짜버킷(오늘/주간/미확정) + 완료 dim.
    # 이미 로드된 rows만 재사용(신규 쿼리 0). split 표시 게이트(erp_mobile_v2_enabled +
    # coarse-landscape MQ)와 독립적으로 항상 파생한다 — 코호트 판정이 컨텍스트 프로세서(request
    # 반영)와 라우트(mobile_v2_active)에서 미세하게 갈릴 수 있어, split 이 렌더되면 배지·버킷이
    # 항상 존재하도록 무조건 계산한다. 스테이지 색은 SSOT(stage_badge_modifier) 재사용.
    tablet_card_view, tablet_bucket_counts = _build_tablet_card_view(
        rows if wide_rows_wanted else (), today_kst
    )

    template_name = (
        'measurement/partials/dashboard_fragment.html'
        if wants_erp_shell_tab_body(request)
        else 'measurement/dashboard.html'
    )
    # render_template 인자로 바로 부르면 그 시간이 템플릿 구간에 섞인다(인자 선평가) — 먼저 잰다.
    # 네이버 일괄 발송 띠는 사용자 무관하게 그날 네이버 주문 전체 고객명을 싣는다 — 프리랜서는 끈다(검수 A3).
    with phase("naver_preview"):
        _bulk_dispatch = (
            None if partner_org or freelancer_viewer else _naver_dispatch_preview(selected_date, today_date)
        )
    _t0 = time.perf_counter()
    response = make_response(
        render_template(
            template_name,
            selected_date=selected_date,
            search_q=search_q,
            date_from=date_from,
            date_to=date_to,
            use_date_range=use_range,
            manager_filter=manager_filter,
            rows=rows,
            main_rows_total=main_rows_total,
            main_rows_truncated=main_rows_truncated,
            main_rows_display_cap=MEASUREMENT_MAIN_DISPLAY_CAP,
            mobile_queue_rows=mobile_queue_rows,
            mobile_glance_groups=mobile_glance_groups,
            measurement_visit_date=_visit_date or '',
            tablet_card_view=tablet_card_view,
            tablet_bucket_counts=tablet_bucket_counts,
            measurement_panel_dates=measurement_panel_dates,
            measurement_panel_delivery_counts=measurement_panel_delivery_counts,
            sales_delivery_visible_total=sales_delivery_visible_total,
            sales_delivery_truncated=_sales_delivery_map["truncated"],
            sales_delivery_cap=MEASUREMENT_SALES_DELIVERY_CAP,
            sales_delivery_staff_names=sales_delivery_staff_names,
            measurement_manager_options=measurement_manager_options,
            measurement_manager_color_map=measurement_manager_color_map,
            today_date=today_date,
            can_edit_erp=can_edit_erp(current_user),
            # 체크 버튼 활성 = 체크 API 와 같은 정책(ERP_EDIT). can_edit_erp 와 규칙이 달라 따로 넘긴다.
            can_mark_measurement_visit=evaluate_policy(POLICY_REGISTRY['ERP_EDIT'], current_user).allowed,
            erp_mine_only=mine_filter_active,
            bulk_dispatch=_bulk_dispatch,
            naver_bulk_dispatch_enabled=is_naver_bulk_dispatch_enabled(),
        )
    )
    # 이 라우트는 계측이 없어 운영 실사용 1위(p95 2.2초)인데도 어느 구간이 큰지 갈라 볼 수 없었다
    # (2026-10-01 전체 성능 검사). 대시보드·시공과 같은 헤더로 나란히 읽힌다.
    apply_ept_b7_render_headers(
        response,
        route_id="erp_measurement_dashboard",
        render_ms=(time.perf_counter() - _t0) * 1000,
    )
    _slice_obs = format_slice_observations()
    if _slice_obs:
        response.headers["X-FOMS-DASH-SLICES"] = _slice_obs
    apply_erp_shell_fragment_headers(response, request)
    return response


# -----------------------------------------------------------------------------
# SLG-B3: public measurement dashboards (legacy ``foms.web.dashboards``)
# /regional_dashboard, /metropolitan_dashboard, /self_measurement_dashboard
# -----------------------------------------------------------------------------
dashboards_bp = Blueprint("dashboards", __name__, url_prefix="")

logger = logging.getLogger(__name__)


def _fetch_legacy_dashboard_orders(query, *, label: str, cap: int = LEGACY_DASHBOARD_ORDER_LIMIT) -> list:
    """캡 뒤 파이썬 분류를 쓰는 legacy 보드 전용 조회 — 조용한 누락을 막는다.

    이 보드들은 SQL 로 모집단을 좁힌 뒤 **파이썬에서 상태·날짜로 섹션을 나눈다**.
    캡이 모집단보다 작으면 특정 섹션이 통째로 비는데(2026-08-23 도면 작업실 사고와
    같은 구조), 예전 코드는 그 사실을 어디에도 남기지 않았다. 옛 생산 칸반(2026-11-27 지움)이
    쓰던 "캡 발동은 로그로" 규율을 따른다.

    ``cap + 1`` 을 뽑아 초과를 판정하므로 count 쿼리를 추가하지 않는다.

    Args:
        query: 정렬까지 끝난 ``Order`` 쿼리.
        label: 로그에 남길 화면 이름.
        cap: 렌더 상한(폭주 가드).

    Returns:
        최대 ``cap`` 개의 ``Order``.
    """
    rows = query.limit(cap + 1).all()
    if len(rows) > cap:
        logger.warning(
            "[legacy-dashboard] %s 캡 발동: 모집단 > %s건 — 초과분이 화면에서 누락된다",
            label, cap,
        )
        return rows[:cap]
    return rows


# 지방 대시보드 "상차 예정 알림" 지역(시/도) 정렬용 상수.
# export JS(static/js/measurement/regional-shipping-export.js)의
# REGION_ORDER/REGION_CANON을 그대로 포팅 — 화면 대시보드와 이미지 저장이
# 같은 순서를 내도록 한 기준으로 통일한다. 순서가 어긋나면 두 출력이 갈리므로
# export JS 상수를 정본으로 삼아 동일하게 유지해야 한다.
_REGIONAL_REGION_ORDER = [
    "서울", "부산", "대구", "인천", "광주", "대전", "울산", "세종",
    "경기", "강원", "충북", "충남", "전북", "전남", "경북", "경남", "제주",
]
def _regional_region_index(address: str | None) -> int:
    """주소 첫 공백토큰 → 시/도(canonical) → 정렬 인덱스. 미인식·빈주소는 999.

    export JS regionOf+regionIndex와 동일 규칙(양쪽 정렬 순서 일치 필수).

    :param address: 주문 주소 문자열(None 가능).
    :returns: REGION_ORDER 인덱스(0~16), 미인식/빈값은 999.
    """
    canon = address_region(address)
    if canon is None:
        return 999
    return _REGIONAL_REGION_ORDER.index(canon)


def _drawing_workbench_ids(orders) -> set[int]:
    """도면 작업실 바로가기를 붙일 주문 id — 도면 단계 ERP 주문만.

    작업실 상세는 ERP 주문만 연다(그 외는 작업실 목록으로 리다이렉트).
    """
    return {
        o.id
        for o in orders
        if getattr(o, "is_erp_order", False) and read_main_stage(o) == "DRAWING"
    }


@dashboards_bp.route("/regional_dashboard")
@login_required
def regional_dashboard():
    """지방 주문 관리 대시보드."""
    db = get_db()
    current_user = getattr(g, "current_user", None)
    search_query = request.args.get("search_query", "").strip()

    base_query = db.query(Order).filter(
        Order.is_regional == True,
        Order.active_filter(),
    )

    if search_query:
        base_query = apply_legacy_dashboard_search_filter(
            base_query,
            search_query,
            extra_columns=(Order.product, Order.regional_memo, Order.notes),
            include_phone=True,
            include_manager=False,
        )

    all_regional_orders = _fetch_legacy_dashboard_orders(
        base_query.order_by(Order.id.desc()), label="지방 대시보드",
    )
    apply_erp_display_fields_to_orders(all_regional_orders)
    today = get_today_kst()

    # 2026-08-07 개편(사용자 승인): 섹션=상태. 드롭다운 제거·뱃지 표기.
    # 상차완료·보류 섹션 폐지 — 상차일 경과분은 설치 예정으로 흡수, 보류(ON_HOLD)는
    # 진행 중으로 표시. AS접수는 전용 섹션(+재상차 시 상차 알림 병행 표시).
    # AS완료는 ERP AS 대시보드 완료 탭 소관이라 이 보드에서 제외한다.
    def _parse_shipping_date(order) -> datetime.date | None:
        """상차예정일 문자열을 date로 파싱(빈값·형식 오류는 None)."""
        raw = (order.shipping_scheduled_date or "").strip()
        if not raw:
            return None
        try:
            return datetime.datetime.strptime(raw, "%Y-%m-%d").date()
        except (ValueError, TypeError):
            return None

    completed_orders = [o for o in all_regional_orders if o.status == "COMPLETED"]
    as_orders = [o for o in all_regional_orders if o.status == "AS_RECEIVED"]
    board_actives = [
        o
        for o in all_regional_orders
        if o.status not in ("COMPLETED", "AS_RECEIVED", "AS_COMPLETED")
    ]

    # 설치 예정 = SCHEDULED 상태 ∪ 상차일 경과(보류 제외). 구 상차완료 섹션 흡수.
    scheduled_orders = []
    shipping_alerts = []
    for order in board_actives:
        if order.status == "SCHEDULED":
            scheduled_orders.append(order)
            continue
        if order.status == "ON_HOLD":
            continue
        ship_date = _parse_shipping_date(order)
        if ship_date is None:
            continue
        if ship_date < today:
            scheduled_orders.append(order)
        elif getattr(order, "measurement_completed", False):
            shipping_alerts.append(order)

    # AS 재상차(사용자 결정: 양쪽 표시 유지) — AS접수 전용 섹션에도 남기고, 미래 상차일이
    # 잡힌 건은 상차 예정 알림에도 함께 띄운다. 상태는 AS_RECEIVED 로 보존(아래 sync 제외).
    for order in as_orders:
        ship_date = _parse_shipping_date(order)
        if ship_date is not None and ship_date >= today:
            shipping_alerts.append(order)

    # 섹션 이동 시 상태 기록(사용자 결정)은 **읽기 경로에서 하지 않는다**. GET 렌더 중
    # order.status 를 직접 쓰면 canonical 전이 엔진(transition_order/stage_override/
    # as_cycle_service)을 우회하는 EXTERNAL state-writer 가 되어 감사·이벤트 없이 상태가
    # 바뀐다(tests/domains/test_state_guard.py 가 차단). 대신 실제 사용자 행동인 상차일
    # 변경 시점에 board JS 가 canonical 보드 경로(field_update status)로 기록한다.
    # 화면 표기는 이 함수의 섹션 분류가 SSOT 이므로, 상태가 뒤처져도 뱃지는 틀리지 않는다.
    scheduled_ids = {o.id for o in scheduled_orders}
    shipping_alert_ids = {o.id for o in shipping_alerts}
    pending_orders = [
        o
        for o in board_actives
        if o.id not in scheduled_ids and o.id not in shipping_alert_ids
    ]

    def _shipping_alert_sort_key(order) -> tuple:
        """상차 예정 알림 정렬 키: 상차일→지역→설치일→주소.

        export JS(regional-shipping-export.js) collectVisibleRows와 동일 기준으로
        화면·이미지 저장 정렬을 통일한다. 상차일/설치일은 YYYY-MM-DD 문자열 사전순
        비교(상차일은 필터로 이미 유효). 빈 설치일은 그룹 맨 뒤('9999-12-31'),
        주소 None은 빈 문자열로 방어한다.

        :param order: Order (문자열 속성 shipping_scheduled_date/scheduled_date/address).
        :returns: (상차일, 지역인덱스, 설치일키, 주소) 튜플.
        """
        scheduled = (order.scheduled_date or "").strip() or "9999-12-31"
        return (
            order.shipping_scheduled_date or "",
            _regional_region_index(order.address),
            scheduled,
            order.address or "",
        )

    shipping_alerts.sort(key=_shipping_alert_sort_key)
    # 설치 예정: 설치일 오름차순(빈 설치일은 뒤), 그다음 상차일.
    scheduled_orders.sort(
        key=lambda o: (
            (o.scheduled_date or "").strip() or "9999-12-31",
            (o.shipping_scheduled_date or "").strip() or "9999-12-31",
        )
    )

    drawing_ctas = build_drawing_transfer_ctas(
        db, all_regional_orders, getattr(g, "current_user", None)
    )
    # C-B1: 완료 버튼의 경로·차단 사유는 서버가 정한다(화면 잣대 == 서버 잣대).
    complete_ctas = build_complete_ctas(
        all_regional_orders, getattr(g, "current_user", None)
    )

    drawing_workbench_ids = _drawing_workbench_ids(all_regional_orders)

    # 도면·계약서 보냄 표시(지방 주문 자동 발송). 표시 실패가 대시보드를 막지 않게 빈 사전으로 둔다.
    try:
        # 배지 줄을 실제로 그리는 구역(진행 중 · 상차 예정 · 설치 예정)만 넘긴다 — 완료 주문 이벤트는 읽지 않는다.
        share_orders = list({o.id: o for o in (*pending_orders, *shipping_alerts, *scheduled_orders)}.values())
        share_status = regional_auto_share.build_share_status(db, share_orders, current_user) or {}
    except Exception:
        logger.warning("지방 대시보드 보냄 표시 계산 실패", exc_info=True)
        share_status = {}

    return render_template(
        "measurement/regional_dashboard.html",
        share_status=share_status,
        drawing_ctas=drawing_ctas,
        drawing_workbench_ids=drawing_workbench_ids,
        complete_ctas=complete_ctas,
        pending_orders=pending_orders,
        scheduled_orders=scheduled_orders,
        completed_orders=completed_orders,
        as_orders=as_orders,
        shipping_alerts=shipping_alerts,
        missing_regional_orders=visible_missing_regional_orders(db, current_user),
        open_missing_regional_orders=request.args.get("missing") == "1",
        can_fix_missing_regional_orders=can_toggle_order_flags(current_user),
        missing_orders_return_to=MISSING_ORDERS_RETURN_TO,
        STATUS=STATUS,
        search_query=search_query,
        today=today.strftime("%Y-%m-%d"),
        tomorrow=(today + timedelta(days=1)).strftime("%Y-%m-%d"),
    )


@dashboards_bp.route("/metropolitan_dashboard")
@login_required
def metropolitan_dashboard():
    """수도권 주문 대시보드."""
    db = get_db()
    search_query = request.args.get("search_query", "").strip()

    def get_filtered_orders(q):
        if not search_query:
            return q
        return apply_legacy_dashboard_search_filter(
            q,
            search_query,
            extra_columns=(Order.product, Order.notes),
            include_phone=True,
            include_manager=True,
        )

    base_query = db.query(Order).filter(Order.is_regional == False)
    today_str = get_today_kst().strftime("%Y-%m-%d")

    def _measurement_dates_include_today(order):
        if not getattr(order, "measurement_date", None):
            return False
        for d in str(order.measurement_date).split(","):
            try:
                if d.strip() == today_str:
                    return True
            except Exception:
                pass  # failopen: intentional: 측정일 문자열 매칭 실패 행 skip
        return False

    def _measurement_dates_any_lt_today(order):
        if not getattr(order, "measurement_date", None):
            return False
        for d in str(order.measurement_date).split(","):
            try:
                if d.strip() and datetime.datetime.strptime(
                    d.strip(), "%Y-%m-%d"
                ).date() < get_today_kst():
                    return True
            except Exception:
                pass  # failopen: intentional: 측정일 파싱 실패 행 skip
        return False

    def _measurement_dates_any_gt_today(order):
        if not getattr(order, "measurement_date", None):
            return False
        for d in str(order.measurement_date).split(","):
            try:
                if d.strip() and datetime.datetime.strptime(
                    d.strip(), "%Y-%m-%d"
                ).date() > get_today_kst():
                    return True
            except Exception:
                pass  # failopen: intentional: 측정일 파싱 실패 행 skip
        return False

    def _scheduled_dates_any_lt_today(order):
        if not getattr(order, "scheduled_date", None):
            return False
        for d in str(order.scheduled_date).split(","):
            try:
                if d.strip() and datetime.datetime.strptime(
                    d.strip(), "%Y-%m-%d"
                ).date() < get_today_kst():
                    return True
            except Exception:
                pass  # failopen: intentional: 측정일 파싱 실패 행 skip
        return False

    urgent_candidates = get_filtered_orders(
        base_query.filter(
            Order.status.in_(["MEASURED"]),
            Order.measurement_date != None,
            Order.measurement_date != "",
        )
    ).order_by(Order.measurement_date.asc())
    urgent_candidates = _fetch_legacy_dashboard_orders(urgent_candidates, label="수도권 긴급 알림")
    urgent_alerts = [o for o in urgent_candidates if _measurement_dates_include_today(o)]

    measurement_candidates = get_filtered_orders(
        base_query.filter(
            Order.status.in_(["MEASURED"]),
            Order.measurement_date != None,
            Order.measurement_date != "",
            or_(Order.scheduled_date == None, Order.scheduled_date == ""),
        )
    ).order_by(Order.measurement_date.asc())
    measurement_candidates = _fetch_legacy_dashboard_orders(measurement_candidates, label="수도권 실측 알림")
    measurement_alerts = [o for o in measurement_candidates if _measurement_dates_any_lt_today(o)]

    pre_candidates = get_filtered_orders(
        base_query.filter(
            or_(
                and_(
                    Order.status.in_(["RECEIVED", "MEASURED"]),
                    Order.measurement_date != None,
                    Order.measurement_date != "",
                ),
                and_(
                    Order.status == "RECEIVED",
                    or_(Order.measurement_date == None, Order.measurement_date == ""),
                ),
            )
        )
    ).order_by(Order.measurement_date.asc())
    pre_candidates = _fetch_legacy_dashboard_orders(pre_candidates, label="수도권 실측 전 알림")
    pre_measurement_alerts = [
        o
        for o in pre_candidates
        if not getattr(o, "measurement_date", None)
        or getattr(o, "measurement_date", "") == ""
        or _measurement_dates_any_gt_today(o)
    ]

    installation_candidates = get_filtered_orders(
        base_query.filter(
            Order.status.in_(["SCHEDULED", "SHIPPED_PENDING"]),
            Order.scheduled_date != None,
            Order.scheduled_date != "",
        )
    ).order_by(Order.scheduled_date.asc())
    installation_candidates = _fetch_legacy_dashboard_orders(installation_candidates, label="수도권 설치 알림")
    installation_alerts = [
        o for o in installation_candidates if _scheduled_dates_any_lt_today(o)
    ]

    alert_ids = {
        o.id
        for o in urgent_alerts
        + measurement_alerts
        + pre_measurement_alerts
        + installation_alerts
    }

    as_orders = get_filtered_orders(
        db.query(Order).filter(
            Order.status == "AS_RECEIVED",
            Order.is_regional == False,
        )
    ).order_by(Order.created_at.desc())
    as_orders = _fetch_legacy_dashboard_orders(as_orders, label="수도권 AS 접수")

    hold_orders = get_filtered_orders(
        db.query(Order).filter(
            Order.status == "ON_HOLD",
            Order.is_regional == False,
        )
    ).order_by(Order.created_at.desc())
    hold_orders = _fetch_legacy_dashboard_orders(hold_orders, label="수도권 보류")

    normal_orders = get_filtered_orders(
        db.query(Order).filter(
            Order.status.notin_(
                ["COMPLETED", "DELETED", "AS_RECEIVED", "AS_COMPLETED", "ON_HOLD"]
            ),
            ~Order.id.in_(alert_ids),
            Order.is_regional == False,
        )
    ).order_by(Order.created_at.desc()).limit(20).all()

    completed_orders = get_filtered_orders(
        db.query(Order).filter(
            Order.status.in_(["COMPLETED", "AS_COMPLETED"]),
            Order.is_regional == False,
        )
    ).order_by(Order.completion_date.desc()).limit(50).all()

    all_metro = (
        urgent_alerts
        + measurement_alerts
        + pre_measurement_alerts
        + installation_alerts
        + as_orders
        + hold_orders
        + normal_orders
        + completed_orders
    )
    apply_erp_display_fields_to_orders(all_metro)
    # C-B1: 완료 버튼의 경로·차단 사유는 서버가 정한다(화면 잣대 == 서버 잣대).
    complete_ctas = build_complete_ctas(all_metro, getattr(g, "current_user", None))

    return render_template(
        "measurement/metropolitan_dashboard.html",
        complete_ctas=complete_ctas,
        urgent_alerts=urgent_alerts,
        measurement_alerts=measurement_alerts,
        pre_measurement_alerts=pre_measurement_alerts,
        installation_alerts=installation_alerts,
        as_orders=as_orders,
        hold_orders=hold_orders,
        normal_orders=normal_orders,
        completed_orders=completed_orders,
        STATUS=STATUS,
        METRO_BOARD_STATUS=METRO_BOARD_STATUS,
        search_query=search_query,
    )


@dashboards_bp.route("/self_measurement_dashboard")
@login_required
def self_measurement_dashboard():
    """자가실측 대시보드."""
    db = get_db()
    search_query = request.args.get("search_query", "").strip()

    base_query = db.query(Order).filter(
        Order.is_self_measurement == True,
        Order.active_filter(),
    )

    if search_query:
        base_query = apply_legacy_dashboard_search_filter(
            base_query,
            search_query,
            extra_columns=(Order.product, Order.notes),
            include_phone=True,
            include_manager=False,
        )

    all_orders = _fetch_legacy_dashboard_orders(
        base_query.order_by(Order.id.desc()), label="자가실측 대시보드",
    )
    apply_erp_display_fields_to_orders(all_orders)

    as_orders = [o for o in all_orders if o.status == "AS_RECEIVED"]
    completed_orders = [o for o in all_orders if o.status in ["COMPLETED", "AS_COMPLETED"]]
    # 설치예정 = SCHEDULED ∪ main stage CS. CS 단계 주문은 [완료](cs/complete)를 누를 수 있는
    # 유일한 단계인데 완료 버튼은 설치예정 섹션에만 있다 — 진행 중에 두면 막다른 길이 된다.
    scheduled_orders = [
        o
        for o in all_orders
        if o.status not in ["COMPLETED", "AS_COMPLETED", "AS_RECEIVED"]
        and (o.status == "SCHEDULED" or read_main_stage(o) == "CS")
    ]
    scheduled_ids = {o.id for o in scheduled_orders}
    pending_orders = [
        o
        for o in all_orders
        if o.status not in ["COMPLETED", "AS_COMPLETED", "AS_RECEIVED"]
        and o.id not in scheduled_ids
    ]

    drawing_ctas = build_drawing_transfer_ctas(
        db, all_orders, getattr(g, "current_user", None)
    )
    # C-B1: 완료 버튼의 경로·차단 사유는 서버가 정한다(화면 잣대 == 서버 잣대).
    complete_ctas = build_complete_ctas(all_orders, getattr(g, "current_user", None))

    return render_template(
        "measurement/self_measurement_dashboard.html",
        drawing_ctas=drawing_ctas,
        drawing_workbench_ids=_drawing_workbench_ids(all_orders),
        complete_ctas=complete_ctas,
        pending_orders=pending_orders,
        scheduled_orders=scheduled_orders,
        as_orders=as_orders,
        completed_orders=completed_orders,
        search_query=search_query,
        STATUS=STATUS,
        SELF_BOARD_STATUS=SELF_BOARD_STATUS,
    )
