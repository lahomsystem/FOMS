"""설치 시공비 — 기사님 · 하루 묶음(최소 자수 채움 · 운임 · 추가 금액)과 사람 합계 · 세금(설계서 §5.1.2 '나' · '다', §5.1.4~5.1.8).

- 최소 자수는 고객(주문) 한 집 단위다(2026-12-14, 옛 '기사님 하루 채우기'를 바꿈). 기사님 · 하루 묶음 안에서 집 자수가
  ``0 < 집 자수 < 최소 자수`` 이면 그 집 1자 단가 줄의 평균 단가로 채우고, 그날 채움은 집 채움의 합이다(설계서 §5.1.2).
  크기별 값 품목은 자수만 집 합계에 넣는다. 채울 집에 금액을 모르는 줄이 있으면 그날 채움을 보류한다.
- '시공비 아님' 줄(철거비 같은 비용 줄)은 하루 자수에도, 채움 바탕 금액에도, 채움 보류 판정에도 넣지 않는다
  (2026-12-09 사장님 "빼고 계산" — :attr:`ProductLine.counts_for_day`). 그 줄 자체는 확인 필요로 따로 뜬다.
- 운임 · 채움 직접 고침은 고친 금액을 그대로 쓰고, 옆에 보일 원래 금액(``*_auto``)만 지금 km · 자수로 다시 셈한다.
  고침이 붙을 자리가 없어지면(채움 — 그날 셀 제품 줄이 없음, 운임 — 그날 간 현장이 없음) 쓰지 않고 '짝을 잃은 고침'으로 올린다.
- 운임은 기사님 · 하루에 한 번, 그날 간 현장 가운데 가장 먼 곳 기준. 거리를 모르는 현장이 하나라도 있으면 보류한다.
  지역 운임표가 있는 기사님은 거리 대신 표로 센다(:mod:`~foms.services.installer_pay.freight_region`) — 표에 없는 현장은 0원, 어느 지역인지 모르면 보류.
- 세금: 3.3% 는 소득세 3% 와 지방소득세(소득세의 10%)를 따로 셈해 각각 10원 아래를 버린다. 세금계산서는 드리는 돈 전부에
  부가세 10%(원 아래 버림). 셈은 영업 수수료 ``sales_commission.calc.tax_breakdown`` 과 같다 — 그 모듈은 ``models`` 를 끌어오므로
  부르지 않고 같은 셈을 :func:`tax_breakdown` 으로 여기 둔다(같은 값인지는 시험이 견준다).

순수 함수만 둔다(DB · Flask 없음).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
from typing import Any, Iterable, Mapping, Optional

from foms.services.installer_pay.classify import price_version
from foms.services.installer_pay.freight import freight_for_km, km_from_meters
from foms.services.installer_pay.freight_region import OUTSIDE_REGION, REASON_NO_REGION, region_freight, region_table
from foms.services.installer_pay.lines import (
    NAME_REASONS,
    REASON_ORPHAN_OVERRIDE,
    Check,
    LinesResult,
    round_won,
)
from foms.services.installer_pay.manual_lines import fixed_money
from foms.services.installer_pay.names import norm_name
from foms.services.installer_pay.sized import house_fill

__all__ = [
    "DEFAULT_MIN_DAY_UNITS",
    "DayOverride",
    "DayResult",
    "Extra",
    "KIND_FILL",
    "KIND_FREIGHT",
    "PersonTotal",
    "REASON_FILL_HELD",
    "REASON_FREIGHT_HELD",
    "REASON_NO_DISTANCE",
    "REASON_NO_REGION",
    "REASON_NO_TAX_TYPE",
    "TAX_NONE",
    "TAX_TYPES",
    "TAX_VAT_10",
    "TAX_WITHHOLD_3_3",
    "compute_days",
    "day_min_units",
    "person_totals",
    "tax_breakdown",
    "usable_distance_m",
]

#: 기사님 하루 기준 자수(정본 §2 "기사님 하루에 5자") — 단가표 판에 ``min_day_units`` 가 없을 때 쓴다.
DEFAULT_MIN_DAY_UNITS = 5

KIND_FREIGHT = "freight"
KIND_FILL = "fill"

REASON_NO_DISTANCE = "거리를 못 잼"
REASON_FILL_HELD = "금액을 모르는 줄이 있어 채움 보류"
REASON_FREIGHT_HELD = "누가 갔는지 확인 전이라 운임 보류"
REASON_NO_TAX_TYPE = "지급 방식 없음"

# 세금 방식 글자는 영업 수수료 · 시공비 설정과 같다.
TAX_WITHHOLD_3_3 = "WITHHOLD_3_3"
TAX_VAT_10 = "VAT_10"
TAX_NONE = "NONE"
TAX_TYPES = (TAX_WITHHOLD_3_3, TAX_VAT_10, TAX_NONE)


def tax_breakdown(gross: int, tax_type: str) -> dict[str, int]:
    """합계에 세금을 한 번 매긴다(``sales_commission.calc.tax_breakdown`` 과 같은 셈, §5.1.8).

    - 3.3%: 소득세 = 합계 × 3% (10원 아래 버림), 지방소득세 = 소득세 × 10% (10원 아래 버림), 받을 돈 = 합계 − 둘.
    - 부가세 10%: 부가세 = 합계 × 10% (원 아래 버림), 받을 돈 = 합계 + 부가세.
    - 없음: 받을 돈 = 합계. 합계가 0 이하면 세금과 받을 돈 모두 0.
    """
    if tax_type not in TAX_TYPES:
        raise ValueError(f"unknown tax_type: {tax_type!r}")
    gross = int(gross)
    result = {"gross": gross, "tax_income": 0, "tax_local": 0, "vat": 0, "net": 0}
    if gross <= 0:
        return result
    if tax_type == TAX_WITHHOLD_3_3:
        tax_income = (gross * 3 // 100) // 10 * 10
        tax_local = (tax_income // 10) // 10 * 10
        result.update(tax_income=tax_income, tax_local=tax_local, net=gross - tax_income - tax_local)
    elif tax_type == TAX_VAT_10:
        vat = gross * 10 // 100
        result.update(vat=vat, net=gross + vat)
    else:
        result["net"] = gross
    return result


def day_min_units(config: Optional[Mapping[str, Any]], day: str) -> Fraction:
    """그날 하루 최소 자수 — 그날 쓰는 단가표 판의 ``min_day_units``. 판이 없거나 값이 비었으면 :data:`DEFAULT_MIN_DAY_UNITS`."""
    value = price_version(config, day).get("min_day_units")
    if value in (None, "") or isinstance(value, bool):
        return Fraction(DEFAULT_MIN_DAY_UNITS)
    try:
        found = Fraction(str(value))
    except (TypeError, ValueError, ZeroDivisionError):
        return Fraction(DEFAULT_MIN_DAY_UNITS)
    return found if found > 0 else Fraction(DEFAULT_MIN_DAY_UNITS)


def usable_distance_m(*, current_hash: Any, stored_hash: Any, geocode_status: Any,
                      remembered_m: Optional[int]) -> Optional[int]:
    """기억해 둔 거리를 써도 되는가(§5.1.5) — 지금 주소 지문이 저장 지문과 같고 좌표 상태가 'success' 일 때만.

    주소를 고친 뒤 좌표 채우기가 잠깐 실패하면 상태만 'pending' 이 되고 지문 · 좌표는 옛것이 남는다. 그때 옛 거리를 쓰지
    않으려고 둘 다 본다. 못 쓰면 None('거리를 못 잼').
    """
    if remembered_m is None or not current_hash or current_hash != stored_hash:
        return None
    if str(geocode_status or "") != "success":
        return None
    return int(remembered_m)


@dataclass(frozen=True)
class DayOverride:
    """운임 · 채움 직접 고침(§5.1.7 — 하루 값이라 금액 바로 넣기만). 열쇠는 (날 · 기사님 · 고친 것)."""

    day: str
    worker: str
    kind: str          # KIND_FREIGHT | KIND_FILL
    amount: int
    entry_id: Optional[int] = None


@dataclass(frozen=True)
class Extra:
    """추가 금액(§5.1.6). 넣은 그 기사님 · 그날에만 붙는다.

    ``extra_key`` 로 그날 단가 묶음의 추가 항목을 고르면 단가 × 수량, '금액 직접' 항목이나 항목 없이 넣으면 ``amount``.
    """

    day: str
    worker: str
    order_id: Optional[int] = None
    item_ref: Optional[str] = None
    amount: Optional[int] = None
    extra_key: Optional[str] = None
    qty: int = 1
    entry_id: Optional[int] = None


@dataclass
class DayResult:
    """기사님 하루 한 묶음."""

    worker: str
    worker_key: str
    day: str
    units: Fraction = Fraction(0)              # 하루 자수(반올림 전) — '시공비 아님' 줄은 빼고
    product_amount: int = 0                    # 합계에 드는 제품 줄 금액의 합
    has_product: bool = False
    min_units: Fraction = Fraction(DEFAULT_MIN_DAY_UNITS)   # 그날 하루 최소 자수(그날 단가표 판 값)
    fill_auto: Optional[int] = None            # 자동 채움(원래 금액). 채울 날이 아니면 None
    fill: Optional[int] = None                 # 쓰는 채움. 보류면 None
    fill_overridden: bool = False
    fill_held: Optional[str] = None
    fill_entry_id: Optional[int] = None
    units_floor: Optional[Fraction] = None     # 집마다 최소 자수를 채운 뒤 자수 합(자동 채움을 셈한 날만)
    sites: tuple[int, ...] = ()
    far_km: Optional[int] = None
    freight_region: Optional[str] = None       # 지역 운임표로 센 날 — 맞은 지역 이름(가장 큰 금액의 것)
    freight_auto: Optional[int] = None
    freight: Optional[int] = None              # 쓰는 운임. 보류면 None
    freight_overridden: bool = False
    freight_held: Optional[str] = None
    freight_entry_id: Optional[int] = None
    extras_total: int = 0
    extras: list = field(default_factory=list)   # [(Extra, 금액)] — 화면이 줄마다 보이고 [지우기]에 entry_id 를 쓴다

    @property
    def units_display(self) -> Decimal:
        """화면에 보이는 하루 자수 — 소수 한 자리 사사오입(견주기에는 쓰지 않는다)."""
        value = Decimal(self.units.numerator) / Decimal(self.units.denominator)
        return value.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)

    @property
    def needs_fill(self) -> bool:
        """자동 채움이 붙었거나 보류된 날(고객 한 집 단위로 견준 결과)."""
        return self.fill_auto is not None or self.fill_held == REASON_FILL_HELD


def _extra_amount(extra: Extra, config: Optional[Mapping[str, Any]]) -> int:
    qty = int(extra.qty)
    if qty < 0:
        raise ValueError("추가 금액 수량은 0 보다 작을 수 없습니다")
    if extra.extra_key:
        items = price_version(config, extra.day).get("extras")
        found = next((it for it in items if isinstance(it, Mapping) and str(it.get("key")) == str(extra.extra_key)),
                     None) if isinstance(items, list) else None
        if found is None:
            raise ValueError(f"그날 단가표에 없는 추가 항목입니다: {extra.extra_key}")
        if found.get("free_amount"):
            if extra.amount is None:
                raise ValueError("금액을 직접 넣는 추가 항목입니다")
            amount = int(extra.amount)
        else:
            amount = int(found.get("unit_price") or 0) * qty
    else:
        if extra.amount is None:
            raise ValueError("추가 금액을 넣어 주세요")
        amount = int(extra.amount)
    if amount < 0:
        raise ValueError("빼는 추가 금액은 넣을 수 없습니다 — 줄 금액을 직접 고쳐 주세요")
    return amount


def _site_km(order_id: int, distances_m: Mapping[int, Optional[int]], manual_km: Mapping[int, int]) -> Optional[int]:
    if manual_km.get(order_id) is not None:
        return int(manual_km[order_id])
    meters = distances_m.get(order_id)
    return None if meters is None else km_from_meters(meters)


_DayKey = tuple[str, str, str]


def _day_overrides_map(day_overrides: Iterable[DayOverride]
                       ) -> tuple[dict[_DayKey, DayOverride], dict[_DayKey, list[DayOverride]]]:
    """하루 고침을 ``(기사 열쇠, 날, 종류)`` 로 모은다 → ``(하나뿐인 고침, 둘 이상 겹친 고침)``.

    모르는 종류 · 0 보다 작은 금액은 거절한다. 한 자리에 고침이 둘 이상이면(옛 이름 · 지금 이름으로 따로 저장된 것 등)
    하나를 고르지 않고 따로 돌려준다 — 그날 값은 확인 필요로 막힌다.
    """
    overrides: dict[_DayKey, DayOverride] = {}
    clashes: dict[_DayKey, list[DayOverride]] = {}
    for ov in day_overrides or ():
        if ov.kind not in (KIND_FREIGHT, KIND_FILL):
            raise ValueError(f"모르는 하루 고침입니다: {ov.kind!r}")
        if int(ov.amount) < 0:
            raise ValueError("직접 넣는 금액은 0 보다 작을 수 없습니다")
        key = (norm_name(ov.worker), ov.day, ov.kind)
        if key in clashes:
            clashes[key].append(ov)
        elif key in overrides:
            clashes[key] = [overrides.pop(key), ov]
        else:
            overrides[key] = ov
    return overrides, clashes


def _hold_clash(res: DayResult, kind: str) -> None:
    """겹친 고침이 있는 날 값을 막는다(자동 값도 넣지 않는다 — 사람이 고치려던 자리다)."""
    if kind == KIND_FILL:
        res.fill, res.fill_overridden, res.fill_held = None, False, REASON_ORPHAN_OVERRIDE
    else:
        res.freight, res.freight_overridden, res.freight_held = None, False, REASON_ORPHAN_OVERRIDE


def _apply_fill(res: DayResult, k: tuple[str, str], plines: list,
                overrides: dict[tuple[str, str, str], DayOverride], used: set[tuple[str, str, str]],
                checks: list[Check]) -> None:
    """하루 하나의 최소 자수 채움(자동 · 보류 · 직접 고침)을 ``res`` 에 채운다. ``plines`` 는 하루 자수에 드는 줄만.

    최소 자수는 ``res.min_units``(그날 단가표 판 값 — :func:`compute_days` 가 넣는다)이고, 고객(주문) 한 집마다 견준다.
    """
    houses: dict[int, list] = {}
    for line in plines:
        houses.setdefault(line.order_id, []).append(line)
    fills: list[int] = []
    floor, held = Fraction(0), False
    for lines_of_house in houses.values():
        units, fill, hold = house_fill(lines_of_house, res.min_units)
        held = held or hold
        floor += units
        if fill is not None:
            fills.append(round_won(fill))
    if held:
        res.fill_held = REASON_FILL_HELD
    elif fills:
        res.fill_auto = res.fill = sum(fills)
        res.units_floor = floor
    ov = overrides.get((k[0], k[1], KIND_FILL))
    if ov is not None and plines:   # 셀 제품 줄이 없는 날의 채움 고침은 붙을 자리가 없다 → 짝을 잃은 고침
        used.add((k[0], k[1], KIND_FILL))
        res.fill, res.fill_overridden, res.fill_held = int(ov.amount), True, None
        res.fill_entry_id = ov.entry_id
    if res.fill_held:
        checks.append(Check(res.fill_held, res.day, worker=res.worker))


def _apply_freight(res: DayResult, k: tuple[str, str], lines: LinesResult, plines: list,
                   distances_m: Mapping[int, Optional[int]], manual_km: Mapping[int, int],
                   config: Optional[Mapping[str, Any]], addresses: Optional[Mapping[int, Any]],
                   overrides: dict[tuple[str, str, str], DayOverride], used: set[tuple[str, str, str]],
                   checks: list[Check]) -> None:
    """하루 하나의 운임(자동 · 보류 · 직접 고침)을 ``res`` 에 채운다."""
    site_reasons: dict[int, set[str]] = {}
    for line in plines:
        site_reasons.setdefault(line.order_id, set()).update(set(line.checks) & NAME_REASONS)
    for order_id, reasons in lines.visits.get(k, {}).items():
        site_reasons.setdefault(order_id, set()).update(set(reasons) & NAME_REASONS)
    res.sites = tuple(sorted(site_reasons))
    if res.sites:
        table = region_table(config, res.worker_key)   # 지역 운임표가 있는 기사님은 거리 대신 표로 센다
        if table:
            res.freight_region, res.freight_auto = region_freight(res.sites, addresses, table, config) or (None, None)
            res.freight_held = None if res.freight_auto is not None else REASON_NO_REGION
        else:
            kms = [_site_km(o, distances_m, manual_km) for o in res.sites]
            if any(km is None for km in kms):
                res.freight_held = REASON_NO_DISTANCE
            else:
                res.far_km = max(kms)  # type: ignore[type-var]
                res.freight_auto = freight_for_km(res.far_km, price_version(config, res.day).get("freight"))
        if res.freight_auto is not None:
            # 모두 지정한 지역 밖이면 누가 갔든 0원이라 기다리지 않는다.
            unsure = any(site_reasons.values()) and res.freight_region != OUTSIDE_REGION
            res.freight_held = REASON_FREIGHT_HELD if unsure else None
            res.freight = None if res.freight_held else res.freight_auto
    ov = overrides.get((k[0], k[1], KIND_FREIGHT))
    if ov is not None and res.sites:   # 간 현장이 없는 날의 운임 고침은 붙을 자리가 없다 → 짝을 잃은 고침
        used.add((k[0], k[1], KIND_FREIGHT))
        res.freight, res.freight_overridden, res.freight_held = int(ov.amount), True, None
        res.freight_entry_id = ov.entry_id
    if res.freight_held:
        checks.append(Check(res.freight_held, res.day, worker=res.worker))


def compute_days(lines: LinesResult, *, config: Optional[Mapping[str, Any]] = None,
                 distances_m: Optional[Mapping[int, Optional[int]]] = None,
                 manual_km: Optional[Mapping[int, int]] = None, addresses: Optional[Mapping[int, Any]] = None,
                 day_overrides: Iterable[DayOverride] = (), extras: Iterable[Extra] = (),
                 min_units: Any = None) -> tuple[list[DayResult], list[Check]]:
    """기사님 · 하루마다 묶어 최소 자수 채움 · 운임 · 추가 금액을 낸다(§5.1.2 '나').

    Args:
        lines: :func:`~foms.services.installer_pay.lines.build_lines` 결과.
        distances_m: ``{주문 번호: 본사→현장 편도 미터}`` — 쓸 수 없는 거리(:func:`usable_distance_m` 이 None)는 None 이나 빼 둔다.
        manual_km: 담당자가 직접 넣은 km(``{주문 번호: km}``) — 있으면 잰 거리보다 먼저.
        addresses: ``{주문 번호: 현장 주소}`` — 지역 운임표가 있는 기사님의 운임에만 쓴다.
        day_overrides: 운임 · 채움 직접 고침.
        extras: 추가 금액.
        min_units: 하루 최소 자수를 모든 날에 한 값으로 못박을 때(시험 등). 비우면 날마다 :func:`day_min_units`.

    Returns:
        ``(하루 묶음들, 확인 필요들)`` — 확인 필요는 채움 보류 · 운임 보류 · 짝을 잃은 하루 고침.
    """
    distances_m = distances_m or {}
    manual_km = manual_km or {}
    month = lines.month
    groups: dict[tuple[str, str], DayResult] = {}

    def group(worker_key: str, day: str) -> Optional[DayResult]:
        if not worker_key:
            return None
        k = (worker_key, day)
        if k not in groups:
            groups[k] = DayResult(worker=lines.names.get(worker_key, worker_key), worker_key=worker_key, day=day)
        return groups[k]

    by_group_lines: dict[tuple[str, str], list] = {}
    for line in lines.product_lines:
        k = (norm_name(line.worker), line.day)
        by_group_lines.setdefault(k, []).append(line)
        group(*k)
    for k in lines.visits:
        group(*k)
    extras_by_group: dict[tuple[str, str], list] = {}
    for extra in extras or ():
        if str(extra.day)[:7] != month:
            continue
        k = (norm_name(extra.worker), extra.day)
        lines.names.setdefault(k[0], str(extra.worker).strip())
        extras_by_group.setdefault(k, []).append((extra, _extra_amount(extra, config)))
        group(*k)

    overrides, clashes = _day_overrides_map(day_overrides)
    used: set[tuple[str, str, str]] = set()

    checks: list[Check] = []
    for k in sorted(groups, key=lambda x: (x[1], x[0])):
        res = groups[k]
        plines = by_group_lines.get(k, [])
        day_lines = [line for line in plines if line.counts_for_day]
        res.has_product = bool(day_lines)
        res.min_units = Fraction(str(min_units)) if min_units is not None else day_min_units(config, res.day)
        res.units = sum((line.units for line in day_lines), Fraction(0))
        res.product_amount = sum(line.amount for line in plines if line.countable)
        _apply_fill(res, k, day_lines, overrides, used, checks)
        _apply_freight(res, k, lines, plines, distances_m, manual_km, config, addresses, overrides, used, checks)
        res.extras = extras_by_group.get(k, [])
        res.extras_total = sum(amount for _extra, amount in res.extras)
    for key in clashes:
        if (key[0], key[1]) in groups:
            _hold_clash(groups[(key[0], key[1])], key[2])
    orphans = [ov for key, ov in overrides.items() if key not in used]
    for ov in orphans + [ov for group_ovs in clashes.values() for ov in group_ovs]:
        if str(ov.day)[:7] == month:
            checks.append(Check(REASON_ORPHAN_OVERRIDE, ov.day, worker=ov.worker, entry_id=ov.entry_id,
                                target=ov.kind.upper()))
    return [groups[k] for k in sorted(groups, key=lambda x: (x[1], x[0]))], checks


@dataclass
class PersonTotal:
    """사람 한 분의 달 합계(§5.1.2 '다')."""

    worker: str
    worker_key: str
    construction: int = 0      # 제품 줄 + AS 줄 + 채움
    extras: int = 0
    freight: int = 0
    adjustment: int = 0        # 지난달 조정
    total: int = 0
    tax_type: Optional[str] = None
    tax: Optional[dict[str, int]] = None
    pay: Optional[int] = None  # 받을 돈. 지급 방식이 없으면 None
    checks: list[str] = field(default_factory=list)


def _tax_types(workers: Iterable[Mapping[str, Any]]) -> dict[str, Optional[str]]:
    out: dict[str, Optional[str]] = {}
    for w in workers or ():
        if not isinstance(w, Mapping):
            continue
        tax = w.get("tax_type")
        for label in [w.get("name"), *(w.get("aliases") or [])]:
            # 사람 열쇠와 같은 규칙(norm_name — 가운데 띄어쓰기는 다른 이름)으로 견준다.
            if norm_name(label):
                out[norm_name(label)] = str(tax).strip().upper() if tax not in (None, "") else None
    return out


def person_totals(lines: LinesResult, days: Iterable[DayResult], *,
                  workers: Iterable[Mapping[str, Any]] = (),
                  adjustments: Optional[Mapping[str, int]] = None) -> list[PersonTotal]:
    """사람마다 합계와 받을 돈(§5.1.8). 확인 필요가 걸린 줄 · 날의 값은 넣지 않는다.

    Args:
        workers: 시공비 설정의 기사님 목록(``name`` · ``aliases`` · ``tax_type``).
        adjustments: 지난달 조정 ``{이름: 원}``(§5.2.4).
    """
    people: dict[str, PersonTotal] = {}

    def person(name: str) -> PersonTotal:
        key = norm_name(name)
        if key not in people:
            people[key] = PersonTotal(worker=lines.names.get(key, str(name).strip()), worker_key=key)
        return people[key]

    for line in lines.product_lines:
        p = person(line.worker)
        if line.countable:
            p.construction += int(line.amount)
        else:
            p.checks.extend(line.checks)
    for line in lines.as_lines:
        if not line.worker or (line.absent and not line.checks):   # 안 간 것으로 닫은 줄은 그 사람 돈에 안 든다
            continue
        p = person(line.worker)
        if line.countable:
            p.construction += line.amount
        else:
            p.checks.extend(line.checks)
    for name, work, freight in fixed_money(lines):   # 재시공(정한 금액만) · 직접 넣은 줄
        p = person(name)
        p.construction, p.freight = p.construction + work, p.freight + freight
    for day in days:
        p = person(day.worker)
        if day.fill is not None:
            p.construction += day.fill
        elif day.fill_held:
            p.checks.append(day.fill_held)
        if day.freight is not None:
            p.freight += day.freight
        elif day.freight_held:
            p.checks.append(day.freight_held)
        p.extras += day.extras_total
    for name, amount in (adjustments or {}).items():
        person(name).adjustment += int(amount)
    taxes = _tax_types(workers)
    for p in people.values():
        p.total = p.construction + p.extras + p.freight + p.adjustment
        p.tax_type = taxes.get(p.worker_key)
        if p.tax_type is None:
            p.checks.append(REASON_NO_TAX_TYPE)
        else:
            p.tax = tax_breakdown(p.total, p.tax_type)
            p.pay = p.tax["net"]
        p.checks = list(dict.fromkeys(p.checks))
    return sorted(people.values(), key=lambda x: x.worker)
