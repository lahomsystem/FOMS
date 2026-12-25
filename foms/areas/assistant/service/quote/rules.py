"""AI 견적에만 얹는 가격 규칙 층.

화면 계산기는 그대로 두고 가로를 고쳐서 부른다. 30cm 단가 제품에만 적용하고 다른 가격 방식은 그대로 계산한다.
제품의 '견적 규칙 종류' 칸에 따른다.
- hinge: 여닫이 최소 길이 값으로 계산한다. 반통 기준 이상 최소 길이 미만이면 '반통' 추가 옵션을 더한다.
- slide: 슬라이딩 최소 길이 값으로 계산한다.
- linear: 남는 mm 를 cm 로 올려 30cm 단가를 cm 비례로 계산한다.
- floor: 제품 칸 '최소 길이(mm)' 값으로 계산한다. 그 칸이 비면 모름으로 본다.
- none: 최소 길이가 없다.
- 빈 칸: 이름에 '슬라이딩' 이 있으면 slide, 아니면 모름. 모름은 슬라이딩 최소 미만이면 사람에게 넘긴다.
linear 가 아니면 남는 mm 는 10mm 단위로 올린다. 값을 낼 수 없으면 NeedsHuman 을 던진다.
최소 길이 · 반통 기준은 rule_settings.quote_limits 가 주고, 설정이 없으면 코드 상수를 쓴다.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction
from typing import Any, Mapping, Optional, Sequence

from foms.services.wdcalculator.pricing import compute_estimate, js_number, won

__all__ = [
    "DEFAULT_LIMITS", "HALF_FEE_MARK", "HINGE_HALF_MM", "HINGE_MIN_MM", "HUMAN_HALF_FEE", "HUMAN_MIN_WIDTH", "MIN_FIELD",
    "RULES", "RULE_FIELD", "RULE_FLOOR", "RULE_HINGE", "RULE_LINEAR", "RULE_NONE", "RULE_SLIDE", "RULE_UNKNOWN",
    "SLIDE_MIN_MM", "UNKNOWN_MIN_MM", "NeedsHuman", "QuoteLimits", "RulePrice", "floor_mm", "half_fee_row", "price",
    "rule_of", "rounded_width",
]
RULE_FIELD = "quote_rule"  # 제품 칸 이름(계산기 제품 설정 화면 '견적 규칙 종류')
RULE_HINGE, RULE_SLIDE, RULE_LINEAR, RULE_NONE, RULE_UNKNOWN = "hinge", "slide", "linear", "none", "unknown"
RULE_FLOOR = "floor"  # 최소 길이 직접(제품 칸 :data:`MIN_FIELD`)
RULES: tuple[str, ...] = (RULE_HINGE, RULE_SLIDE, RULE_LINEAR, RULE_NONE, RULE_FLOOR)
MIN_FIELD = "quote_min_mm"  # 제품 칸 이름(계산기 제품 설정 화면 '최소 길이(mm)' — ``floor`` 규칙만 쓴다)
HINGE_MIN_MM, SLIDE_MIN_MM, UNKNOWN_MIN_MM = 1500, 2400, 2400
HUMAN_MIN_WIDTH = "quote_min_width"  # 최소 길이 미만(모름) — 사람에게
HINGE_HALF_MM = 1200  # 여닫이 이 가로부터 1500mm 미만까지는 1.5통 비규격 제작(반통 추가), 그 아래는 1통
HALF_FEE_MARK = "반통"  # 반통 추가비 옵션을 찾는 말(계산기 추가 옵션 이름 — 금액은 코드에 두지 않는다)
HUMAN_HALF_FEE = "quote_half_fee_missing"  # 반통 추가비 옵션이 없거나 둘 이상 · 0원 — 사람에게
_SLIDE_NAME = "슬라이딩"


class NeedsHuman(ValueError):
    """규칙으로 값을 낼 수 없다 — 사람에게(``args[0]`` = 까닭 코드)."""


@dataclass(frozen=True)
class QuoteLimits:
    """최소 길이 · 반통 기준(mm). 처음 값 = 코드 상수(설정이 없을 때 — 바뀜 0). '모름' 최소는 슬라이딩 최소를 따른다."""

    hinge_min_mm: int = HINGE_MIN_MM
    slide_min_mm: int = SLIDE_MIN_MM
    hinge_half_mm: int = HINGE_HALF_MM

    @property
    def unknown_min_mm(self) -> int:
        """규칙 칸이 빈 '모름' 제품의 최소(슬라이딩 최소와 같다 — :data:`UNKNOWN_MIN_MM`)."""
        return self.slide_min_mm


DEFAULT_LIMITS = QuoteLimits()


@dataclass(frozen=True)
class RulePrice:
    """한 후보 · 한 가로의 AI 견적 값. ``width_used`` = 계산에 쓴 가로(mm), ``note`` = 고친 까닭(없으면 빈 글)."""

    amount: int
    width_used: int
    note: str = ""


def floor_mm(product: Mapping[str, Any]) -> int:
    """제품 칸 :data:`MIN_FIELD` — 0 < 값 ≤ 100m 인 정수만, 아니면 0(없음)."""
    value = product.get(MIN_FIELD)
    ok = isinstance(value, int) and not isinstance(value, bool) and 0 < value <= 100_000
    return value if ok else 0


def rule_of(product: Mapping[str, Any]) -> str:
    """제품의 견적 규칙 — 칸 값, 비었으면 이름에 '슬라이딩'이 있으면 ``slide``, 그 밖은 ``unknown``(모름).
    ``floor`` 인데 최소 길이 칸(:func:`floor_mm`)이 없으면 ``unknown``."""
    value = product.get(RULE_FIELD)
    if value == RULE_FLOOR and not floor_mm(product):
        return RULE_UNKNOWN
    if value in RULES:
        return value
    return RULE_SLIDE if _SLIDE_NAME in str(product.get("name") or "") else RULE_UNKNOWN


def rounded_width(width: int) -> int:
    """남는 mm 를 cm 로 올린 가로(10mm 단위 올림)."""
    return -(-int(width) // 10) * 10


def _screen(product: Mapping[str, Any], width: int, options: Sequence[Mapping[str, Any]],
            products: Sequence[Mapping[str, Any]]) -> int:
    """화면 계산 값(원) — 제품 하나 · 가로 하나 · 옵션 줄. 화면이 그 제품을 못 담으면(id 꼴) ``failed``, 0원이면 ``zero``."""
    got = compute_estimate([{"mode": "select", "productId": product.get("id"), "widthMm": width,
                             "additionalFees": []}], products, options)
    if got.components != 1:
        raise ValueError("failed")
    if not math.isfinite(got.total_price_collect) or got.base_price_collect <= 0:
        raise ValueError("zero")
    amount = won(got.total_price_collect)
    if won(got.base_price_collect) <= 0 or amount <= 0:
        raise ValueError("zero")
    return amount


def _linear(product: Mapping[str, Any], width: int, options: Sequence[Mapping[str, Any]],
            products: Sequence[Mapping[str, Any]]) -> RulePrice:
    """cm 비례 — 반올림(30cm 단가 × cm ÷ 30) + 화면 옵션 값."""
    price_30 = js_number(product.get("price_30cm"))
    if not math.isfinite(price_30) or price_30 <= 0:
        raise ValueError("zero")
    cm = -(-int(width) // 10)
    exact = Fraction(str(price_30)) * cm / 30
    base = math.floor(exact + Fraction(1, 2))
    extra = compute_estimate([], products, options).additional_price
    if base <= 0 or not math.isfinite(extra):
        raise ValueError("zero")
    return RulePrice(won(base + extra), cm * 10, f"cm 비례 {cm:,}cm")


def half_fee_row(categories: Sequence[Any]) -> Optional[dict[str, Any]]:
    """계산기 추가 옵션 가운데 이름에 :data:`HALF_FEE_MARK` 가 든 옵션 하나 → 화면 옵션 줄(수량 1). 없거나 둘 이상 · 0원 이하면 ``None``."""
    found = [{"name": f"{c.get('name')} > {o.get('name')}", "price": o.get("price"), "quantity": 1}
             for c in categories or () if isinstance(c, Mapping)
             for o in c.get("options") or () if isinstance(o, Mapping) and HALF_FEE_MARK in str(o.get("name") or "")]
    if len(found) != 1:
        return None
    value = found[0]["price"]
    ok = not isinstance(value, bool) and isinstance(value, (int, float)) and math.isfinite(value) and value > 0
    return found[0] if ok else None


def price(product: Mapping[str, Any], width: int, options: Sequence[Mapping[str, Any]],
          products: Sequence[Mapping[str, Any]], *, categories: Sequence[Any] = (),
          limits: QuoteLimits = DEFAULT_LIMITS) -> RulePrice:
    """AI 견적 값 하나(모듈 설명의 규칙). ``categories`` = 계산기 추가 옵션 목록(반통 추가비를 찾는다), ``limits`` = 최소
    길이 · 반통 기준(처음 값은 코드 상수).

    Raises:
        NeedsHuman: 최소 길이 미만(모름) · 반통 추가비 옵션이 없음. ValueError: ``zero``(0원) · ``failed``(화면이 제품을 못 담음).
    """
    if product.get("pricing_type") != "30cm":
        return RulePrice(_screen(product, width, options, products), int(width))
    rule = rule_of(product)
    if rule == RULE_LINEAR:
        return _linear(product, width, options, products)
    if rule == RULE_UNKNOWN and width < limits.unknown_min_mm:
        raise NeedsHuman(HUMAN_MIN_WIDTH)
    floor = {RULE_HINGE: (limits.hinge_min_mm, "여닫이 "), RULE_SLIDE: (limits.slide_min_mm, "슬라이딩 "),
             RULE_FLOOR: (floor_mm(product), "")}.get(rule)
    if floor is not None and width < floor[0]:
        rows, note = list(options), f"{floor[1]}최소 {floor[0]:,}mm 값"
        if rule == RULE_HINGE and width >= limits.hinge_half_mm:
            fee = half_fee_row(categories)
            if fee is None:
                raise NeedsHuman(HUMAN_HALF_FEE)
            rows.append(fee)
            note = (f"여닫이 {limits.hinge_half_mm:,}~{limits.hinge_min_mm:,}mm 미만은 1.5통 비규격 제작 — "
                    f"{limits.hinge_min_mm:,}mm 값 + 반통 추가 {won(js_number(fee['price'])):,}원")
        return RulePrice(_screen(product, floor[0], rows, products), floor[0], note)
    used = rounded_width(width)
    return RulePrice(_screen(product, used, options, products), used, "" if used == width else "10mm 단위 올림")
