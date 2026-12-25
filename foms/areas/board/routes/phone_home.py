"""휴대폰 홈이 부르는 주소(그날 현장 · 달력 · 날마다 시공 건수)."""

import datetime

from flask import g, render_template, request, url_for

from foms.areas.board.routes.calendar_colors import _can_edit_calendar_colors
from foms.areas.board.routes.page import _orders_user_visibility_fingerprint
from foms.areas.board.service.calendar_colors import (
    colors_version as calendar_colors_version,
)
from foms.areas.board.service.company_load import company_separate_fingerprint
from foms.areas.board.service.field_ops import build_field_ops_for_day
from foms.areas.board.service.tower_calendar import (
    build_month_calendar,
    construction_day_counts,
)
from foms.areas.board.service.weather_band import timeline_defs, wx_timeline_band
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.common.dashboard_cache import (
    TTL_SUMMARY_COUNTS,
    build_dashboard_cache_key,
    get_or_compute_dashboard_slice,
)
from foms.services.common.erp_mine_filter import erp_tower_mine_from_request
from foms.services.erp_display import get_today_kst
from foms.services.integrations.kma.seoul_daily_weather import weather_version
from foms.services.production.defect_board_read import mark_open_defects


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
        'board/phone/day_list.html',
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
        'board/phone/calendar.html',
        cal=calendar,
        calendar_colors_editable=_can_edit_calendar_colors(current_user),
        wx_timeline_band=wx_timeline_band,
        wx_timeline_defs=timeline_defs,
    )
    return {'success': True, 'data': {'html': html, 'month': calendar['month']}}


@login_required
def erp_dashboard_construction_day_counts():
    """주문 화면 시공일 · 실측일 달력(flatpickr) 칸 숫자(?month=YYYY-MM) — 날짜별 시공 · 실측 건수(협력사 달력과 같은 표기)."""
    data = construction_day_counts(get_db(), getattr(g, 'current_user', None), request.args.get('month'))
    return {'success': True, 'data': data, 'error': None}


NEW_VIEWS = {
    "erp_dashboard.erp_dashboard_field_ops": erp_dashboard_field_ops,
    "erp_dashboard.erp_dashboard_field_calendar": erp_dashboard_field_calendar,
    "erp_dashboard.erp_dashboard_construction_day_counts": erp_dashboard_construction_day_counts,
}
