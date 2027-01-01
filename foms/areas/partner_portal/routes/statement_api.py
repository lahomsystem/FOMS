"""협력사가 거래명세서를 확인하고 문의하는 주소."""

from __future__ import annotations

from flask import g, jsonify, request
from sqlalchemy.exc import SQLAlchemyError

from foms.areas.partner_bills.service.statement_partner import ack, ask, questions, visible_statement
from foms.areas.partner_bills.service.statements import StatementError
from foms.areas.partner_portal.routes.gate import fail
from foms.core.db import get_db
from foms.services.auth.partner_scope import partner_required
from foms.services.error_logging import log_handled_exception
from models import SecurityLog

_FAILED = "보내지 못했습니다. 잠시 뒤 다시 시도해 주세요."


def _refused(exc: StatementError | SQLAlchemyError):
    """확인 · 문의가 막혔을 때의 답."""
    if isinstance(exc, StatementError):
        return fail(str(exc), exc.status)
    log_handled_exception("협력사 명세서 확인 · 문의")
    return fail(_FAILED, 500)


def _log(db, action: str, stmt, message: str, **detail) -> None:
    db.add(SecurityLog(user_id=g.current_user.id, action=action, target_type="partner_statement",
                       target_id=int(stmt.id), message=message,
                       detail={"partner_org_id": stmt.partner_org_id, "order_id": stmt.order_id,
                               "doc_no": stmt.doc_no, **detail}))


@partner_required
def api_ack(statement_id: int):
    """명세서 확인했어요."""
    db = get_db()
    stmt = visible_statement(db, g.current_user.partner_org_id, statement_id)
    if stmt is None:
        return fail("명세서를 찾을 수 없습니다.", 404)
    try:
        if ack(stmt, g.current_user.id):
            _log(db, "PARTNER_STATEMENT_ACKED", stmt, f"협력사 명세서 확인: {stmt.doc_no}")
        db.commit()
    except (StatementError, SQLAlchemyError) as exc:
        db.rollback()
        return _refused(exc)
    return jsonify({"success": True, "data": {"acked": True}, "error": None})


@partner_required
def api_ask(statement_id: int):
    """금액 문의 — 줄을 골라 묻는다."""
    db = get_db()
    stmt = visible_statement(db, g.current_user.partner_org_id, statement_id)
    if stmt is None:
        return fail("명세서를 찾을 수 없습니다.", 404)
    body = request.get_json(silent=True)
    body = body if isinstance(body, dict) else {}
    try:
        question = ask(db, stmt, g.current_user.id, body.get("line_ref"), body.get("text"))
        _log(db, "PARTNER_STATEMENT_QUESTION", stmt, f"협력사 명세서 금액 문의: {stmt.doc_no}",
             question_id=question.id, line_ref=question.line_ref)
        db.commit()
    except (StatementError, SQLAlchemyError) as exc:
        db.rollback()
        return _refused(exc)
    return jsonify({"success": True, "data": {"questions": questions(db, stmt)}, "error": None})
