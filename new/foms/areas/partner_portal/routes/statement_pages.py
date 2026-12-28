"""협력사가 보는 거래명세서 화면."""

from __future__ import annotations

from flask import Response, abort, g, render_template, request, url_for

from foms.areas.partner_bills.service.drawing_card import drawing_card
from foms.areas.partner_bills.service.statement_partner import (
    ledger_csv,
    mark_viewed,
    partner_ledger,
    questions,
    visible_statement,
)
from foms.areas.partner_bills.service.statement_view import form_context, qr_data_uri
from foms.areas.partner_portal.service.drawing_confirm import final_drawings_for_partner
from foms.core.db import get_db
from foms.services.auth.partner_scope import partner_required
from models import Order, PartnerOrg


def _org() -> PartnerOrg:
    return get_db().query(PartnerOrg).filter(PartnerOrg.id == g.current_user.partner_org_id).first()


def _statement_or_404(db, statement_id: int):
    stmt = visible_statement(db, g.current_user.partner_org_id, statement_id)
    order = db.get(Order, stmt.order_id) if stmt is not None else None
    if stmt is None or order is None:
        abort(404)
    return stmt, order


def _context(db, stmt, order) -> dict:
    url = url_for("partner_statements_portal.view", statement_id=stmt.id, _external=True)
    return form_context(db, stmt, order, qr_svg=qr_data_uri(url))


@partner_required
def ledger():
    """월 장부."""
    return render_template("partner_portal/statements.html", org=_org(),
                           ledger=partner_ledger(get_db(), g.current_user.partner_org_id, request.args.get("month")))


@partner_required
def export():
    """월 장부 받기(CSV — 엑셀로 열림)."""
    ledger = partner_ledger(get_db(), g.current_user.partner_org_id, request.args.get("month"))
    response = Response(ledger_csv(ledger), mimetype="text/csv; charset=utf-8")
    response.headers["Content-Disposition"] = f"attachment; filename=statements-{ledger['month']}.csv"
    response.headers["Cache-Control"] = "private, no-store"
    return response


@partner_required
def view(statement_id: int):
    """명세서 보기 — 처음 열면 "열어 봄"을 남긴다."""
    db = get_db()
    stmt, order = _statement_or_404(db, statement_id)
    mark_viewed(stmt)
    db.commit()
    drawings = [drawing_card(f["no"], f) for f in final_drawings_for_partner(order) if f.get("key")]
    return render_template("partner_portal/statement_view.html", org=_org(), drawings=drawings,
                           questions=questions(db, stmt), **_context(db, stmt, order))


@partner_required
def print_form(statement_id: int):
    """양식 인쇄(2장)."""
    db = get_db()
    stmt, order = _statement_or_404(db, statement_id)
    return render_template("partner_portal/statement_form.html", **_context(db, stmt, order))
