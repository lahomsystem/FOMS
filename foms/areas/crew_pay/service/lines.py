"""한 달의 품목 줄 · AS 줄을 세운다."""

from __future__ import annotations

from dataclasses import dataclass, replace
from fractions import Fraction
from functools import cached_property
from typing import Any, Iterable, Mapping, Optional

from foms.areas.crew_pay.schemas.line_types import (
    AS_STATUSES,
    AsConfirm,
    CANCELLED_STATUSES,
    Check,
    ClearedItem,
    Dismissal,
    ItemIn,
    LineOverride,
    LinesResult,
    OrderIn,
    ProductLine,
    REASON_AS_NAME_ON_MAIN,
    REASON_NAME_SPLIT_FAILED,
    REASON_NO_DATE,
    REASON_NO_ITEMS,
    REASON_NO_WORKER,
    REASON_ORPHAN_OVERRIDE,
    REASON_UNKNOWN_NAME,
    REASON_WORKERS_CHANGED,
    REASON_ZERO_UNITS,
    Roster,
)
from foms.areas.crew_pay.schemas.month_names import in_month
from foms.areas.crew_pay.schemas.worker_key import norm_name
from foms.areas.crew_pay.service.as_lines import add_as
from foms.areas.crew_pay.service.classify import find_category, height_category, is_cost_item
from foms.areas.crew_pay.service.item_picks import CategoryPick, PickIndex, WorkerPick
from foms.areas.crew_pay.service.line_money import apply_override, auto_price
from foms.areas.crew_pay.service.names import names_for_item
from foms.areas.crew_pay.service.pending import pending_of
from foms.areas.crew_pay.service.remake_lines import add_remake, is_remake_item
from foms.areas.crew_pay.service.units import to_fraction, units_text

__all__ = ["build_lines"]

#: 품목 줄 하나를 가리키는 열쇠 — (날, 기사님 열쇠, 주문 번호, 품목).
_LineKey = tuple[str, str, int, str]


@dataclass(frozen=True)
class _ItemWork:
    """품목 하나를 누가 언제 시공했는지. 외주를 뺀 우리 기사님(``ours``)끼리 자수를 나눈다."""

    order: OrderIn
    item: ItemIn
    day: str
    ours: list[str]
    name_reasons: dict[str, tuple[str, ...]]
    picked: Any
    with_outsource: bool
    wpick: Optional[WorkerPick]

    @cached_property
    def units(self) -> Fraction:
        return to_fraction(self.item.units)

    def line_key(self, name: str) -> _LineKey:
        return self.day, norm_name(name), self.order.order_id, self.item.ref


class _Builder:
    def __init__(self, month: str, roster: Roster, config: Optional[Mapping[str, Any]],
                 overrides: Iterable[LineOverride], dismissals: Iterable[Dismissal],
                 worker_picks: Optional[Iterable[WorkerPick]] = None,
                 category_picks: Optional[Iterable[CategoryPick]] = None):
        self.month = month
        self.roster = roster
        self.config = config if isinstance(config, Mapping) else {}
        rules = self.config.get("category_rules")
        self.rules = rules if isinstance(rules, list) else None
        height_rules = self.config.get("height_rules")   # 없으면 classify 기본(붙박이장 높이 조건)
        self.height_rules = height_rules if isinstance(height_rules, list) else None
        self.result = LinesResult(month=month)
        self.overrides: dict[_LineKey, LineOverride] = {}
        # 같은 줄에 살아 있는 고침이 둘 이상(옛 이름 · 지금 이름으로 따로 저장된 것 등) — 하나를 고르지 않는다.
        self.override_clash: dict[_LineKey, list[LineOverride]] = {}
        for ov in overrides or ():
            k = (ov.day, norm_name(roster.canon(ov.worker)), int(ov.order_id), str(ov.item_ref))
            if k in self.overrides:
                self.override_clash.setdefault(k, [self.overrides[k]]).append(ov)
            else:
                self.overrides[k] = ov
        self.used_overrides: set[_LineKey] = set()
        self.dismissals = list(dismissals or ())
        self.worker_picks = PickIndex(worker_picks)
        self.category_picks = PickIndex(category_picks)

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

    @staticmethod
    def same_item(ov: LineOverride, item: ItemIn) -> bool:
        """고칠 때 적어 둔 품목 이름 · 자수가 지금과 같은가(적어 두지 않았으면 같은 것으로 본다)."""
        if ov.item_name is not None and str(ov.item_name) != item.name:
            return False
        return ov.item_units is None or to_fraction(ov.item_units) == to_fraction(item.units)

    def visit(self, worker_key: str, day: str, order_id: int, reasons: frozenset[str]) -> None:
        slot = self.result.visits.setdefault((worker_key, day), {})
        slot[order_id] = slot.get(order_id, frozenset()) | reasons

    # 품목 줄 --------------------------------------------------
    def add_order(self, order: OrderIn) -> None:
        if str(order.status or "").upper() in CANCELLED_STATUSES:
            return
        if not order.items:
            days = sorted(d for d in order.order_dates if in_month(d, self.month))
            if days:   # 이 달에 시공일이 있는데 셀 품목이 없다 — 조용히 0원으로 두지 않는다
                self.result.checks.append(Check(REASON_NO_ITEMS, days[-1], order.order_id))
            return
        month_days = sorted(d for it in order.items for d in it.dates if in_month(d, self.month))
        count = len(order.items)
        for position, item in enumerate(order.items, start=1):
            if not any(item.dates) and month_days:
                # 같은 주문 다른 품목은 이 달에 시공하는데 이 품목만 날이 없다(주문 칸 · scheduled_date 도 빔).
                if not self.dismissed(month_days[0], order.order_id, item, REASON_NO_DATE):
                    self.result.checks.append(Check(REASON_NO_DATE, month_days[0], order.order_id, item.ref,
                                                    item_name=item.name))
                continue
            self.add_item(order, item, position, count)

    def add_item(self, order: OrderIn, item: ItemIn, position: int, count: int) -> None:
        dates = sorted(set(d for d in item.dates if d))
        front = [d for d in dates[:-1] if in_month(d, self.month)]
        if not dates or (not in_month(dates[-1], self.month) and not front):
            return
        work = self.item_work(order, item, dates[-1], position, count)
        if work is None:
            return
        for d in front:
            self.visit_all(work, d)
        if not in_month(work.day, self.month):
            return
        if work.units == 0:
            self.add_zero_units(work)
            return
        share = work.units / len(work.ours)
        for n in work.ours:
            ov = self.overrides.get(work.line_key(n))
            if ov is not None:
                self.used_overrides.add(work.line_key(n))
            self.add_line(work, n, share, ov)

    def item_work(self, order: OrderIn, item: ItemIn, day: str, position: int, count: int) -> Optional[_ItemWork]:
        """이 품목을 맡은 분들. 지운 품목 · 이름 없는 품목 · 외주만 간 품목이면 None(남길 것은 남기고)."""
        picked = names_for_item(item.workers, position, count, self.roster.all_names())
        names = [self.roster.canon(n) for n in picked.names]
        # 담당자가 이 품목에 정해 둔 시공자가 있으면 시공자 칸 대신 쓴다(칸이 비었든 엉뚱한 사람이 적혔든 — 이 품목만).
        wpick, stale = self.worker_picks.find(day, order.order_id, item.ref, lambda p: self.same_item(p, item))
        if wpick is not None and wpick.cleared:   # 시공자를 지웠다 — 줄 · 확인 필요 없이 되돌릴 수 있게만 남긴다
            self.result.cleared.append(ClearedItem(day, order.order_id, item.ref, item.name, units_text(item.units),
                                                   tuple(names), wpick.entry_id))
            return None
        if wpick is not None:
            names = [self.roster.canon(n) for n in wpick.workers]
            picked = replace(picked, names=tuple(names), failed=False)
        if not names:
            self.check_no_worker(order, item, day, stale)
            return None
        ours = [n for n in names if not self.roster.is_separate(n)]
        if not ours:
            return None
        reasons = {n: self.name_reasons(order, item, n, picked.failed, wpick is not None) for n in ours}
        return _ItemWork(order, item, day, ours, reasons, picked, len(ours) < len(names), wpick)

    def check_no_worker(self, order: OrderIn, item: ItemIn, day: str, stale: Optional[int]) -> None:
        # AS 접수가 시공자 칸을 비운 주문이면 '없음'이 아니라 '바뀜'이다(본 시공은 접수 전 사람이 했다).
        why = REASON_WORKERS_CHANGED if order.workers_changed else REASON_NO_WORKER
        if why == REASON_NO_WORKER and stale is None and self.is_unsized_cost(item):
            return
        if not self.dismissed(day, order.order_id, item, why):   # 못 쓴 시공자 정하기는 그 번호를 싣는다
            self.result.checks.append(Check(why, day, order.order_id, item.ref, item_name=item.name,
                                            item_units=units_text(item.units), entry_id=stale))

    def is_unsized_cost(self, item: ItemIn) -> bool:
        """자수 없는 비용 품목(운임 · 배송비)은 시공자가 없는 게 맞다. 자수가 있으면 진짜 시공일 수 있어 묻는다."""
        return to_fraction(item.units) == 0 and is_cost_item(item.name, self.rules)

    def name_reasons(self, order: OrderIn, item: ItemIn, name: str, split_failed: bool,
                     hand_picked: bool) -> tuple[str, ...]:
        """이 이름을 그대로 믿기 어려운 까닭. 담당자가 정해 둔 시공자(``hand_picked``)는 칸이 바뀐 것을 묻지 않는다."""
        as_order = str(order.status or "").upper() in AS_STATUSES
        reasons: list[str] = []
        if split_failed:
            reasons.append(REASON_NAME_SPLIT_FAILED)
        if not self.roster.is_known(name):
            reasons.append(REASON_UNKNOWN_NAME)
        if not hand_picked and as_order and item.workers_from_order and self.roster.is_as_technician(name):
            reasons.append(REASON_AS_NAME_ON_MAIN)
        if not hand_picked and order.workers_changed:
            reasons.append(REASON_WORKERS_CHANGED)
        return tuple(reasons)

    def visit_all(self, work: _ItemWork, day: str) -> None:
        for n in work.ours:
            self.visit(self.key(n), day, work.order.order_id, frozenset(work.name_reasons[n]))

    def add_zero_units(self, work: _ItemWork) -> None:
        """자수가 0 인 품목. 담당자가 자수를 넣은 분만 줄을 세우고, 안 넣은 분이 있으면 '자수 0' 을 그대로 띄운다."""
        order, item, day = work.order, work.item, work.day
        # 자수가 0 이어도 그날 그 현장에 다녀왔다 — 운임 후보(가장 먼 곳)에서 빠지지 않게 다녀온 날로 남긴다.
        self.visit_all(work, day)
        built = False
        for n in work.ours:
            ov = self.overrides.get(work.line_key(n))
            if ov is not None and ov.units is not None and to_fraction(ov.units) > 0 and self.same_item(ov, item):
                self.used_overrides.add(work.line_key(n))
                self.add_line(work, n, Fraction(0), ov)
                built = True
        missing = any(work.line_key(n) not in self.used_overrides for n in work.ours)
        if (missing or not built) and not self.dismissed(day, order.order_id, item, REASON_ZERO_UNITS):
            self.result.checks.append(Check(REASON_ZERO_UNITS, day, order.order_id, item.ref, item_name=item.name,
                                            item_units=units_text(item.units)))
            self.result.pending.extend(pending_of(work.ours, self.key, self.used_overrides, day, order.order_id, item))

    def category_of(self, work: _ItemWork) -> tuple[Optional[str], bool, Optional[int]]:
        """``(분류, 담당자가 정한 분류인가, 분류 정하기 번호)``."""
        item = work.item
        # 이름 규칙 결과에만 높이 조건을 붙인다(담당자가 정한 분류는 그대로).
        category = height_category(find_category(item.name, self.rules), item.height_mm, self.height_rules)
        if category is not None:
            return category, False, None
        # 규칙으로 못 찾았다 — 담당자가 이 품목에 정해 둔 분류가 있으면 그것을 쓴다
        cpick, stale = self.category_picks.find(work.day, work.order.order_id, item.ref,
                                                lambda p: self.same_item(p, item))
        return (None, False, stale) if cpick is None else (cpick.category, True, cpick.entry_id)

    def add_line(self, work: _ItemWork, name: str, share: Fraction, ov: Optional[LineOverride]) -> None:
        order, item, day, wpick = work.order, work.item, work.day, work.wpick
        category, category_picked, category_entry_id = self.category_of(work)
        half = is_remake_item(order.remake_items, item.uid, item.ref)   # 재시공 품목은 처음 시공비 절반
        auto = auto_price(self.config, item, category, day, units=work.units, share=share,
                          part=Fraction(1, 2) if half else Fraction(1))
        checks = [*auto.checks, *work.name_reasons[name]]
        applied = ov is not None and work.line_key(name) not in self.override_clash and self.same_item(ov, item)
        if ov is not None and not applied:
            # 고친 뒤 품목 이름 · 자수가 바뀌었거나 같은 줄에 고침이 둘이다 — 엉뚱한 값을 덮지 않고 줄째 확인 필요로
            # (자동 금액도 합계에서 뺀다).
            checks.append(REASON_ORPHAN_OVERRIDE)
        line_units, price, amount, checks, units_changed = apply_override(ov if applied else None, share, auto.price,
                                                                          auto.amount, checks)
        self.key(name)
        self.result.product_lines.append(ProductLine(
            worker=self.roster.canon(name), day=day, order_id=order.order_id, item_ref=item.ref, item_uid=item.uid,
            item_name=item.name, item_units=work.units, share=share, units=line_units, category=category,
            unit_price=price, auto_amount=auto.amount, amount=amount, checks=tuple(dict.fromkeys(checks)),
            done=item.done, with_outsource=work.with_outsource, regional=day in order.regional_days,
            name_split=work.picked.split, name_sources=work.picked.sources, overridden=applied,
            date_fallback=item.date_fallback, override_entry_id=ov.entry_id if ov is not None else None,
            override_mode=ov.mode if applied else None,
            units_overridden=units_changed,
            workers_picked=wpick is not None, worker_pick_entry_id=wpick.entry_id if wpick is not None else None,
            category_picked=category_picked, category_pick_entry_id=category_entry_id,
            price_label=auto.label if amount == auto.amount and not checks else None, remake_half=half,
        ))

    def finish(self) -> LinesResult:
        extra = [ov for group in self.override_clash.values() for ov in group[1:]]   # 줄에 실리지 못한 둘째 고침부터
        for k, ov in [*self.overrides.items(), *((None, ov) for ov in extra)]:
            if k not in self.used_overrides and in_month(ov.day, self.month):
                self.result.checks.append(Check(REASON_ORPHAN_OVERRIDE, ov.day, int(ov.order_id), str(ov.item_ref),
                                                worker=ov.worker, entry_id=ov.entry_id))
        return self.result


def build_lines(month: str, orders: Iterable[OrderIn], *, roster: Roster,
                config: Optional[Mapping[str, Any]] = None,
                overrides: Iterable[LineOverride] = (), dismissals: Iterable[Dismissal] = (),
                as_confirms: Iterable[AsConfirm] = (), worker_picks: Optional[Iterable[WorkerPick]] = None,
                category_picks: Optional[Iterable[CategoryPick]] = None) -> LinesResult:
    """그 달(``'YYYY-MM'``) 품목 줄 · AS 줄 · 다녀온 날 · 줄 없는 확인 필요를 만든다.

    Args:
        config: 시공비 설정(``price_versions`` · ``category_rules``). 분류 규칙이 없으면 첫 분류표를 쓴다.
        worker_picks · category_picks: 담당자가 품목 하나에 정해 둔 시공자 · 분류(:mod:`item_picks`, 없으면 안 씀).
    """
    orders = list(orders or ())
    builder = _Builder(month, roster, config, overrides, dismissals, worker_picks, category_picks)
    for order in orders:
        builder.add_order(order)
    add_as(builder, orders, as_confirms)
    add_remake(builder, orders)   # 재시공 재방문 줄 — 처음 시공 줄은 그대로
    return builder.finish()
