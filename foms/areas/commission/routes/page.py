"""프리랜서 본인이 보는 내 수수료 화면의 주소."""

from __future__ import annotations

from typing import Any, Optional

from flask import abort, g, render_template, request, url_for

from foms.areas.commission.queries.closings import recent_closings
from foms.areas.commission.service.my_page import (
    _MONTH_RE,
    _recent_view,
    _shift_month,
    closed_month_view,
    month_heading,
    open_month_view,
)
from foms.areas.commission.service.read_model import (
    BASES,
    BASIS_COMPLETION,
    BASIS_MEASUREMENT,
    commission_rows,
)
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.datetime_kst import get_today_kst
from foms.services.orders.order_mutation_policy import user_can_read_order
from foms.areas.commission.service import calc
from foms.services.sales_commission.settings import active_freelancers, is_freelancer
from foms.services.settlement_channel_access import is_accounting_or_admin
from models import Order


# --------------------------------------------------------------------------
# 화면
# --------------------------------------------------------------------------
def _target_user_id(db, user: Any) -> tuple[int, bool]:
    """``(볼 프리랜서 id, 남의 것을 대신 보는지)``. 권한이 없으면 403, 대상이 프리랜서가 아니면 404."""
    if user is None or getattr(user, "partner_org_id", None) is not None:
        abort(403)
    if is_freelancer(db, user):
        return int(user.id), False
    if not is_accounting_or_admin(user):
        abort(403)
    target = request.args.get("user_id", type=int)
    if target is None or target not in active_freelancers(db):
        abort(404)
    return target, True


def _month_for_order(db, order_id: Optional[int], viewer: Any = None) -> Optional[tuple[str, str]]:
    """주문이 들어가는 달과 기준 — 시공 완료면 (시공 달, 시공 완료), 아니면 (실측 달, 실측일). 없으면 None.

    달만 정하고 주문 내용은 내보내지 않는다(남의 주문 번호를 넣어도 그 달의 내 줄만 보인다).
    """
    if not order_id:
        return None
    order = db.get(Order, order_id)
    # 볼 수 없는 주문이면 달조차 알려 주지 않는다(남의 주문 번호로 시공 달 · 완료 여부를 캐는 길 — T15 지적).
    if order is None or not user_can_read_order(viewer, order):
        return None
    fields = calc.extract_order_fields(order.structured_data if isinstance(order.structured_data, dict) else {})
    done = calc.completion_month(order.erp_stage_code, fields["construction_date"])
    if done:
        return done, BASIS_COMPLETION
    measured = calc.measurement_month(fields["measurement_date"], order.received_date, order.created_at)
    return (measured, BASIS_MEASUREMENT) if measured else None


def _asked_month(db, viewer: Any, last_month: str) -> tuple[str, str]:
    """볼 달과 기준. 차감 알림에서 왔으면 그 주문이 든 달을 연다."""
    month = request.args.get("month", "")
    basis = request.args.get("basis", "")
    order_month = _month_for_order(db, request.args.get("order", type=int), viewer) if not month else None
    if order_month:
        month, basis = order_month
    return month if _MONTH_RE.match(month) else last_month, basis if basis in BASES else BASIS_COMPLETION


def _order_link(order_id: int) -> str:
    return url_for("order_edit.edit_order", order_id=order_id)


@login_required
def my_commission():
    """프리랜서 한 명 · 달 하나의 수수료(기본: 지난달 · 시공 완료 기준)."""
    db = get_db()
    viewer = getattr(g, "current_user", None)
    target_id, on_behalf = _target_user_id(db, viewer)
    this_month = get_today_kst().strftime("%Y-%m")
    last_month = _shift_month(this_month, -1)
    month, basis = _asked_month(db, viewer, last_month)
    extra = {"user_id": target_id} if on_behalf else {}

    def link(**args: str) -> str:
        return url_for("sales_commission_web.my_commission", **{"month": month, "basis": basis, **args, **extra})

    closings = recent_closings(db, target_id)
    closed = next((c for c in closings if c.month == month), None) if basis == BASIS_COMPLETION else None
    heading = month_heading(month, basis, last_month)
    if closed is not None:
        view = closed_month_view(db, viewer, closed, heading, _order_link)
        name = active_freelancers(db)[target_id].match_name if on_behalf else ""
    else:
        data = commission_rows(db, target_id, month, basis)
        view = open_month_view(db, viewer, data, heading, closings[0].month if closings else None, _order_link)
        name = data["freelancer"]["match_name"] if on_behalf else ""

    next_month = _shift_month(month, 1)
    return render_template(
        "sales_commission/my_commission.html",
        **view,
        viewing_name=name,
        month_label=f"{month[:4]}년 {int(month[5:7])}월",
        prev_url=link(month=_shift_month(month, -1)),
        # 시공비를 기다리다 다음 달로 넘어간 줄도 볼 수 있게 이번 달의 다음 달까지 열어 둔다.
        next_url=link(month=next_month) if next_month <= _shift_month(this_month, 1) else "",
        basis_links=[
            {"label": "시공 완료 기준", "url": link(basis=BASIS_COMPLETION), "active": basis == BASIS_COMPLETION},
            {"label": "실측일 기준", "url": link(basis=BASIS_MEASUREMENT), "active": basis == BASIS_MEASUREMENT},
        ],
        recent=_recent_view(closings, link),
    )


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "sales_commission_web.my_commission": my_commission,
}
