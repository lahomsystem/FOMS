"""자수를 정확한 분수로 다루고 원 단위로 반올림한다."""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from fractions import Fraction
from typing import Any

__all__ = ["one_decimal", "round_won", "to_fraction", "units_number", "units_text"]


def to_fraction(value: Any) -> Fraction:
    """자수 값을 분수로. ``float`` 는 출고 화면 값 그대로 쓰려고 ``Decimal(str(값))`` 을 거친다(§5.1.1 주의 4)."""
    if isinstance(value, Fraction):
        return value
    if isinstance(value, float):
        return Fraction(Decimal(str(value)))
    if isinstance(value, (int, Decimal)):
        return Fraction(value)
    text = str(value or "").strip()
    return Fraction(Decimal(text)) if text else Fraction(0)


def units_text(value: Any) -> str:
    """자수를 글로(``'3'`` · ``'2.5'``) — 확인 필요 항목에 실어 화면이 시공비 없음 확정 snapshot 에 그대로 보낸다.
    계산이 견주는 값(:func:`to_fraction`)과 똑같은 수라 그 확정이 바로 맞는다."""
    fr = to_fraction(value)
    return format((Decimal(fr.numerator) / Decimal(fr.denominator)).normalize(), "f")


def round_won(value: Any) -> int:
    """원 단위 사사오입(``ROUND_HALF_UP`` — 0.5 는 늘 위로, 음수는 0 에서 멀어지게). 파이썬 ``round()`` 는 쓰지 않는다."""
    fr = value if isinstance(value, Fraction) else to_fraction(value)
    sign = -1 if fr < 0 else 1
    fr = abs(fr)
    return sign * ((2 * fr.numerator + fr.denominator) // (2 * fr.denominator))


def units_number(value: Any) -> Decimal:
    """화면 자료에 적힌 자수를 수로. 빈 칸은 0."""
    return Decimal(str(value)) if value not in (None, "") else Decimal(0)


def one_decimal(value: Decimal) -> float:
    """소수 한 자리로 사사오입한다."""
    return float(value.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))
