"""정산 '제품별' 탭의 주소."""

from __future__ import annotations

from flask import Response, request

from foms.areas.settlement.service.products import aggregate_products
from foms.core.answers import done, refused
from foms.core.auth import current_user, is_accounting_or_admin, login_required
from foms.core.db import get_db
from foms.services.common.partner_order_filter import partner_filter_value

__all__ = ["NEW_VIEWS"]

_DENIED = "정산 대시보드 열람 권한이 없습니다."


@login_required
def products() -> Response | tuple[Response, int]:
    """제품군 · 시리즈별 매출. 기간은 ``date_from`` · ``date_to`` 로 받는다."""
    if not is_accounting_or_admin(current_user()):
        return refused(_DENIED, 403)
    try:
        data = aggregate_products(
            get_db(),
            partner_org=partner_filter_value(request),
            date_from=(request.args.get("date_from") or "").strip() or None,
            date_to=(request.args.get("date_to") or "").strip() or None,
        )
    except ValueError as exc:
        return refused(str(exc), 400)
    return done(data)


#: endpoint 이름 → 새 view.
NEW_VIEWS = {"settlement_api.api_settlement_products": products}
