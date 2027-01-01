"""정산 화면의 요약 · 분석 탭과 실무 탭이 읽는 주소."""

from __future__ import annotations

from typing import Any

from flask import Response, request

from foms.areas.settlement.routes.access import refuse_other_teams, refused_by_rule
from foms.areas.settlement.service.period import recent_month_keys
from foms.areas.settlement.service.rows import list_settlement_rows
from foms.areas.settlement.service.summary import summary_totals
from foms.core.answers import done
from foms.core.auth import current_user, is_accounting_or_admin, login_required
from foms.core.clock import get_today_kst
from foms.core.db import get_db
from foms.services.common.partner_order_filter import partner_filter_value

__all__ = ["NEW_VIEWS"]

#: 담당자별 매출은 직원의 실적이라 관리자와 매니저에게만 보낸다.
_MANAGER_ROLES = ("ADMIN", "MANAGER")
_MANAGER_KEYS = ("managers", "managers_total")


@login_required
def summary() -> Response | tuple[Response, int]:
    """고른 기간의 요약. 기간을 고르지 않으면 지난달과 이번 달을 날마다 나누어 낸다."""
    user = current_user()
    if denied := refuse_other_teams(user):
        return denied
    last_month, this_month = recent_month_keys(get_today_kst(), 2)
    try:
        totals: dict[str, Any] = dict(
            summary_totals(
                get_db(),
                month_from=_asked("month_from") or last_month,
                month_to=_asked("month_to") or this_month,
                granularity=_asked("granularity") or "day",
                date_from=_asked("date_from"),
                date_to=_asked("date_to"),
                partner_org=partner_filter_value(request),
            )
        )
    except ValueError as exc:
        return refused_by_rule(exc)
    if not _sees_managers(user):
        # 화면에서만 감추면 브라우저의 개발자 도구로 볼 수 있어서 답에서 뺀다.
        for key in _MANAGER_KEYS:
            del totals[key]
    return done(totals)


@login_required
def rows() -> Response | tuple[Response, int]:
    """시공을 마친 주문의 목록 한 쪽. 필터를 고르지 않으면 모두 보여 준다."""
    user = current_user()
    if denied := refuse_other_teams(user):
        return denied
    sees_naver = is_accounting_or_admin(user)
    try:
        listed = list_settlement_rows(
            get_db(),
            period=_asked("period") or "all",
            settlement=_asked("settlement") or "all",
            channel=_asked("channel") or "all",
            aging=_asked("aging") or "",
            page=request.args.get("page", type=int) or 1,
            include_naver_settlement=sees_naver,
            date_from=_asked("date_from"),
            date_to=_asked("date_to"),
            partner_org=partner_filter_value(request),
        )
    except ValueError as exc:
        return refused_by_rule(exc)
    return done({**listed, "channel_settlement_visible": sees_naver})


def _asked(name: str) -> str | None:
    """주소에 적힌 값. 적지 않았거나 빈칸뿐이면 None 이다."""
    return (request.args.get(name) or "").strip() or None


def _sees_managers(user: Any) -> bool:
    """담당자별 매출을 볼 수 있는 사람인지. 정산 화면을 볼 수 있는 사람 가운데서 고른다."""
    return str(user.role or "").upper() in _MANAGER_ROLES


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "settlement_api.api_settlement_aggregates": summary,
    "settlement_api.api_settlement_rows": rows,
}
