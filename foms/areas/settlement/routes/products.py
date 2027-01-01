"""정산 '제품별' 탭의 주소."""

from __future__ import annotations

from flask import Response, request

from foms.areas.settlement.routes.access import refuse_other_teams, refused_by_rule
from foms.areas.settlement.service.products import aggregate_products
from foms.core.answers import done
from foms.core.auth import current_user, login_required
from foms.core.db import get_db
from foms.services.common.partner_order_filter import partner_filter_value

__all__ = ["NEW_VIEWS"]


@login_required
def products() -> Response | tuple[Response, int]:
    """제품군 · 시리즈별 매출. 기간은 ``date_from`` · ``date_to`` 로 받는다."""
    if denied := refuse_other_teams(current_user()):
        return denied
    try:
        data = aggregate_products(
            get_db(),
            partner_org=partner_filter_value(request),
            date_from=(request.args.get("date_from") or "").strip() or None,
            date_to=(request.args.get("date_to") or "").strip() or None,
        )
    except ValueError as exc:
        return refused_by_rule(exc)
    return done(data)


#: endpoint 이름 → 새 view.
NEW_VIEWS = {"settlement_api.api_settlement_products": products}
