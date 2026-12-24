"""설치 시공비 — 크기별 값 품목(공틀도어 · 냉장고장 리폼 · 이전 시공 · 홈바장 5자 미만, 설계서 §5.1.3-1).

1자 단가가 아니라 규격 가로 · 자수 구간으로 값이 정해지는 품목을 셈한다(2026-12-14 사장님 결정).
구간을 가르는 기준(1500 · 2300 · 8자 …)은 분류를 가르는 높이 기준처럼 코드에 두고, 원 값은 늘 그날 단가표
``extras`` 의 열쇠(``gongtle_1500`` …)에서 읽는다 — 단가 숫자는 코드에 두지 않는다(저장소 공개, §5.2.1).

- 공틀도어: 가로 1500 까지 기본 값, 1500 을 넘는 몫은 300mm(1자)마다 1자 값을 더한다. 1자가 안 되는 몫은 버린다
  (1700 → 기본만, 1800 → 기본 + 1자).
- 냉장고장 리폼: 가로 2300 이하 · 2600 이하 · 3000 이하 세 칸.
- 이전 시공: 자수 8자 이하 · 13자 이하 두 칸.
- 홈바장: 분류가 주문가구이고 이름에 '홈바'가 있는데 자수가 5자 미만이면 홈바장 한 개 값(5자 이상은 1자 단가 그대로).

이름에 '+' 가 있거나(한 줄에 두 제품) 가로 · 자수를 못 읽거나 단가표 칸보다 크면 셈하지 않고 확인 필요로 보낸다.
순수 함수만 둔다(DB · Flask 없음).
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from typing import Any, Mapping, Optional

from foms.services.installer_pay.classify import match_key

__all__ = ["REASON_SIZE_CHECK", "SizedPrice", "house_fill", "is_sized_item", "sized_price"]

#: 확인 필요 까닭(화면 글) — 크기를 못 읽었거나 단가표 칸 밖이다.
REASON_SIZE_CHECK = "크기 확인 필요"

#: 공틀도어 — 기본 값이 덮는 가로(mm)와 더하는 한 칸(mm, 1자).
GONGTLE_BASE_MM = 1500
GONGTLE_STEP_MM = 300
#: 냉장고장 리폼 — (가로 이하 mm, 단가표 열쇠).
FRIDGE_REFORM_TIERS: tuple[tuple[int, str], ...] = ((2300, "fridge_reform_2300"), (2600, "fridge_reform_2600"),
                                                     (3000, "fridge_reform_3000"))
#: 이전 시공 — (자수 이하, 단가표 열쇠).
MOVE_TIERS: tuple[tuple[int, str], ...] = ((8, "move_8"), (13, "move_13"))
#: 홈바장 — 이 자수 미만이면 한 개 값.
HOMEBAR_MIN_UNITS = 5


def is_sized_item(category: Optional[str], item_name: Any, units: Fraction) -> bool:
    """크기별 값으로 셈하는 품목인가(값을 못 냈어도 — 확인 필요 줄도 포함).

    고객 한 집 최소 자수(설계서 §5.1.2 '나')에서 이 품목은 자수만 집 합계에 넣고 채움 바탕 금액에는 넣지 않는다 —
    기본값(공틀 1500 이하 · 홈바장 5자 미만 등)이 이미 그 품목의 최소 값이다.
    """
    if category in ("공틀도어", "냉장고장 리폼", "이전 시공"):
        return True
    return category == "주문가구" and "홈바" in match_key(item_name) and 0 < units < HOMEBAR_MIN_UNITS


@dataclass(frozen=True)
class SizedPrice:
    """크기별 값 결과. ``amount`` 는 품목 하나 값(사람 몫으로 나누기 전), ``reason`` 이 있으면 셈하지 않는다."""

    amount: Optional[int] = None
    label: Optional[str] = None
    reason: Optional[str] = None


def house_fill(lines: list, min_units: Fraction) -> tuple[Fraction, Optional[Fraction], bool]:
    """고객 한 집(같은 주문) 줄들 → ``(채운 뒤 집 자수, 채움 분수 또는 None, 보류인가)``. 채울 집이 아니면 채움 None."""
    units = sum((line.units for line in lines), Fraction(0))
    if not 0 < units < min_units:
        return units, None, False
    plain = [line for line in lines if not is_sized_item(line.category, line.item_name, line.item_units)]
    plain_units = sum((line.units for line in plain), Fraction(0))
    if plain_units <= 0:
        return units, None, False   # 크기별 값 품목만 한 집 — 기본값이 최소 값이다
    if not all(line.countable for line in lines):
        return units, None, True
    base = sum(int(line.amount) for line in plain)
    return min_units, Fraction(base) * (min_units - units) / plain_units, False


def _extra_price(version: Mapping[str, Any], key: str) -> Optional[int]:
    items = version.get("extras") if isinstance(version, Mapping) else None
    for it in items if isinstance(items, list) else []:
        if isinstance(it, Mapping) and str(it.get("key")) == key and not it.get("free_amount"):
            value = it.get("unit_price")
            if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
                return value
    return None


def _missing(reason_no_rate: str) -> SizedPrice:
    return SizedPrice(reason=reason_no_rate)


def sized_price(category: Optional[str], item_name: Any, width_mm: Optional[int], units: Fraction,
                version: Mapping[str, Any], reason_no_rate: str) -> Optional[SizedPrice]:
    """크기별 값 품목이면 :class:`SizedPrice`, 아니면 None(1자 단가 셈 그대로).

    ``reason_no_rate`` 는 단가표에 그 열쇠가 없을 때 쓸 까닭 글(부르는 쪽의 '단가 없음').
    """
    two_products = "+" in str(item_name or "")
    if category == "공틀도어":
        if two_products or width_mm is None:
            return SizedPrice(reason=REASON_SIZE_CHECK)
        base, step = _extra_price(version, "gongtle_1500"), _extra_price(version, "gongtle_extra")
        if base is None or step is None:
            return _missing(reason_no_rate)
        steps = max(0, (width_mm - GONGTLE_BASE_MM) // GONGTLE_STEP_MM)
        label = f"가로 {width_mm} · 기본" + (f" + {steps}자" if steps else "")
        return SizedPrice(amount=base + steps * step, label=label)
    if category == "냉장고장 리폼":
        if two_products or width_mm is None:
            return SizedPrice(reason=REASON_SIZE_CHECK)
        for limit, key in FRIDGE_REFORM_TIERS:
            if width_mm <= limit:
                price = _extra_price(version, key)
                return _missing(reason_no_rate) if price is None else SizedPrice(
                    amount=price, label=f"가로 {width_mm} · {limit} 이하")
        return SizedPrice(reason=REASON_SIZE_CHECK)
    if category == "이전 시공":
        if two_products or units <= 0:
            return SizedPrice(reason=REASON_SIZE_CHECK)
        for limit, key in MOVE_TIERS:
            if units <= limit:
                price = _extra_price(version, key)
                return _missing(reason_no_rate) if price is None else SizedPrice(
                    amount=price, label=f"{limit}자 이하")
        return SizedPrice(reason=REASON_SIZE_CHECK)
    if category == "주문가구" and "홈바" in match_key(item_name) and 0 < units < HOMEBAR_MIN_UNITS:
        price = _extra_price(version, "homebar_small")
        return _missing(reason_no_rate) if price is None else SizedPrice(
            amount=price, label=f"홈바장 {HOMEBAR_MIN_UNITS}자 미만")
    return None
