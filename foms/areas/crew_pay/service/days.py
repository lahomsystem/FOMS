"""날마다 채움 · 운임 · 추가를 셈한다."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal, ROUND_HALF_UP
from fractions import Fraction
from typing import Any, Iterable, Mapping, Optional

from foms.areas.crew_pay.schemas.line_types import Check, LinesResult, NAME_REASONS, REASON_ORPHAN_OVERRIDE
from foms.areas.crew_pay.service.classify import price_version
from foms.areas.crew_pay.service.freight import freight_for_km, km_from_meters
from foms.areas.crew_pay.service.freight_region import OUTSIDE_REGION, REASON_NO_REGION, region_freight, region_table
from foms.areas.crew_pay.service.units import round_won
from foms.areas.crew_pay.schemas.worker_key import norm_name
from foms.areas.crew_pay.service.sized import house_fill

__all__ = [
    "DEFAULT_MIN_DAY_UNITS",
    "DayOverride",
    "DayResult",
    "Extra",
    "KIND_FILL",
    "KIND_FREIGHT",
    "REASON_FILL_HELD",
    "REASON_FREIGHT_HELD",
    "REASON_NO_DISTANCE",
    "REASON_NO_REGION",
    "compute_days",
    "day_min_units",
    "usable_distance_m",
]

#: 기사님 하루 기준 자수. 단가표 판에 ``min_day_units`` 가 없을 때 쓴다.
DEFAULT_MIN_DAY_UNITS = 5
KIND_FREIGHT = "freight"
KIND_FILL = "fill"
REASON_NO_DISTANCE = "거리를 못 잼"
REASON_FILL_HELD = "금액을 모르는 줄이 있어 채움 보류"
REASON_FREIGHT_HELD = "누가 갔는지 확인 전이라 운임 보류"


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
    """기억해 둔 거리를 써도 되는가 — 지금 주소 지문이 저장 지문과 같고 좌표 상태가 'success' 일 때만.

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
    """운임 · 채움 직접 고침(하루 값이라 금액만 넣는다). 열쇠는 (날 · 기사님 · 고친 것)."""

    day: str
    worker: str
    kind: str          # KIND_FREIGHT | KIND_FILL
    amount: int
    entry_id: Optional[int] = None


@dataclass(frozen=True)
class Extra:
    """추가 금액. 넣은 그 기사님 · 그날에만 붙는다.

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


def _day_groups(lines: LinesResult, extras: Iterable[Extra], config: Optional[Mapping[str, Any]]
                ) -> tuple[dict[tuple[str, str], DayResult], dict[tuple[str, str], list], dict[tuple[str, str], list]]:
    """기사님 · 하루 묶음을 품목 줄 · 간 현장 · 추가 금액에서 모은다 → ``(묶음, 묶음마다 품목 줄, 묶음마다 추가 금액)``."""
    groups: dict[tuple[str, str], DayResult] = {}

    def group(worker_key: str, day: str) -> None:
        if worker_key and (worker_key, day) not in groups:
            groups[(worker_key, day)] = DayResult(worker=lines.names.get(worker_key, worker_key),
                                                  worker_key=worker_key, day=day)

    lines_by: dict[tuple[str, str], list] = {}
    for line in lines.product_lines:
        k = (norm_name(line.worker), line.day)
        lines_by.setdefault(k, []).append(line)
        group(*k)
    for k in lines.visits:
        group(*k)
    extras_by: dict[tuple[str, str], list] = {}
    for extra in extras or ():
        if str(extra.day)[:7] != lines.month:
            continue
        k = (norm_name(extra.worker), extra.day)
        lines.names.setdefault(k[0], str(extra.worker).strip())
        extras_by.setdefault(k, []).append((extra, _extra_amount(extra, config)))
        group(*k)
    return groups, lines_by, extras_by


def _add_day_lines(res: DayResult, plines: list, min_units: Fraction) -> list:
    """그날 자수와 제품 금액을 ``res`` 에 채우고, 하루 자수에 드는 줄만 돌려준다."""
    day_lines = [line for line in plines if line.counts_for_day]
    res.has_product = bool(day_lines)
    res.min_units = min_units
    res.units = sum((line.units for line in day_lines), Fraction(0))
    res.product_amount = sum(line.amount for line in plines if line.countable)
    return day_lines


def _orphan_checks(month: str, overrides: Mapping[_DayKey, DayOverride], clashes: Mapping[_DayKey, list[DayOverride]],
                   used: set[_DayKey]) -> list[Check]:
    """붙을 자리가 없거나 겹친 하루 고침(그 달 것만)."""
    orphans = [ov for key, ov in overrides.items() if key not in used]
    clashed = [ov for group_ovs in clashes.values() for ov in group_ovs]
    return [Check(REASON_ORPHAN_OVERRIDE, ov.day, worker=ov.worker, entry_id=ov.entry_id, target=ov.kind.upper())
            for ov in orphans + clashed if str(ov.day)[:7] == month]


def compute_days(lines: LinesResult, *, config: Optional[Mapping[str, Any]] = None,
                 distances_m: Optional[Mapping[int, Optional[int]]] = None,
                 manual_km: Optional[Mapping[int, int]] = None, addresses: Optional[Mapping[int, Any]] = None,
                 day_overrides: Iterable[DayOverride] = (), extras: Iterable[Extra] = (),
                 min_units: Any = None) -> tuple[list[DayResult], list[Check]]:
    """기사님 · 하루마다 묶어 최소 자수 채움 · 운임 · 추가 금액을 낸다.

    Args:
        lines: :func:`~foms.areas.crew_pay.service.lines.build_lines` 결과.
        distances_m: ``{주문 번호: 본사→현장 편도 미터}`` — 쓸 수 없는 거리(:func:`usable_distance_m` 이 None)는 None 이나 빼 둔다.
        manual_km: 담당자가 직접 넣은 km(``{주문 번호: km}``) — 있으면 잰 거리보다 먼저.
        addresses: ``{주문 번호: 현장 주소}`` — 지역 운임표가 있는 기사님의 운임에만 쓴다.
        day_overrides: 운임 · 채움 직접 고침.
        extras: 추가 금액.
        min_units: 하루 최소 자수를 모든 날에 한 값으로 못박을 때(시험 등). 비우면 날마다 :func:`day_min_units`.

    Returns:
        ``(하루 묶음들, 확인 필요들)`` — 확인 필요는 채움 보류 · 운임 보류 · 짝을 잃은 하루 고침.
    """
    distances_m, manual_km = distances_m or {}, manual_km or {}
    groups, lines_by, extras_by = _day_groups(lines, extras, config)
    overrides, clashes = _day_overrides_map(day_overrides)
    used: set[_DayKey] = set()
    checks: list[Check] = []
    ordered = sorted(groups, key=lambda x: (x[1], x[0]))
    for k in ordered:
        res, plines = groups[k], lines_by.get(k, [])
        floor = Fraction(str(min_units)) if min_units is not None else day_min_units(config, res.day)
        _apply_fill(res, k, _add_day_lines(res, plines, floor), overrides, used, checks)
        _apply_freight(res, k, lines, plines, distances_m, manual_km, config, addresses, overrides, used, checks)
        res.extras = extras_by.get(k, [])
        res.extras_total = sum(amount for _extra, amount in res.extras)
    for worker_key, day, kind in clashes:
        if (worker_key, day) in groups:
            _hold_clash(groups[(worker_key, day)], kind)
    checks.extend(_orphan_checks(lines.month, overrides, clashes, used))
    return [groups[k] for k in ordered], checks
