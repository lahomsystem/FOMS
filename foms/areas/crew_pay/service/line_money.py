"""품목 줄 하나의 자동 금액을 셈하고 담당자가 고친 값을 덮는다."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from fractions import Fraction
from typing import Any, Mapping, Optional

from foms.areas.crew_pay.schemas.line_types import (
    CATEGORY_NOT_INSTALL,
    ItemIn,
    LineOverride,
    PRICE_REASONS,
    REASON_NO_CATEGORY,
    REASON_NO_RATE,
    REASON_NOT_INSTALL,
)
from foms.areas.crew_pay.service.classify import price_version, unit_price
from foms.areas.crew_pay.service.sized import sized_price
from foms.areas.crew_pay.service.units import round_won, to_fraction

__all__ = ["AutoPrice", "apply_override", "auto_price"]


@dataclass(frozen=True)
class AutoPrice:
    """단가표로 셈한 값. ``checks`` 가 있으면 사람이 봐야 하는 까닭이다."""

    price: Optional[int] = None
    amount: Optional[int] = None
    label: Optional[str] = None
    checks: tuple[str, ...] = ()


def auto_price(config: Mapping[str, Any], item: ItemIn, category: Optional[str], day: str, *,
               units: Fraction, share: Fraction, part: Fraction) -> AutoPrice:
    """한 분 몫(``share``)의 자동 금액. ``part`` 는 재시공 품목이면 절반, 아니면 1 이다."""
    if category is None:
        return AutoPrice(checks=(REASON_NO_CATEGORY,))
    if category == CATEGORY_NOT_INSTALL:
        return AutoPrice(amount=0, checks=(REASON_NOT_INSTALL,))
    price = unit_price(config, category, day)
    sized = sized_price(category, item.name, item.width_mm, units, price_version(config, day), REASON_NO_RATE)
    if sized is not None:   # 크기별 값(§5.1.3-1) — 품목 하나 값을 우리 기사님 몫(share/units)으로 나눈다
        if sized.reason is not None or units <= 0:
            return AutoPrice(checks=(sized.reason or REASON_NO_RATE,))
        return AutoPrice(amount=round_won(sized.amount * share * part / units), label=sized.label)
    if price is None:
        return AutoPrice(checks=(REASON_NO_RATE,))
    return AutoPrice(price=price, amount=round_won(share * price * part))


def _same_units(given: Fraction, share: Fraction) -> bool:
    """넣은 자수가 자동 몫 자수와 같은가. 화면은 몫을 소수 둘째 자리까지 보이므로(달 화면 ``_num``) 그 자리로
    사사오입한 몫과 같아도 같은 것으로 본다 — 단가만 바꾸면서 보이던 자수를 그대로 보낸 경우다."""
    if given == share:
        return True
    shown = (Decimal(share.numerator) / Decimal(share.denominator)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return given == Fraction(shown)


def apply_override(ov: Optional[LineOverride], share: Fraction, price: Optional[int], auto: Optional[int],
                   checks: list[str]) -> tuple[Fraction, Optional[int], Optional[int], list[str], bool]:
    """품목 줄에 직접 고침을 덮는다(§5.1.7) → ``(줄 자수, 단가, 쓰는 금액, 걸린 까닭, 자수를 바꿨는가)``.

    - 금액 직접: 금액만 바뀐다. 자수는 그대로라 하루 5자 판정도 그대로다.
    - 단가 · 자수: 고친 자수가 자동 몫과 다를 때만 자수를 바꾼 것으로 친다(같으면 단가만 고친 것 — 몫 그대로).
      단가를 모르면(분류 없음 · 단가 없음 · 시공비 아님에 단가를 안 넣음) 금액도 모른다(None — 합계에서 빠진다).
    - 단가 · 금액을 넣으면 단가 쪽 까닭(:data:`PRICE_REASONS`)이 풀린다. 이름 쪽 까닭은 그대로 남는다.
    """
    if ov is None:
        return share, price, auto, checks, False
    if ov.amount is not None:
        amount = int(ov.amount)
        if amount < 0:
            raise ValueError("직접 넣는 금액은 0 보다 작을 수 없습니다")
        return share, price, amount, [c for c in checks if c not in PRICE_REASONS], False
    line_units, changed = share, False
    if ov.units is not None:
        given = to_fraction(ov.units)
        if given < 0:
            raise ValueError("자수는 0 보다 작을 수 없습니다")
        if not _same_units(given, share):
            line_units, changed = given, True
    if ov.unit_price is not None:
        price = int(ov.unit_price)
        if price < 0:
            raise ValueError("단가는 0 보다 작을 수 없습니다")
        checks = [c for c in checks if c not in PRICE_REASONS]
    return line_units, price, (round_won(line_units * price) if price is not None else None), checks, changed
