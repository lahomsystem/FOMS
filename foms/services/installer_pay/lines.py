"""설치 시공비 — 품목 → 시공 줄 · AS 방문 줄 · 확인 필요 만들기(설계서 §5.1.2 '가' · '가-2', §5.1.7 · §5.1.9 · §5.1.10 · §5.10).

부르는 쪽(달 계산 서비스)이 DB 에서 그 달 주문을 읽어 :class:`OrderIn` 으로 넘긴다. 휴지통 · 초안 주문 거르기는 부르는 쪽
쿼리 몫이고(§5.1.1 주의 3), 여기서는 상태 글자 ``CANCELLED`` · ``CANCELED`` 만 한 번 더 거른다(지키는 뜻).

- 품목이 여러 날이면 마지막 날에 한 번 센다. 이 달에 든 앞날은 자수 0 으로 '다녀온 날'(운임만)에 든다.
- 몫 자수는 ``Fraction(자수) / 우리 기사님 수`` 로 반올림하지 않고 들고 간다. 돈으로 바꿀 때만 원 단위 사사오입 한 번.
- 외주 · 협력사(별도 시공 상자) 이름은 빼고 우리 기사님끼리 다 나눈다. 우리 이름이 하나도 없는 품목은 줄이 없다.
- 확인 필요가 걸린 줄은 합계에 넣지 않는다(:attr:`ProductLine.countable`).

순수 함수만 둔다(DB · Flask 없음).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from fractions import Fraction
from typing import Any, Callable, Iterable, Mapping, Optional

from foms.services.installer_pay.classify import CATEGORY_NOT_INSTALL, find_category, price_version, unit_price
from foms.services.installer_pay.names import names_for_item, norm_name, split_name
from foms.services.orders.item_construction_done import item_lines

__all__ = [
    "AS_STATUSES",
    "CANCELLED_STATUSES",
    "AsConfirm",
    "AsLine",
    "Check",
    "Dismissal",
    "ItemIn",
    "LineOverride",
    "LinesResult",
    "NAME_REASONS",
    "OrderIn",
    "PRICE_REASONS",
    "ProductLine",
    "REASON_AS_CHECK",
    "REASON_AS_NAME_ON_MAIN",
    "REASON_NAME_SPLIT_FAILED",
    "REASON_NOT_INSTALL",
    "REASON_NO_CATEGORY",
    "REASON_NO_RATE",
    "REASON_NO_WORKER",
    "REASON_ORPHAN_OVERRIDE",
    "REASON_UNKNOWN_NAME",
    "REASON_ZERO_UNITS",
    "Roster",
    "build_lines",
    "order_from_structured",
    "round_won",
    "to_fraction",
]

# ── 확인 필요 까닭(화면 글) ───────────────────────────────
REASON_NO_WORKER = "시공자 없음"
REASON_ZERO_UNITS = "자수 0"
REASON_NO_CATEGORY = "분류를 못 찾음"
REASON_NO_RATE = "단가 없음"
REASON_NOT_INSTALL = "시공비 아님"
REASON_UNKNOWN_NAME = "설정에 없는 이름"
REASON_NAME_SPLIT_FAILED = "이름을 나누지 못함"
REASON_AS_NAME_ON_MAIN = "AS 기사님 이름이 본 시공에 적힘"
REASON_AS_CHECK = "AS 금액 · 기사님 확인"
REASON_ORPHAN_OVERRIDE = "짝을 잃은 고침"

#: 단가 · 금액을 직접 넣으면 풀리는 까닭(§5.1.3 · §5.1.7).
PRICE_REASONS = frozenset({REASON_NO_CATEGORY, REASON_NO_RATE, REASON_NOT_INSTALL})
#: 누가 갔는지가 흔들리는 까닭 — 이런 줄이 든 날은 운임도 보류한다(days 참고).
NAME_REASONS = frozenset({REASON_UNKNOWN_NAME, REASON_NAME_SPLIT_FAILED, REASON_AS_NAME_ON_MAIN, REASON_AS_CHECK})

#: 출고 화면이 AS 방문을 싣는 상태(``shipment_dashboard_helpers.py:22``).
AS_STATUSES = frozenset({"AS", "AS_RECEIVED", "AS_COMPLETED"})
#: 옛 자료에 남았을 수 있는 취소 상태 글자(§5.1.1 주의 3).
CANCELLED_STATUSES = frozenset({"CANCELLED", "CANCELED"})


# ── 돈 · 자수 셈 ─────────────────────────────────────────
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


def round_won(value: Any) -> int:
    """원 단위 사사오입(``ROUND_HALF_UP`` — 0.5 는 늘 위로, 음수는 0 에서 멀어지게). 파이썬 ``round()`` 는 쓰지 않는다."""
    fr = value if isinstance(value, Fraction) else to_fraction(value)
    sign = -1 if fr < 0 else 1
    fr = abs(fr)
    return sign * ((2 * fr.numerator + fr.denominator) // (2 * fr.denominator))


# ── 넣는 자료 ─────────────────────────────────────────────
@dataclass(frozen=True)
class Roster:
    """설정이 아는 이름.

    Args 뜻:
        names: 출고 설정 시공자 · AS 기사 · 별도 시공 상자 이름(보여 줄 글자).
        separate: 별도 시공 상자 ``{정규화 이름: 'partner' | 'outsource'}``(``separate_install.separate_map`` 결과).
        as_technicians: AS 기사 이름.
        aliases: 시공비 설정 기사님 줄의 옛 이름 ``{옛 이름: 지금 이름}`` — 한 사람으로 합친다(§5.2.6).
    """

    names: tuple[str, ...] = ()
    separate: Mapping[str, str] = field(default_factory=dict)
    as_technicians: tuple[str, ...] = ()
    aliases: Mapping[str, str] = field(default_factory=dict)

    def all_names(self) -> list[str]:
        """나누기에 쓰는 명단 — 아는 이름 전부와 옛 이름."""
        return [*self.names, *self.as_technicians, *self.separate.keys(), *self.aliases.keys()]

    def canon(self, name: str) -> str:
        """옛 이름이면 지금 이름으로."""
        alias = {norm_name(k): v for k, v in self.aliases.items()}
        return str(alias.get(norm_name(name), name)).strip()

    def is_separate(self, name: str) -> bool:
        return norm_name(name) in {norm_name(k) for k in self.separate}

    def is_known(self, name: str) -> bool:
        return norm_name(name) in {norm_name(n) for n in self.all_names()}

    def is_as_technician(self, name: str) -> bool:
        return norm_name(name) in {norm_name(n) for n in self.as_technicians}


@dataclass(frozen=True)
class ItemIn:
    """살아 있는 품목 하나(취소 품목은 넣지 않는다, 화면 차례).

    ``units`` 는 출고 화면 값(``item_spec_w300_value``) 그대로. ``workers_from_order`` 는 품목별 시공자 칸이 없어 주문
    시공자 칸을 물려받았는가 — 모르면 참(AS 기사님 이름 걸러 보기가 켜지는 보수 쪽).
    """

    ref: str
    name: str
    dates: tuple[str, ...]
    units: Any
    workers: tuple[str, ...]
    uid: Optional[str] = None
    workers_from_order: bool = True
    done: bool = False


@dataclass(frozen=True)
class OrderIn:
    """그 달 셈에 드는 주문 하나."""

    order_id: int
    items: tuple[ItemIn, ...]
    status: str = ""
    regional_days: frozenset[str] = frozenset()   # 출고 화면이 지방 상차로 '별도' 처리하는 날(표시만)
    as_visit_date: Optional[str] = None             # ``schedule.as_visit.date``
    as_workers: tuple[str, ...] = ()                # AS 때 ``shipment.construction_workers``


@dataclass(frozen=True)
class LineOverride:
    """품목 줄 직접 고침(§5.1.7). ``amount`` 가 있으면 '금액 직접', 없으면 ``units`` · ``unit_price`` 로 다시 셈한다."""

    day: str
    worker: str
    order_id: int
    item_ref: str
    amount: Optional[int] = None
    units: Any = None
    unit_price: Optional[int] = None


@dataclass(frozen=True)
class Dismissal:
    """[시공비 없음으로 확정](§5.1.9). 확정 때의 품목 이름 · 자수와 지금 값이 다르면 풀린다."""

    day: str
    order_id: int
    item_ref: str
    reason: str
    item_name: str
    item_units: Any


@dataclass(frozen=True)
class AsConfirm:
    """AS 줄 확정(``kind='AS_VISIT'``, §5.1.10). ``slot_worker`` 는 자동 줄에 미리 채운 이름(빈 줄이면 "")."""

    day: str
    order_id: int
    slot_worker: str
    worker: str
    amount: Optional[int] = None
    as_item_key: Optional[str] = None


# ── 나오는 자료 ───────────────────────────────────────────
@dataclass(frozen=True)
class Check:
    """확인 필요 한 건(줄이 없는 것 · 짝을 잃은 고침 같은 것)."""

    reason: str
    day: str
    order_id: Optional[int] = None
    item_ref: Optional[str] = None
    worker: Optional[str] = None
    item_name: Optional[str] = None


@dataclass(frozen=True)
class ProductLine:
    """제품 시공 줄(기사님 · 날 · 주문 · 품목)."""

    worker: str
    day: str
    order_id: int
    item_ref: str
    item_uid: Optional[str]
    item_name: str
    item_units: Fraction           # 품목 자수(출고 화면 값)
    share: Fraction                # 자동 몫 자수(1/n)
    units: Fraction                # 하루 자수에 드는 자수 — 자수를 고쳤으면 고친 값
    category: Optional[str]
    unit_price: Optional[int]
    auto_amount: Optional[int]     # 자동 금액(고침 옆에 보일 '원래 금액')
    amount: Optional[int]          # 쓰는 금액. 모르면 None
    checks: tuple[str, ...] = ()
    done: bool = False             # '시공 끝' 아이콘
    with_outsource: bool = False   # 외주와 같이 한 품목
    regional: bool = False         # 지방 상차
    name_split: bool = False       # 이름 나눔
    name_sources: tuple[str, ...] = ()
    overridden: bool = False

    @property
    def countable(self) -> bool:
        """합계에 드는가 — 확인 필요가 없고 금액을 안다."""
        return not self.checks and self.amount is not None


@dataclass(frozen=True)
class AsLine:
    """AS 방문 줄. 확정 전에는 0원 · 늘 확인 필요."""

    worker: str
    day: str
    order_id: int
    slot_worker: str
    amount: int = 0
    confirmed: bool = False
    checks: tuple[str, ...] = ()

    @property
    def countable(self) -> bool:
        return not self.checks


@dataclass
class LinesResult:
    """줄 만들기 결과. ``visits`` 는 운임만 셈하는 다녀온 날 ``{(기사 열쇠, 날): {주문 번호: 걸린 까닭들}}``."""

    month: str
    product_lines: list[ProductLine] = field(default_factory=list)
    as_lines: list[AsLine] = field(default_factory=list)
    visits: dict[tuple[str, str], dict[int, frozenset[str]]] = field(default_factory=dict)
    checks: list[Check] = field(default_factory=list)
    names: dict[str, str] = field(default_factory=dict)   # 기사 열쇠 → 보여 줄 이름(처음 나온 것)


def _in_month(day: Optional[str], month: str) -> bool:
    return bool(day) and str(day)[:7] == month


def order_from_structured(order_id: int, structured_data: Any, *, status: str = "",
                          units_of: Callable[[dict], Any],
                          workers_of: Callable[[dict], tuple[Iterable[str], bool]],
                          regional_days: Iterable[str] = (),
                          as_workers: Iterable[str] = ()) -> OrderIn:
    """주문 ``structured_data`` 를 :class:`OrderIn` 으로(취소 품목 빼기 · 날짜 물려받기는 ``item_lines`` 그대로).

    Args:
        units_of: 품목 사전 → 자수(부르는 쪽이 ``item_spec_w300_value`` 를 넘긴다).
        workers_of: 품목 사전 → ``(시공자 이름들, 주문 칸을 물려받았는가)``(부르는 쪽이 ``item_workers`` 로 읽어 넘긴다).
    """
    sd = structured_data if isinstance(structured_data, dict) else {}
    raw = sd.get("items") if isinstance(sd.get("items"), list) else []
    items: list[ItemIn] = []
    for line in item_lines(sd):
        item = raw[line.index]
        workers, from_order = workers_of(item)
        items.append(ItemIn(ref=line.ref, uid=line.uid, name=line.name, dates=tuple(sorted(set(line.dates))),
                            units=units_of(item), workers=tuple(workers or ()),
                            workers_from_order=bool(from_order), done=line.is_done))
    schedule = sd.get("schedule") if isinstance(sd.get("schedule"), dict) else {}
    as_visit = schedule.get("as_visit") if isinstance(schedule.get("as_visit"), dict) else {}
    as_date = str(as_visit.get("date") or "").strip()[:10] or None
    return OrderIn(order_id=order_id, items=tuple(items), status=str(status or ""),
                   regional_days=frozenset(regional_days or ()), as_visit_date=as_date,
                   as_workers=tuple(as_workers or ()))


class _Builder:
    def __init__(self, month: str, roster: Roster, config: Optional[Mapping[str, Any]],
                 overrides: Iterable[LineOverride], dismissals: Iterable[Dismissal]):
        self.month = month
        self.roster = roster
        self.config = config if isinstance(config, Mapping) else {}
        rules = self.config.get("category_rules")
        self.rules = rules if isinstance(rules, list) else None
        self.result = LinesResult(month=month)
        self.overrides: dict[tuple[str, str, int, str], LineOverride] = {}
        for ov in overrides or ():
            self.overrides[(ov.day, norm_name(roster.canon(ov.worker)), int(ov.order_id), str(ov.item_ref))] = ov
        self.used_overrides: set[tuple[str, str, int, str]] = set()
        self.dismissals = list(dismissals or ())

    # 이름 열쇠 ------------------------------------------------
    def key(self, name: str) -> str:
        shown = self.roster.canon(name)
        k = norm_name(shown)
        self.result.names.setdefault(k, shown)
        return k

    def dismissed(self, day: str, order_id: int, item: ItemIn, reason: str) -> bool:
        units = to_fraction(item.units)
        for d in self.dismissals:
            if (d.day == day and int(d.order_id) == order_id and str(d.item_ref) == item.ref and d.reason == reason
                    and str(d.item_name) == item.name and to_fraction(d.item_units) == units):
                return True
        return False

    def visit(self, worker_key: str, day: str, order_id: int, reasons: frozenset[str]) -> None:
        slot = self.result.visits.setdefault((worker_key, day), {})
        slot[order_id] = slot.get(order_id, frozenset()) | reasons

    # 품목 줄 --------------------------------------------------
    def add_order(self, order: OrderIn) -> None:
        if str(order.status or "").upper() in CANCELLED_STATUSES:
            return
        count = len(order.items)
        for position, item in enumerate(order.items, start=1):
            self.add_item(order, item, position, count)

    def add_item(self, order: OrderIn, item: ItemIn, position: int, count: int) -> None:
        dates = sorted(set(d for d in item.dates if d))
        if not dates:
            return
        day = dates[-1]
        front = [d for d in dates[:-1] if _in_month(d, self.month)]
        if not _in_month(day, self.month) and not front:
            return
        picked = names_for_item(item.workers, position, count, self.roster.all_names())
        names = [self.roster.canon(n) for n in picked.names]
        if not names:
            if not self.dismissed(day, order.order_id, item, REASON_NO_WORKER):
                self.result.checks.append(Check(REASON_NO_WORKER, day, order.order_id, item.ref, item_name=item.name))
            return
        ours = [n for n in names if not self.roster.is_separate(n)]
        if not ours:
            return
        with_outsource = len(ours) < len(names)
        name_reasons: dict[str, tuple[str, ...]] = {}
        as_order = str(order.status or "").upper() in AS_STATUSES
        for n in ours:
            reasons: list[str] = []
            if picked.failed:
                reasons.append(REASON_NAME_SPLIT_FAILED)
            if not self.roster.is_known(n):
                reasons.append(REASON_UNKNOWN_NAME)
            if as_order and item.workers_from_order and self.roster.is_as_technician(n):
                reasons.append(REASON_AS_NAME_ON_MAIN)
            name_reasons[n] = tuple(reasons)
        for d in front:
            for n in ours:
                self.visit(self.key(n), d, order.order_id, frozenset(name_reasons[n]))
        if not _in_month(day, self.month):
            return
        units = to_fraction(item.units)
        if units == 0:
            built = False
            for n in ours:
                ov_key = (day, norm_name(n), order.order_id, item.ref)
                ov = self.overrides.get(ov_key)
                if ov is not None and ov.units is not None and to_fraction(ov.units) > 0:
                    self.used_overrides.add(ov_key)
                    self.add_line(order, item, day, n, units, Fraction(0), name_reasons[n], picked, with_outsource, ov)
                    built = True
            # 자수를 넣은 분만 줄을 세운다. 넣지 않은 분이 있으면 '자수 0' 은 그대로 뜬다(보수 쪽).
            missing = any((day, norm_name(n), order.order_id, item.ref) not in self.used_overrides for n in ours)
            if (missing or not built) and not self.dismissed(day, order.order_id, item, REASON_ZERO_UNITS):
                self.result.checks.append(Check(REASON_ZERO_UNITS, day, order.order_id, item.ref, item_name=item.name))
            return
        share = units / len(ours)
        for n in ours:
            ov_key = (day, norm_name(n), order.order_id, item.ref)
            ov = self.overrides.get(ov_key)
            if ov is not None:
                self.used_overrides.add(ov_key)
            self.add_line(order, item, day, n, units, share, name_reasons[n], picked, with_outsource, ov)

    def add_line(self, order: OrderIn, item: ItemIn, day: str, name: str, units: Fraction, share: Fraction,
                 name_reasons: tuple[str, ...], picked: Any, with_outsource: bool,
                 ov: Optional[LineOverride]) -> None:
        category = find_category(item.name, self.rules)
        checks: list[str] = []
        price: Optional[int] = None
        auto: Optional[int] = None
        if category is None:
            checks.append(REASON_NO_CATEGORY)
        elif category == CATEGORY_NOT_INSTALL:
            checks.append(REASON_NOT_INSTALL)
            auto = 0
        else:
            price = unit_price(self.config, category, day)
            if price is None:
                checks.append(REASON_NO_RATE)
            else:
                auto = round_won(share * price)
        checks.extend(name_reasons)
        line_units = share
        amount = auto
        if ov is not None:
            if ov.amount is not None:
                amount = int(ov.amount)
                if amount < 0:
                    raise ValueError("직접 넣는 금액은 0 보다 작을 수 없어요")
                checks = [c for c in checks if c not in PRICE_REASONS]
            else:
                if ov.units is not None:
                    line_units = to_fraction(ov.units)
                    if line_units < 0:
                        raise ValueError("자수는 0 보다 작을 수 없어요")
                if ov.unit_price is not None:
                    price = int(ov.unit_price)
                    if price < 0:
                        raise ValueError("단가는 0 보다 작을 수 없어요")
                    checks = [c for c in checks if c not in PRICE_REASONS]
                # 단가를 모르면(분류 없음 · 단가 없음 · 시공비 아님에 단가를 안 넣음) 금액도 모른다.
                amount = round_won(line_units * price) if price is not None else None
        self.key(name)
        self.result.product_lines.append(ProductLine(
            worker=self.roster.canon(name), day=day, order_id=order.order_id, item_ref=item.ref, item_uid=item.uid,
            item_name=item.name, item_units=units, share=share, units=line_units, category=category,
            unit_price=price, auto_amount=auto, amount=amount, checks=tuple(dict.fromkeys(checks)),
            done=item.done, with_outsource=with_outsource, regional=day in order.regional_days,
            name_split=picked.split, name_sources=picked.sources, overridden=ov is not None,
        ))

    # AS 줄 ----------------------------------------------------
    def add_as(self, orders: Iterable[OrderIn], confirms: Iterable[AsConfirm]) -> None:
        auto: list[AsLine] = []
        for order in orders:
            status = str(order.status or "").upper()
            if status in CANCELLED_STATUSES or status not in AS_STATUSES:
                continue
            if not _in_month(order.as_visit_date, self.month):
                continue
            names: list[str] = []
            for text in order.as_workers:
                for part in split_name(text, self.roster.all_names()).parts:   # AS 는 품목 번호를 보지 않는다
                    n = self.roster.canon(part.name)
                    if n and not self.roster.is_separate(n) and norm_name(n) not in {norm_name(x) for x in names}:
                        names.append(n)
            for n in names or [""]:
                auto.append(AsLine(worker=n, day=str(order.as_visit_date), order_id=order.order_id, slot_worker=n,
                                   checks=(REASON_AS_CHECK,)))
        confirmed: dict[tuple[str, int, str], AsConfirm] = {}
        for c in confirms or ():
            if _in_month(c.day, self.month):
                confirmed[(c.day, int(c.order_id), norm_name(self.roster.canon(c.slot_worker)))] = c
        used: set[tuple[str, int, str]] = set()
        for line in auto:
            k = (line.day, line.order_id, norm_name(line.slot_worker))
            if k in confirmed:
                used.add(k)
                self.push_as(self.confirmed_line(confirmed[k], line.slot_worker))
            else:
                self.push_as(line)
        # 회차가 바뀌어 방문일 칸이 지워져도 확정한 줄은 그 행으로 그대로 세운다(§5.1.10).
        for k, c in confirmed.items():
            if k not in used:
                self.push_as(self.confirmed_line(c, c.slot_worker))

    def confirmed_line(self, c: AsConfirm, slot: str) -> AsLine:
        amount = c.amount
        checks: tuple[str, ...] = ()
        if amount is None and c.as_item_key:
            items = price_version(self.config, c.day).get("as_items")
            for it in items if isinstance(items, list) else []:
                if isinstance(it, Mapping) and str(it.get("key")) == str(c.as_item_key):
                    amount = int(it.get("amount") or 0)
                    break
        worker = self.roster.canon(c.worker)
        if amount is None or not worker:
            checks = (REASON_AS_CHECK,)
        elif int(amount) < 0:
            raise ValueError("AS 금액은 0 보다 작을 수 없어요")
        return AsLine(worker=worker, day=c.day, order_id=int(c.order_id), slot_worker=slot,
                      amount=int(amount or 0), confirmed=not checks, checks=checks)

    def push_as(self, line: AsLine) -> None:
        self.result.as_lines.append(line)
        if line.worker:
            self.visit(self.key(line.worker), line.day, line.order_id,
                       frozenset(line.checks) if line.checks else frozenset())

    def finish(self) -> LinesResult:
        for k, ov in self.overrides.items():
            if k not in self.used_overrides and _in_month(ov.day, self.month):
                self.result.checks.append(Check(REASON_ORPHAN_OVERRIDE, ov.day, int(ov.order_id), str(ov.item_ref),
                                                worker=ov.worker))
        return self.result


def build_lines(month: str, orders: Iterable[OrderIn], *, roster: Roster,
                config: Optional[Mapping[str, Any]] = None,
                overrides: Iterable[LineOverride] = (), dismissals: Iterable[Dismissal] = (),
                as_confirms: Iterable[AsConfirm] = ()) -> LinesResult:
    """그 달(``'YYYY-MM'``) 품목 줄 · AS 줄 · 다녀온 날 · 줄 없는 확인 필요를 만든다(§5.1.2 '가' · '가-2').

    Args:
        config: 시공비 설정(``price_versions`` · ``category_rules``). 분류 규칙이 없으면 첫 분류표를 쓴다.
    """
    orders = list(orders or ())
    builder = _Builder(month, roster, config, overrides, dismissals)
    for order in orders:
        builder.add_order(order)
    builder.add_as(orders, as_confirms)
    return builder.finish()
