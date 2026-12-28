"""AS 화면 주소에 붙은 거르는 값을 읽는다."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from foms.services.request_utils import get_search_query_arg


@dataclass(frozen=True)
class AsDashboardFilters:
    """AS 대시보드 라우트가 사용하는 파싱·정규화된 상단 필터 값 묶음."""

    status_filter: str
    search_q: str
    selected_date: Optional[str]
    open_map: bool
    tab: str
    billing: str


def parse_as_dashboard_filters(request) -> AsDashboardFilters:
    """`erp_as_dashboard` 상단 request.args 파싱·정규화를 동작 보존으로 분리.

    Args:
        request: Flask 요청 객체.

    Returns:
        AsDashboardFilters: 라우트가 그대로 쓰는 정규화 필터 값.
    """
    status_filter = (request.args.get('status') or '').strip()
    search_q = get_search_query_arg('q', 'search', 'manager')
    selected_date = request.args.get('date')
    open_map = request.args.get('open_map') == '1'
    tab = (request.args.get('tab') or 'incomplete').strip()

    if tab not in ('incomplete', 'completed', 'sales_delivery'):
        tab = 'incomplete'

    billing = (request.args.get('billing') or '').strip().lower()
    if billing not in ('free', 'paid', 'undecided'):
        billing = ''

    return AsDashboardFilters(
        status_filter=status_filter,
        search_q=search_q,
        selected_date=selected_date,
        open_map=open_map,
        tab=tab,
        billing=billing,
    )
