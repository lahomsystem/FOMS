"""주문 문서에서 현금영수증을 요청받았는지, 발행했는지 읽는다."""

from __future__ import annotations

from typing import Any

from foms.areas.settlement.schemas import ReceiptState
from foms.areas.settlement.service.order_money import payment_of

__all__ = ["receipt_issued", "receipt_state"]


def receipt_issued(doc: dict[str, Any]) -> bool:
    """현금영수증을 발행했다고 적혀 있는지."""
    settlement = doc.get("settlement")
    receipt = settlement.get("cash_receipt") if isinstance(settlement, dict) else None
    return bool(isinstance(receipt, dict) and receipt.get("issued"))


def receipt_state(doc: dict[str, Any]) -> ReceiptState:
    """현금영수증 상태. 발행했으면 요청이 적혀 있어도 발행함이다."""
    if receipt_issued(doc):
        return "issued"
    requested = str(payment_of(doc).get("cash_receipt") or "").strip()
    return "requested" if requested else "none"
