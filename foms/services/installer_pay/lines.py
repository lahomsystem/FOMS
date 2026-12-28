"""설치 시공비 — 품목 → 시공 줄 · AS 방문 줄 · 확인 필요 만들기(설계서 §5.1.2 '가' · '가-2', §5.1.7 · §5.1.9 · §5.1.10 · §5.10).

부르는 쪽(달 계산 서비스)이 DB 에서 그 달 주문을 읽어 :class:`OrderIn` 으로 넘긴다. 휴지통 · 초안 주문 거르기는 부르는 쪽
쿼리 몫이고(§5.1.1 주의 3), 여기서는 상태 글자 ``CANCELLED`` · ``CANCELED`` 만 한 번 더 거른다(지키는 뜻).

- 품목이 여러 날이면 마지막 날에 한 번 센다. 이 달에 든 앞날은 자수 0 으로 '다녀온 날'(운임만)에 든다.
- 몫 자수는 ``Fraction(자수) / 우리 기사님 수`` 로 반올림하지 않고 들고 간다. 돈으로 바꿀 때만 원 단위 사사오입 한 번.
- 외주 · 협력사(별도 시공 상자) 이름은 빼고 우리 기사님끼리 다 나눈다. 우리 이름이 하나도 없는 품목은 줄이 없다.
- 확인 필요가 걸린 줄은 합계에 넣지 않는다(:attr:`ProductLine.countable`).
- 담당자가 품목에 정해 둔 시공자(:class:`~item_picks.WorkerPick`)는 시공자 칸 대신 쓰고(칸이 찼어도 — 이 품목만),
  시공자를 지운 품목은 줄 없이 :attr:`LinesResult.cleared` 에만 남긴다. 규칙으로 분류를 못 찾은 품목은 정해 둔
  분류(:class:`~item_picks.CategoryPick`)를 쓴다 — 정할 때 적어 둔 품목 이름 · 자수가 지금과 같을 때만.
- 월급 받는 AS 전담 기사님(출고 설정 AS 기사)의 AS 줄은 확정이 없으면 저절로 0원으로 닫는다(운임에는 든다). 유상 건이면
  '판단 필요', 시공 잘못 건에 본 시공자가 나갔으면 0원으로 닫는다(:mod:`as_cases`).

순수 함수만 둔다(DB · Flask 없음).
"""
from __future__ import annotations

from dataclasses import replace
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
from typing import Any, Iterable, Mapping, Optional

from foms.services.installer_pay.classify import (
    CATEGORY_NOT_INSTALL, find_category, height_category, is_cost_item, price_version, unit_price,
)
from foms.services.installer_pay.as_cases import (
    auto_as_line,
    case_for,
    fault_own_line,
    follow_worker,
    main_keys,
    no_visit_day,
    with_case,
)
from foms.services.installer_pay.item_picks import CategoryPick, PickIndex, WorkerPick
from foms.services.installer_pay.remake_lines import add_remake, is_remake_item
from foms.services.installer_pay.names import names_for_item, norm_name, split_name
from foms.services.installer_pay.sized import sized_price
from foms.services.installer_pay.line_types import (  # noqa: F401  (바깥에서 lines 이름으로 부른다)
    AS_STATUSES,
    CANCELLED_STATUSES,
    AsCase,
    AsConfirm,
    AsLine,
    Check,
    ClearedItem,
    Dismissal,
    ItemIn,
    LineOverride,
    LinesResult,
    NAME_REASONS,
    OrderIn,
    PRICE_REASONS,
    ProductLine,
    REASON_AS_CHECK,
    REASON_AS_NAME_ON_MAIN,
    REASON_NAME_SPLIT_FAILED,
    REASON_NOT_INSTALL,
    REASON_NO_CATEGORY,
    REASON_NO_DATE,
    REASON_NO_ITEMS,
    REASON_NO_RATE,
    REASON_NO_WORKER,
    REASON_ORPHAN_OVERRIDE,
    REASON_UNKNOWN_NAME,
    REASON_WORKERS_CHANGED,
    REASON_ZERO_UNITS,
    Roster,
)
from foms.services.installer_pay.order_input import as_workers_changed, order_from_structured
from foms.services.installer_pay.pending import pending_of

__all__ = [
    "AS_STATUSES",
    "CANCELLED_STATUSES",
    "AsConfirm",
    "AsLine",
    "Check",
    "ClearedItem",
    "Dismissal",
    "ItemIn",
    "LineOverride",
    "LinesResult",
    "NAME_REASONS",
    "OrderIn",
    "PRICE_REASONS",
    "ProductLine",
    "REASON_AS_CHECK",
    "units_text",
    "REASON_AS_NAME_ON_MAIN",
    "REASON_NAME_SPLIT_FAILED",
    "REASON_NOT_INSTALL",
    "REASON_NO_CATEGORY",
    "REASON_NO_DATE",
    "REASON_NO_ITEMS",
    "REASON_NO_RATE",
    "REASON_NO_WORKER",
    "REASON_ORPHAN_OVERRIDE",
    "REASON_UNKNOWN_NAME",
    "REASON_WORKERS_CHANGED",
    "REASON_ZERO_UNITS",
    "Roster",
    "as_workers_changed",
    "build_lines",
    "order_from_structured",
    "round_won",
    "to_fraction",
]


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


def _in_month(day: Optional[str], month: str) -> bool:
    return bool(day) and str(day)[:7] == month


def _same_units(given: Fraction, share: Fraction) -> bool:
    """넣은 자수가 자동 몫 자수와 같은가. 화면은 몫을 소수 둘째 자리까지 보이므로(달 화면 ``_num``) 그 자리로
    사사오입한 몫과 같아도 같은 것으로 본다 — 단가만 바꾸면서 보이던 자수를 그대로 보낸 경우다."""
    if given == share:
        return True
    shown = (Decimal(share.numerator) / Decimal(share.denominator)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return given == Fraction(shown)


def _apply_override(ov: Optional[LineOverride], share: Fraction, price: Optional[int], auto: Optional[int],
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
        self.overrides: dict[tuple[str, str, int, str], LineOverride] = {}
        # 같은 줄에 살아 있는 고침이 둘 이상(옛 이름 · 지금 이름으로 따로 저장된 것 등) — 하나를 고르지 않는다.
        self.override_clash: dict[tuple[str, str, int, str], list[LineOverride]] = {}
        for ov in overrides or ():
            k = (ov.day, norm_name(roster.canon(ov.worker)), int(ov.order_id), str(ov.item_ref))
            if k in self.overrides:
                self.override_clash.setdefault(k, [self.overrides[k]]).append(ov)
            else:
                self.overrides[k] = ov
        self.used_overrides: set[tuple[str, str, int, str]] = set()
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
            days = sorted(d for d in order.order_dates if _in_month(d, self.month))
            if days:   # 이 달에 시공일이 있는데 셀 품목이 없다 — 조용히 0원으로 두지 않는다
                self.result.checks.append(Check(REASON_NO_ITEMS, days[-1], order.order_id))
            return
        month_days = sorted(d for it in order.items for d in it.dates if _in_month(d, self.month))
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
        if not dates:
            return
        day = dates[-1]
        front = [d for d in dates[:-1] if _in_month(d, self.month)]
        if not _in_month(day, self.month) and not front:
            return
        picked = names_for_item(item.workers, position, count, self.roster.all_names())
        names = [self.roster.canon(n) for n in picked.names]
        # 담당자가 이 품목에 정해 둔 시공자가 있으면 시공자 칸 대신 쓴다(칸이 비었든 엉뚱한 사람이 적혔든 — 이 품목만).
        wpick, stale = self.worker_picks.find(day, order.order_id, item.ref, lambda p: self.same_item(p, item))
        if wpick is not None and wpick.cleared:   # 시공자를 지웠다 — 줄 · 확인 필요 없이 되돌릴 수 있게만 남긴다
            self.result.cleared.append(ClearedItem(day, order.order_id, item.ref, item.name, units_text(item.units),
                                                   tuple(names), wpick.entry_id))
            return
        if wpick is not None:
            names = [self.roster.canon(n) for n in wpick.workers]
            picked = replace(picked, names=tuple(names), failed=False)
        if not names:
            # AS 접수가 시공자 칸을 비운 주문이면 '없음'이 아니라 '바뀜'이다(본 시공은 접수 전 사람이 했다).
            why = REASON_WORKERS_CHANGED if order.workers_changed else REASON_NO_WORKER
            if why == REASON_NO_WORKER and stale is None and to_fraction(item.units) == 0 and is_cost_item(item.name, self.rules):
                return   # 운임 · 배송비처럼 자수 없는 비용 품목은 시공자가 없는 게 맞다(12-28)
            if not self.dismissed(day, order.order_id, item, why):   # 못 쓴 시공자 정하기는 그 번호를 싣는다
                self.result.checks.append(Check(why, day, order.order_id, item.ref, item_name=item.name,
                                                item_units=units_text(item.units), entry_id=stale))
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
            if wpick is None and as_order and item.workers_from_order and self.roster.is_as_technician(n):
                reasons.append(REASON_AS_NAME_ON_MAIN)
            if wpick is None and order.workers_changed:   # 정해 둔 시공자는 담당자가 고른 이름이다
                reasons.append(REASON_WORKERS_CHANGED)
            name_reasons[n] = tuple(reasons)
        for d in front:
            for n in ours:
                self.visit(self.key(n), d, order.order_id, frozenset(name_reasons[n]))
        if not _in_month(day, self.month):
            return
        units = to_fraction(item.units)
        if units == 0:
            # 자수가 0 이어도 그날 그 현장에 다녀왔다 — 운임 후보(가장 먼 곳)에서 빠지지 않게 다녀온 날로 남긴다.
            for n in ours:
                self.visit(self.key(n), day, order.order_id, frozenset(name_reasons[n]))
            built = False
            for n in ours:
                ov_key = (day, norm_name(n), order.order_id, item.ref)
                ov = self.overrides.get(ov_key)
                if (ov is not None and ov.units is not None and to_fraction(ov.units) > 0
                        and self.same_item(ov, item)):
                    self.used_overrides.add(ov_key)
                    self.add_line(order, item, day, n, units, Fraction(0), name_reasons[n], picked, with_outsource, ov,
                                  wpick)
                    built = True
            # 자수를 넣은 분만 줄을 세운다. 넣지 않은 분이 있으면 '자수 0' 은 그대로 뜬다(보수 쪽).
            missing = any((day, norm_name(n), order.order_id, item.ref) not in self.used_overrides for n in ours)
            if (missing or not built) and not self.dismissed(day, order.order_id, item, REASON_ZERO_UNITS):
                self.result.checks.append(Check(REASON_ZERO_UNITS, day, order.order_id, item.ref, item_name=item.name,
                                                item_units=units_text(item.units)))
                self.result.pending.extend(pending_of(ours, self.key, self.used_overrides, day, order.order_id, item))
            return
        share = units / len(ours)
        for n in ours:
            ov_key = (day, norm_name(n), order.order_id, item.ref)
            ov = self.overrides.get(ov_key)
            if ov is not None:
                self.used_overrides.add(ov_key)
            self.add_line(order, item, day, n, units, share, name_reasons[n], picked, with_outsource, ov, wpick)

    def add_line(self, order: OrderIn, item: ItemIn, day: str, name: str, units: Fraction, share: Fraction,
                 name_reasons: tuple[str, ...], picked: Any, with_outsource: bool,
                 ov: Optional[LineOverride], wpick: Optional[WorkerPick] = None) -> None:
        # 이름 규칙 결과에만 높이 조건을 붙인다(담당자가 정한 분류는 그대로 — 아래 cpick).
        category = height_category(find_category(item.name, self.rules), item.height_mm, self.height_rules)
        cpick, cstale = None, None
        if category is None:   # 규칙으로 못 찾았다 — 담당자가 이 품목에 정해 둔 분류가 있으면 그것을 쓴다
            cpick, cstale = self.category_picks.find(day, order.order_id, item.ref, lambda p: self.same_item(p, item))
            category = cpick.category if cpick is not None else None
        checks: list[str] = []
        price: Optional[int] = None
        auto: Optional[int] = None
        price_label: Optional[str] = None
        half = is_remake_item(order.remake_items, item.uid, item.ref)   # 재시공 품목은 처음 시공비 절반(12-21)
        part = Fraction(1, 2) if half else Fraction(1)
        if category is None:
            checks.append(REASON_NO_CATEGORY)
        elif category == CATEGORY_NOT_INSTALL:
            checks.append(REASON_NOT_INSTALL)
            auto = 0
        else:
            price = unit_price(self.config, category, day)
            sized = sized_price(category, item.name, item.width_mm, units, price_version(self.config, day),
                                REASON_NO_RATE)
            if sized is not None:   # 크기별 값(§5.1.3-1) — 품목 하나 값을 우리 기사님 몫(share/units)으로 나눈다
                price = None
                if sized.reason is not None or units <= 0:
                    checks.append(sized.reason or REASON_NO_RATE)
                else:
                    auto, price_label = round_won(sized.amount * share * part / units), sized.label
            elif price is None:
                checks.append(REASON_NO_RATE)
            else:
                auto = round_won(share * price * part)
        checks.extend(name_reasons)
        clash = (day, norm_name(name), order.order_id, item.ref) in self.override_clash
        applied = ov is not None and not clash and self.same_item(ov, item)
        if ov is not None and not applied:
            # 고친 뒤 품목 이름 · 자수가 바뀌었거나 같은 줄에 고침이 둘이다 — 엉뚱한 값을 덮지 않고 줄째 확인 필요로
            # (자동 금액도 합계에서 뺀다).
            checks.append(REASON_ORPHAN_OVERRIDE)
        line_units, price, amount, checks, units_changed = _apply_override(ov if applied else None, share, price,
                                                                           auto, checks)
        self.key(name)
        self.result.product_lines.append(ProductLine(
            worker=self.roster.canon(name), day=day, order_id=order.order_id, item_ref=item.ref, item_uid=item.uid,
            item_name=item.name, item_units=units, share=share, units=line_units, category=category,
            unit_price=price, auto_amount=auto, amount=amount, checks=tuple(dict.fromkeys(checks)),
            done=item.done, with_outsource=with_outsource, regional=day in order.regional_days,
            name_split=picked.split, name_sources=picked.sources, overridden=applied,
            date_fallback=item.date_fallback, override_entry_id=ov.entry_id if ov is not None else None,
            override_mode=ov.mode if applied else None,
            units_overridden=units_changed,
            workers_picked=wpick is not None, worker_pick_entry_id=wpick.entry_id if wpick is not None else None,
            category_picked=cpick is not None,
            category_pick_entry_id=cpick.entry_id if cpick is not None else cstale,
            price_label=price_label if amount == auto and not checks else None, remake_half=half,
        ))

    # AS 줄 ----------------------------------------------------
    def add_as(self, orders: Iterable[OrderIn], confirms: Iterable[AsConfirm]) -> None:
        orders = list(orders or ())
        auto: list[AsLine] = []
        for order in orders:
            status = str(order.status or "").upper()
            if status in CANCELLED_STATUSES or status not in AS_STATUSES:
                continue
            if not _in_month(order.as_visit_date, self.month) or no_visit_day(order, order.as_visit_date):
                continue   # 방문 없이 종료한 건 — 자동 줄 · 확정 줄 · 운임 · 날 계산 모두에서 뺀다
            names: list[str] = []
            for text in order.as_workers:
                for part in split_name(text, self.roster.all_names()).parts:   # AS 는 품목 번호를 보지 않는다
                    n = self.roster.canon(part.name)
                    if n and not self.roster.is_separate(n) and norm_name(n) not in {norm_name(x) for x in names}:
                        names.append(n)
            mains = main_keys(order, self.roster)   # 본 시공자 · 건 판정(시공 잘못 · 월급 기사님 유상)은 as_cases
            auto.extend(auto_as_line(order, str(order.as_visit_date), n, self.roster, mains) for n in names or [""])
        by_id = {o.order_id: o for o in orders}
        confirmed: dict[tuple[str, int, str], list[AsConfirm]] = {}
        for c in confirms or ():
            if _in_month(c.day, self.month) and not no_visit_day(by_id.get(int(c.order_id)), c.day):
                confirmed.setdefault((c.day, int(c.order_id), norm_name(self.roster.canon(c.slot_worker))), []).append(c)
        confirmed, used = follow_worker(auto, confirmed, self.roster.canon), set()
        for line in auto:
            k = (line.day, line.order_id, norm_name(line.slot_worker))
            if k in confirmed:
                used.add(k)
                self.push_confirmed(confirmed[k], line.slot_worker, line.case, main_keys(by_id[k[1]], self.roster))
            else:
                self.push_as(line)
        # 회차가 바뀌어 방문일 칸이 지워져도 확정한 줄은 그 행으로 그대로 세운다(§5.1.10).
        for k, group in confirmed.items():
            if k not in used:
                o = by_id.get(k[1])
                self.push_confirmed(group, group[0].slot_worker, case_for(o, k[0]) if o is not None else None,
                                    main_keys(o, self.roster) if o is not None else frozenset())

    def push_confirmed(self, group: list[AsConfirm], slot: str, case: Optional[AsCase] = None,
                       mains: frozenset[str] = frozenset()) -> None:
        """한 AS 줄의 확정들. 둘 이상이면 하나를 고르지 않고 모두 확인 필요로 둔다(담당자가 하나를 지우면 풀린다)."""
        for c in group:
            line = fault_own_line(with_case(self.confirmed_line(c, slot), case), mains)
            if len(group) > 1:
                line = replace(line, confirmed=False, checks=(REASON_AS_CHECK,))
            self.push_as(line)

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
        if c.absent:   # 줄에 적혔지만 실제로 안 간 기사님 — 0원으로 닫는다(운임에도 안 든다, push_as)
            return AsLine(worker=worker, day=c.day, order_id=int(c.order_id), slot_worker=slot, amount=0,
                          confirmed=True, entry_id=c.entry_id, absent=True)
        if amount is None or not worker:
            checks = (REASON_AS_CHECK,)
        elif int(amount) < 0:
            raise ValueError("AS 금액은 0 보다 작을 수 없습니다")
        return AsLine(worker=worker, day=c.day, order_id=int(c.order_id), slot_worker=slot,
                      amount=int(amount or 0), confirmed=not checks, checks=checks, entry_id=c.entry_id)

    def push_as(self, line: AsLine) -> None:
        self.result.as_lines.append(line)
        if line.absent and not line.checks:   # 안 간 곳은 그날 다녀온 곳이 아니다
            return
        if line.worker:
            self.visit(self.key(line.worker), line.day, line.order_id,
                       frozenset(line.checks) if line.checks else frozenset())

    def finish(self) -> LinesResult:
        extra = [ov for group in self.override_clash.values() for ov in group[1:]]   # 줄에 실리지 못한 둘째 고침부터
        for k, ov in [*self.overrides.items(), *((None, ov) for ov in extra)]:
            if k not in self.used_overrides and _in_month(ov.day, self.month):
                self.result.checks.append(Check(REASON_ORPHAN_OVERRIDE, ov.day, int(ov.order_id), str(ov.item_ref),
                                                worker=ov.worker, entry_id=ov.entry_id))
        return self.result


def build_lines(month: str, orders: Iterable[OrderIn], *, roster: Roster,
                config: Optional[Mapping[str, Any]] = None,
                overrides: Iterable[LineOverride] = (), dismissals: Iterable[Dismissal] = (),
                as_confirms: Iterable[AsConfirm] = (), worker_picks: Optional[Iterable[WorkerPick]] = None,
                category_picks: Optional[Iterable[CategoryPick]] = None) -> LinesResult:
    """그 달(``'YYYY-MM'``) 품목 줄 · AS 줄 · 다녀온 날 · 줄 없는 확인 필요를 만든다(§5.1.2 '가' · '가-2').

    Args:
        config: 시공비 설정(``price_versions`` · ``category_rules``). 분류 규칙이 없으면 첫 분류표를 쓴다.
        worker_picks · category_picks: 담당자가 품목 하나에 정해 둔 시공자 · 분류(:mod:`item_picks`, 없으면 안 씀).
    """
    orders = list(orders or ())
    builder = _Builder(month, roster, config, overrides, dismissals, worker_picks, category_picks)
    for order in orders:
        builder.add_order(order)
    builder.add_as(orders, as_confirms)
    add_remake(builder, orders)   # 재시공 재방문 줄 — 처음 시공 줄은 그대로
    return builder.finish()
