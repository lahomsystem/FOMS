"""받을 돈 셈과 원 표시."""

from __future__ import annotations

from foms.services.estimate_service import (
    _balance_after_payments,
    _overpaid_after_payments,
)

__all__ = ["balance", "overpaid", "won"]


def balance(total: int, deposit: int, discount: int = 0) -> int:
    """아직 받을 돈. 다 받았거나 더 받았으면 0 이다."""
    return _balance_after_payments(total, deposit, discount)


def overpaid(total: int, deposit: int, discount: int = 0) -> int:
    """받을 돈보다 더 들어온 돈. 총액이 아직 정해지지 않았으면(0 이하) 0 이다."""
    return _overpaid_after_payments(total, deposit, discount)


def won(value: int | None) -> str:
    """금액을 세 자리마다 쉼표를 찍어 보여 준다. 값이 없으면 "—" 이다."""
    return "—" if value is None else f"{value:,}"
