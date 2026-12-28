"""출고 일정판 주소의 값을 읽는다."""

from __future__ import annotations

import datetime
from dataclasses import dataclass

from foms.services.common.erp_mine_filter import erp_mine_only_for_construction
from foms.services.request_utils import get_search_query_arg


@dataclass(frozen=True)
class ShipmentDashboardFilters:
    """출고 대시보드 라우트가 사용하는 파싱·정규화된 필터 값 묶음."""

    search_q: str
    date_from: str
    date_to: str
    req_date: str
    is_construction: object  # 원본 보존: current_user and (team=='CONSTRUCTION') → None/bool
    mine_only: bool
    use_range: bool
    use_single_day: bool
    selected_date: str
    user_locked_calendar_date: bool


def parse_shipment_dashboard_filters(request, current_user, today_kst) -> ShipmentDashboardFilters:
    """출고 일정판 주소에서 검색어 · 볼 날짜 · 볼 범위를 읽는다.

    Args:
        request: Flask 요청 객체.
        current_user: 현재 사용자(없을 수 있음). 시공팀인지, 내 주문만 볼지 가릴 때 쓴다.
        today_kst: 한국 시각의 오늘. 주소에 볼 날짜가 없을 때 쓴다.

    Returns:
        ShipmentDashboardFilters: selected_date 와 req_date 는 처음 값이다.
        검색 결과에 맞춰 볼 날짜를 고르는 일은 부르는 쪽이 한다.
    """
    date_from = _date_arg(request, 'date_from')
    date_to = _date_arg(request, 'date_to')
    asked_date = _date_arg(request, 'date')
    use_range = _is_day(date_from) and _is_day(date_to)
    # 볼 날짜가 없거나 잘못 적혔으면 오늘 주문만 읽는다. 전체 목록은 읽지 않는다.
    req_date = asked_date if use_range or _is_day(asked_date) else today_kst.strftime('%Y-%m-%d')
    return ShipmentDashboardFilters(
        search_q=get_search_query_arg('q', 'search', 'manager'),
        date_from=date_from,
        date_to=date_to,
        req_date=req_date,
        is_construction=current_user and getattr(current_user, 'team', None) == 'CONSTRUCTION',
        mine_only=erp_mine_only_for_construction(request, current_user),
        use_range=use_range,
        use_single_day=not use_range,
        selected_date=req_date,
        user_locked_calendar_date=bool(asked_date),
    )


def _date_arg(request, name: str) -> str:
    """주소의 날짜 값 하나를 앞뒤 빈칸 없이 읽는다. 없으면 빈 글자."""
    return (request.args.get(name) or '').strip()


def _is_day(text: str) -> bool:
    """'YYYY-MM-DD' 로 읽히는 날짜인가."""
    try:
        datetime.datetime.strptime(text, '%Y-%m-%d')
    except ValueError:
        return False
    return True
