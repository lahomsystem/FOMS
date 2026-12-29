"""AS 방문 줄과 담당자가 확정한 AS 줄을 세운다."""

from __future__ import annotations

from dataclasses import replace
from typing import Any, Iterable, Mapping, Optional

from foms.areas.crew_pay.schemas.line_types import (
    AsCase,
    AsConfirm,
    AsLine,
    OrderIn,
    REASON_AS_CHECK,
)
from foms.areas.crew_pay.schemas.month_names import in_month
from foms.areas.crew_pay.schemas.worker_key import norm_name
from foms.areas.crew_pay.service.as_cases import (
    auto_as_lines,
    case_for,
    fault_own_line,
    follow_worker,
    main_keys,
    no_visit_day,
    with_case,
)
from foms.areas.crew_pay.service.classify import price_version

__all__ = ["add_as"]

#: 한 AS 줄을 가리키는 열쇠 — (방문일, 주문 번호, 적힌 기사님).
_SlotKey = tuple[str, int, str]


def add_as(builder: Any, orders: Iterable[OrderIn], confirms: Iterable[AsConfirm]) -> None:
    """그 달 AS 줄을 ``builder.result.as_lines`` 에 붙인다. 확정이 있는 줄은 확정한 값으로 세운다."""
    orders = list(orders or ())
    auto = [line for order in orders
            for line in auto_as_lines(order, builder.roster, lambda day: in_month(day, builder.month))]
    by_id = {o.order_id: o for o in orders}
    confirmed = follow_worker(auto, _confirmed_groups(builder, by_id, confirms), builder.roster.canon)
    used: set[_SlotKey] = set()
    for line in auto:
        k = (line.day, line.order_id, norm_name(line.slot_worker))
        if k in confirmed:
            used.add(k)
            _push_confirmed(builder, confirmed[k], line.slot_worker, line.case,
                            main_keys(by_id[k[1]], builder.roster))
        else:
            _push_as(builder, line)
    # 회차가 바뀌어 방문일 칸이 지워져도 확정한 줄은 그 행으로 그대로 세운다.
    for k, group in confirmed.items():
        if k not in used:
            o = by_id.get(k[1])
            _push_confirmed(builder, group, group[0].slot_worker, case_for(o, k[0]) if o is not None else None,
                            main_keys(o, builder.roster) if o is not None else frozenset())


def _confirmed_groups(builder: Any, by_id: Mapping[int, OrderIn],
                      confirms: Iterable[AsConfirm]) -> dict[_SlotKey, list[AsConfirm]]:
    confirmed: dict[_SlotKey, list[AsConfirm]] = {}
    for c in confirms or ():
        if in_month(c.day, builder.month) and not no_visit_day(by_id.get(int(c.order_id)), c.day):
            key = (c.day, int(c.order_id), norm_name(builder.roster.canon(c.slot_worker)))
            confirmed.setdefault(key, []).append(c)
    return confirmed


def _push_confirmed(builder: Any, group: list[AsConfirm], slot: str, case: Optional[AsCase],
                    mains: frozenset[str]) -> None:
    """한 AS 줄의 확정들. 둘 이상이면 하나를 고르지 않고 모두 확인 필요로 둔다(담당자가 하나를 지우면 풀린다)."""
    for c in group:
        line = fault_own_line(with_case(_confirmed_line(builder, c, slot), case), mains)
        if len(group) > 1:
            line = replace(line, confirmed=False, checks=(REASON_AS_CHECK,))
        _push_as(builder, line)


def _as_item_amount(config: Mapping[str, Any], c: AsConfirm) -> Optional[int]:
    """확정할 때 고른 AS 항목의 단가표 금액. 그 항목이 없으면 None."""
    items = price_version(config, c.day).get("as_items")
    for it in items if isinstance(items, list) else []:
        if isinstance(it, Mapping) and str(it.get("key")) == str(c.as_item_key):
            return int(it.get("amount") or 0)
    return None


def _confirmed_line(builder: Any, c: AsConfirm, slot: str) -> AsLine:
    amount = c.amount
    checks: tuple[str, ...] = ()
    if amount is None and c.as_item_key:
        amount = _as_item_amount(builder.config, c)
    worker = builder.roster.canon(c.worker)
    if c.absent:   # 줄에 적혔지만 실제로 안 간 기사님 — 0원으로 닫는다(운임에도 안 든다, _push_as)
        return AsLine(worker=worker, day=c.day, order_id=int(c.order_id), slot_worker=slot, amount=0,
                      confirmed=True, entry_id=c.entry_id, absent=True)
    if amount is None or not worker:
        checks = (REASON_AS_CHECK,)
    elif int(amount) < 0:
        raise ValueError("AS 금액은 0 보다 작을 수 없습니다")
    return AsLine(worker=worker, day=c.day, order_id=int(c.order_id), slot_worker=slot,
                  amount=int(amount or 0), confirmed=not checks, checks=checks, entry_id=c.entry_id)


def _push_as(builder: Any, line: AsLine) -> None:
    builder.result.as_lines.append(line)
    if line.absent and not line.checks:   # 안 간 곳은 그날 다녀온 곳이 아니다
        return
    if line.worker:
        builder.visit(builder.key(line.worker), line.day, line.order_id, frozenset(line.checks))
