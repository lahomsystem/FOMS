"""받을 잔금을 셈한다."""

from __future__ import annotations

from typing import Any

from foms.areas.order_rules.service.display_fields import erp_payment_amount_from_structured
from foms.areas.order_rules.schemas.document import ensure_dict
from foms.services.erp_template_filters import payment_confirmed_bool
from foms.services.estimate_service import _extract_discount_amount, _extract_free_input_amount


def to_int(value: Any) -> int | None:
    """'1,410,000원' 같은 문자열/숫자를 int로. 실패 시 None."""
    if value is None:
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    try:
        return int(float(str(value).replace(",", "").replace("원", "").strip()))
    except (TypeError, ValueError):
        return None


def balance_remaining(sd: dict) -> int | None:
    """주문에 적힌 잔금(원). pricing · totals 의 balance 를 먼저 보고, 없으면 품목 합계에서 계약금을 뺀다. [잔금 확인]은 보지 않는다."""
    pricing = sd.get("pricing") if isinstance(sd.get("pricing"), dict) else {}
    totals = sd.get("totals") if isinstance(sd.get("totals"), dict) else {}
    for raw in (totals.get("final_amount"), totals.get("balance_amount"), pricing.get("balance"), totals.get("balance"), sd.get("balance")):
        n = to_int(raw)
        if n is not None:
            return n
    items_total = erp_payment_amount_from_structured(sd)
    deposit = to_int(totals.get("deposit_amount") or totals.get("deposit") or pricing.get("deposit"))
    if items_total is not None and deposit is not None:
        free_input = _extract_free_input_amount(sd)
        discount = _extract_discount_amount(sd)
        return max(0, items_total + free_input - deposit - discount)
    return None


def balance_due(sd: dict) -> int:
    """아직 받지 못한 잔금(원). [잔금 확인]을 눌렀거나 금액을 모르면 0."""
    if payment_confirmed_bool(ensure_dict(sd.get("payment")).get("balance_confirmed")):
        return 0
    return max(0, balance_remaining(sd) or 0)
