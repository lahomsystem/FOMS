"""거래명세서 초안을 열고 저장하고 발행 · 정정 · 취소한다 — DB 읽고 쓰기."""

from __future__ import annotations

import datetime
from typing import Any, Optional

from sqlalchemy import func

from foms.areas.partner_bills.schemas.statements import StatementError
from foms.services.partners.statements import DRAFT, ISSUED
from models import PartnerPayment, PartnerPriceList, PartnerStatement


def price_list_for(db, org_id: int, on_date: Optional[datetime.date]) -> Optional[PartnerPriceList]:
    """그 날짜 출고분에 쓸 판 — 적용 시작일이 그날 이전인 판 가운데 가장 새 판. 없으면 지금 판."""
    q = db.query(PartnerPriceList).filter(PartnerPriceList.partner_org_id == org_id,
                                          PartnerPriceList.status != "DRAFT")
    if on_date is not None:
        found = q.filter(PartnerPriceList.effective_from <= on_date).order_by(PartnerPriceList.version.desc()).first()
        if found is not None:
            return found
    return q.filter(PartnerPriceList.status == "ACTIVE").first()


def draft_of(db, order_id: int) -> Optional[PartnerStatement]:
    return db.query(PartnerStatement).filter(PartnerStatement.order_id == order_id,
                                             PartnerStatement.status == DRAFT).first()


def locked_draft(db, statement_id: int, base_version: Any) -> PartnerStatement:
    stmt = db.query(PartnerStatement).filter(PartnerStatement.id == statement_id).with_for_update().first()
    if stmt is None:
        raise StatementError("명세서를 찾을 수 없습니다.", 404)
    if stmt.status != DRAFT:
        raise StatementError("이미 발행한 명세서입니다. 고치려면 수정본을 만들어 주세요.", 409)
    if base_version is not None and str(base_version) != str(stmt.version):
        raise StatementError("그사이 다른 사람이 이 초안을 고쳤습니다. 화면을 새로 고친 뒤 다시 해 주세요.", 409)
    return stmt


def balance(db, org_id: int, *, exclude_ids: tuple[int, ...] = ()) -> int:
    """이 협력사 잔액 = 발행(ISSUED) 명세서 합 − 지우지 않은 입금 합(5단계 ``partner_payments``)."""
    q = db.query(func.coalesce(func.sum(PartnerStatement.total), 0)).filter(
        PartnerStatement.partner_org_id == org_id, PartnerStatement.status == ISSUED)
    if exclude_ids:
        q = q.filter(PartnerStatement.id.notin_(exclude_ids))
    paid = db.query(func.coalesce(func.sum(PartnerPayment.amount), 0)).filter(
        PartnerPayment.partner_org_id == org_id, PartnerPayment.voided_at.is_(None)).scalar()
    return int(q.scalar() or 0) - int(paid or 0)


def _next_doc_no(db, prefix: str, on_date: datetime.date) -> str:
    head = f"{prefix}-{on_date:%Y%m%d}-"
    taken = [n for (n,) in db.query(PartnerStatement.doc_no).filter(PartnerStatement.doc_no.like(head + "%")).all()]
    seqs = [int(n[len(head):]) for n in taken if n and n[len(head):].isdigit()]
    return f"{head}{(max(seqs) if seqs else 0) + 1:02d}"


def discard_draft(db, statement_id: int, base_version: Any) -> int:
    """초안 지우기(발행 전만) → 주문 id."""
    stmt = locked_draft(db, statement_id, base_version)
    order_id = stmt.order_id
    db.delete(stmt)
    db.flush()
    return order_id
