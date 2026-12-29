"""현황판 주소에 붙은 거르는 값을 읽는다."""

from __future__ import annotations

import datetime
from dataclasses import dataclass
from typing import Optional

from foms.areas.board.schemas.risk import RISK_KEYS
from foms.services.common.erp_mine_filter import (
    erp_mine_only_from_request,
    erp_tower_mine_from_request,
)
from foms.services.common.partner_order_filter import partner_filter_value
from foms.services.order_hold.access import enabled as is_order_hold_on
from foms.services.request_utils import get_search_query_arg


@dataclass(frozen=True)
class OrdersDashboardFilters:
    """현황판 주소에서 읽어 다듬은 값."""

    stage: str
    urgent: str
    has_alert: str
    alert_type: str
    q: str
    effective_stage: str
    team: str
    sort: str
    today: str
    tower_mine: bool
    mine: bool
    date: str
    field: str
    risk: str
    focus_order_id: Optional[int]
    # 접수 상태 칩에서 고른 값. 빈 글이면 고르지 않은 것이다.
    status: str = ''
    # 실측일 · 시공일 머리를 눌러 줄 세울 때의 방향. sort 가 날짜일 때만 쓴다.
    sort_dir: str = 'asc'
    partner_org: str = ''
    # '1' 이면 보류한 주문만 보인다. 보류 스위치가 꺼져 있으면 늘 빈 글이다.
    hold: str = ''


_SORTS = ('latest', 'schedule', 'amount', 'measure_date', 'construction_date')
_INTAKE_STATUSES = ('RECEIVED', 'ON_HOLD', 'RECHECK')


def parse_orders_dashboard_filters(request) -> OrdersDashboardFilters:
    """주소에 붙은 값을 읽는다. 모르는 값은 고르지 않은 것으로 본다."""
    words = get_search_query_arg('q', 'search')
    partner_org = partner_filter_value(request)
    stage = _stage(request)
    status, hold = _status_and_hold(request)
    return OrdersDashboardFilters(
        stage=stage,
        urgent=_text(request, 'urgent'),
        has_alert=_text(request, 'has_alert'),
        alert_type=_text(request, 'alert_type'),
        q=words,
        # 글로 찾을 때는 단계를 가리지 않는다. 협력사를 고른 채 찾으면 단계도 함께 본다.
        effective_stage=stage if partner_org or not words else '',
        team=_text(request, 'team'),
        sort=_one_of(_text(request, 'sort'), _SORTS, 'latest'),
        today=_text(request, 'today'),
        tower_mine=erp_tower_mine_from_request(request),
        mine=erp_mine_only_from_request(request),
        date=_date(request),
        field=_text(request, 'field'),
        risk=_one_of(_text(request, 'risk'), RISK_KEYS, ''),
        focus_order_id=request.args.get('focus_order', type=int),
        status=status,
        sort_dir=_one_of(_text(request, 'dir').lower(), ('asc', 'desc'), 'asc'),
        partner_org=partner_org,
        hold=hold,
    )


def _text(request, name: str) -> str:
    return (request.args.get(name) or '').strip()


def _one_of(value: str, allowed: tuple[str, ...], otherwise: str) -> str:
    return value if value in allowed else otherwise


def _status_and_hold(request) -> tuple[str, str]:
    """고른 접수 상태와 '보류만'. 보류를 켜면 옛 `status=ON_HOLD` 링크도 '보류만'으로 읽는다.

    상태 글만 보면 일부 제품만 보류한 주문이 빠지기 때문이다.
    """
    status = _one_of(_text(request, 'status').upper(), _INTAKE_STATUSES, '')
    if not is_order_hold_on():
        return status, ''
    if status == 'ON_HOLD':
        return '', '1'
    return status, _one_of(_text(request, 'hold'), ('1',), '')


def _stage(request) -> str:
    """고른 단계. 예전 즐겨찾기에 남은 `MEASURED` 는 `MEASURE` 로 읽는다."""
    stage = _text(request, 'stage')
    return 'MEASURE' if stage == 'MEASURED' else stage


def _date(request) -> str:
    """고른 날. 날짜가 아닌 글은 버린다."""
    day = _text(request, 'date')
    try:
        datetime.date.fromisoformat(day)
    except ValueError:
        return ''
    return day
