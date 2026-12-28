"""주문에 붙는 표시를 읽는다."""

from __future__ import annotations

from typing import Any


def is_erp_order_record(order: Any) -> bool:
    """ERP 주문인지."""
    return bool(getattr(order, "is_erp_order", False))


def is_erp_draft_structured_data(structured_data: Any) -> bool:
    """structured_data 에 ERP 초안 표시가 있는지."""
    if not isinstance(structured_data, dict):
        return False
    meta = structured_data.get("meta")
    return isinstance(meta, dict) and meta.get("draft") is True


def is_erp_order_draft(order: Any) -> bool:
    """아직 등록하지 않은 ERP 초안인지."""
    if not is_erp_order_record(order):
        return False
    if str(getattr(order, "status", "") or "").upper() == "DRAFT":
        return True
    return is_erp_draft_structured_data(getattr(order, "structured_data", None))
