"""프리랜서 본인이 보는 내 수수료 화면의 주소."""

from __future__ import annotations

from typing import Any, Optional

from flask import abort, g, render_template, request, url_for

from foms.areas.commission.schemas.numbers import as_int
from foms.areas.commission.queries.closings import recent_closings
from foms.areas.commission.service.closing import STATUS_PAID, closing_payload
from foms.areas.commission.service.my_page import (
    _MONTH_RE,
    _line_view,
    _recent_view,
    _row_view,
    _shift_month,
    _short_date,
    _tax_line,
    _won,
)
from foms.areas.commission.service.read_model import (
    BASES,
    BASIS_COMPLETION,
    BASIS_MEASUREMENT,
    STATE_DONE,
    STATE_FORECAST,
    commission_rows,
)
from foms.areas.commission.service.statement_detail import order_details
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


@login_required
def my_commission():
    """프리랜서 한 명 · 달 하나의 수수료(기본: 지난달 · 시공 완료 기준)."""
    db = get_db()
    target_id, on_behalf = _target_user_id(db, getattr(g, "current_user", None))
    this_month = get_today_kst().strftime("%Y-%m")
    last_month = _shift_month(this_month, -1)
    month = request.args.get("month", "")
    basis = request.args.get("basis", "")
    order_month = (_month_for_order(db, request.args.get("order", type=int), getattr(g, "current_user", None))
                   if not month else None)
    if order_month:  # 차감 알림에서 왔다 — 그 주문이 든 달을 연다(D17 · T8 스테이징 지적)
        month, basis = order_month
    month = month if _MONTH_RE.match(month) else last_month
    basis = basis if basis in BASES else BASIS_COMPLETION

    closings = recent_closings(db, target_id)
    closed = next((c for c in closings if c.month == month), None) if basis == BASIS_COMPLETION else None
    latest = closings[0].month if closings else None

    month_no = int(month[5:7])
    if basis == BASIS_MEASUREMENT:
        heading = f"{month_no}월 실측분 — 마감 전 줄은 예상이에요"
    elif month == last_month:
        heading = "이번 10일 받을 돈"
    else:
        heading = f"{month_no}월 시공 완료분"

    extra = {"user_id": target_id} if on_behalf else {}

    def link(**args: str) -> str:
        return url_for("sales_commission_web.my_commission", **{"month": month, "basis": basis, **args, **extra})

    if closed is not None:  # 마감한 달 — 굳힌 스냅샷만 보인다(회계팀 내려받기 파일과 같은 숫자)
        snap = closing_payload(closed)
        total = int(snap["gross"])
        view = {
            "heading": f"{heading} · 확정",
            "total_text": f"{_won(total)}원",
            "tax_line": _tax_line(total, snap["tax_type"], net=int(snap["net"])),
            "paid_text": f"지급 완료 {_short_date(snap['paid_at'])}" if snap["status"] == STATUS_PAID else "",
            "pending_note": "",
            "rows": [],
        }
        lines = [line for line in snap["lines"] if isinstance(line, dict)]
        details = order_details(db, getattr(g, "current_user", None), [line.get("order_id") for line in lines])
        view["rows"] = [_line_view(line, details.get(as_int(line.get("order_id")) or 0)) for line in lines]
        name = active_freelancers(db)[target_id].match_name if on_behalf else ""
    else:
        data = commission_rows(db, target_id, month, basis)
        rows = data["rows"]
        if basis == BASIS_MEASUREMENT:
            total = sum(int(r["commission"]) for r in rows
                        if r["commission"] is not None and r["state"] in (STATE_DONE, STATE_FORECAST))
        else:
            total = int(data["summary"]["total_commission"])
        # 이 달보다 늦은 마감이 있으면 이 달 몫은 이미 그 마감에 들어갔다 — "마감 전" 이 아니다.
        unclosed = basis == BASIS_COMPLETION and (latest is None or latest < month)
        view = {
            "heading": heading,
            "total_text": f"{_won(total)}원",
            "tax_line": _tax_line(total, data["freelancer"]["tax_type"]),
            "paid_text": "",
            "pending_note": "아직 마감 전이라 바뀔 수 있어요." if unclosed else "",
            "rows": [],
        }
        details = order_details(db, getattr(g, "current_user", None), [r["order_id"] for r in rows])
        view["rows"] = [_row_view(r, basis, details.get(int(r["order_id"]))) for r in rows]
        name = data["freelancer"]["match_name"] if on_behalf else ""

    next_month = _shift_month(month, 1)
    return render_template(
        "sales_commission/my_commission.html",
        **view,
        viewing_name=name,
        month_label=f"{month[:4]}년 {month_no}월",
        prev_url=link(month=_shift_month(month, -1)),
        # 마감 뒤 넘어간 줄(시공비 기다림)은 다음 달 화면에 나오므로 이번 달 다음 달까지 갈 수 있게 둔다(T11).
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
