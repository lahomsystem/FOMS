"""직원의 거래명세서 화면."""

from __future__ import annotations

from flask import abort, g, make_response, render_template, request

from foms.areas.partner_bills.service.statement_view import form_context
from foms.areas.partner_bills.service.statements import can_manage_statements
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.common.erp_shell_http import apply_erp_shell_fragment_headers, wants_erp_shell_tab_body
from models import Order, PartnerOrg, PartnerStatement


def _guard() -> None:
    if not can_manage_statements(getattr(g, "current_user", None)):
        abort(403)


@login_required
def erp_partner_statements():
    """발행 대기 · 발행함 목록."""
    _guard()
    template = ("partner_bills/partials/statements_body.html" if wants_erp_shell_tab_body(request)
                else "partner_bills/statements.html")
    focus_order = request.args.get("order", type=int)  # 알림이 짚은 주문 — 화면(JS)이 목록이 그려진 뒤 그 줄을 짚는다
    response = make_response(render_template(template, erp_sub_nav_active="partner_statements",
                                             focus_order=focus_order if focus_order and focus_order > 0 else None))
    apply_erp_shell_fragment_headers(response, request)
    return response


@login_required
def erp_partner_statement(statement_id: int):
    """명세서 한 장(고치기 · 발행 · 수정본 · 취소)."""
    _guard()
    stmt = get_db().get(PartnerStatement, statement_id)
    if stmt is None:
        abort(404)
    response = make_response(render_template("partner_bills/statement_edit.html", statement_id=statement_id,
                                             order_id=stmt.order_id, erp_sub_nav_active="partner_statements"))
    response.headers["Cache-Control"] = "private, no-store"
    return response


@login_required
def erp_partner_statement_print(statement_id: int):
    """양식 인쇄(초안은 "초안" 표시가 찍힌다)."""
    _guard()
    db = get_db()
    stmt = db.get(PartnerStatement, statement_id)
    order = db.get(Order, stmt.order_id) if stmt is not None else None
    if stmt is None or order is None:
        abort(404)
    response = make_response(render_template("partner_portal/statement_form.html", **form_context(db, stmt, order)))
    response.headers["Cache-Control"] = "private, no-store"
    return response


@login_required
def erp_partner_option_fill(order_id: int):
    """단가표 전 협력사 주문 — 품목마다 단가표 제품 · 옵션 채우기."""
    _guard()
    order = get_db().query(Order.id).filter(Order.id == order_id, Order.active_filter(),
                                             Order.partner_org_id.isnot(None)).first()
    if order is None:
        abort(404)
    response = make_response(render_template("partner_bills/option_fill.html", order_id=order_id,
                                             erp_sub_nav_active="partner_statements"))
    response.headers["Cache-Control"] = "private, no-store"
    return response


@login_required
def erp_partner_width_presets():
    """빼는 폭 단추 관리 — 협력사를 고르고 단추를 더하거나 지운다(값은 JS 가 API 로 읽고 쓴다)."""
    _guard()
    orgs = get_db().query(PartnerOrg.id, PartnerOrg.name).order_by(PartnerOrg.name).all()
    wanted = request.args.get("org", type=int)
    current = next((o.id for o in orgs if o.id == wanted), orgs[0].id if orgs else None)
    response = make_response(render_template("partner_bills/width_presets.html", orgs=orgs, current_org=current,
                                             erp_sub_nav_active="partner_statements"))
    response.headers["Cache-Control"] = "private, no-store"
    return response
