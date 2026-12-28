"""협력사 입금을 적고 명세서에 나눠 붙인다 — DB 읽고 쓰기."""

from __future__ import annotations

from typing import Any

from models import PartnerPayment, PartnerStatement


def payment_rows(db, org_id: int, limit: int = 100) -> list[dict[str, Any]]:
    """최근 입금(지운 것 포함 — 회색)."""
    rows = db.query(PartnerPayment).filter(PartnerPayment.partner_org_id == org_id).order_by(
        PartnerPayment.paid_on.desc(), PartnerPayment.id.desc()).limit(limit).all()
    docs = {s.id: s.doc_no for s in db.query(PartnerStatement).filter(
        PartnerStatement.id.in_({r.statement_id for r in rows if r.statement_id}))} if rows else {}
    return [{"id": r.id, "paid_on": r.paid_on.isoformat(), "amount": int(r.amount), "memo": r.memo or "",
             "doc_no": docs.get(r.statement_id, ""), "voided": r.voided_at is not None, "void_reason": r.void_reason or ""}
            for r in rows]
