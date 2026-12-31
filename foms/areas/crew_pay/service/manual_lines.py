"""직접 넣은 줄을 셈에 더한다."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Iterable, Iterator, Mapping

from foms.areas.crew_pay.schemas.worker_key import norm_name
from models import Order

__all__ = ["KIND_MANUAL", "ManualLine", "add_day_manuals", "attach_manuals", "day_manuals", "fixed_money",
           "manual_money", "manual_units"]
KIND_MANUAL = "MANUAL"


@dataclass(frozen=True)
class ManualLine:
    """직접 넣은 줄 하나. ``work`` 시공비 · ``freight`` 운임(원), ``units`` 는 적어 둔 자수."""

    entry_id: int
    worker: str
    worker_key: str
    day: str
    order_id: int
    item_name: str
    units: float
    work: int
    freight: int


def attach_manuals(lines: Any, entries: Iterable[Any], canon: Callable[[str], str]) -> None:
    """살아 있는 입력 행에서 직접 넣은 줄을 골라 줄 결과(:class:`~line_types.LinesResult`)에 싣는다.

    그날 다른 줄이 없어도 하루 묶음이 생기도록 ``visits`` 에 빈 칸을 둔다(현장이 없으니 자동 운임은 생기지 않는다).
    """
    for e in entries:
        if e.kind != KIND_MANUAL:
            continue
        snap = e.snapshot if isinstance(e.snapshot, Mapping) else {}
        worker = canon(e.worker_name or e.worker_key or "")
        line = ManualLine(entry_id=int(e.id), worker=worker, worker_key=norm_name(worker),
                          day=e.work_date.isoformat(), order_id=int(e.order_id),
                          item_name=str(snap.get("item_name") or ""), units=float(snap.get("units") or 0),
                          work=int(e.amount or 0), freight=int(snap.get("freight") or 0))
        lines.manual_lines.append(line)
        lines.names.setdefault(line.worker_key, worker)
        lines.visits.setdefault((line.worker_key, line.day), {})


def fixed_money(lines: Any) -> Iterator[tuple[str, int, int]]:
    """단가로 셈하지 않는 줄의 ``(기사님, 시공비, 운임)`` — 재시공 재방문(정한 금액만) · 직접 넣은 줄 · 지사 몫."""
    for r in lines.remake_lines:   # 재시공 운임은 하루 운임에서 이미 셈
        yield r.worker, int(r.amount) if r.decided else 0, 0
    for m in lines.manual_lines:
        yield m.worker, m.work, m.freight
    for name, amount in lines.branch_money:
        yield name, amount, 0


def add_day_manuals(db: Any, people: list[dict[str, Any]], lines: Any, info: Mapping[int, Mapping[str, Any]],
                    order_info: Callable[[Any], Mapping[str, str]]) -> None:
    """사람 사전의 하루마다 ``manuals`` 를 붙인다. 고객 칸은 ``info`` 를 쓰고, 그 달 주문이 아닌 것만 한 번 더 읽는다."""
    if not lines.manual_lines:
        return
    missing = {m.order_id for m in lines.manual_lines} - set(info)
    extra = {o.id: order_info(o) for o in db.query(Order).filter(Order.id.in_(sorted(missing))).all()} if missing else {}
    by_day: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for m in lines.manual_lines:
        who = info.get(m.order_id) or extra.get(m.order_id) or {}
        by_day.setdefault((m.worker_key, m.day), []).append({
            "id": m.entry_id, "order_id": m.order_id, "customer_name": who.get("customer_name", ""),
            "address": who.get("address", ""), "item_name": m.item_name, "units": m.units, "work": m.work,
            "freight": m.freight, "total": m.work + m.freight})
    for p in people:
        for d in p["days"]:
            if rows := by_day.get((p["worker_key"], d["day"])):
                d["manuals"] = rows


def day_manuals(day: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    """하루 사전의 직접 넣은 줄들(없으면 빈 목록)."""
    return [m for m in day.get("manuals") or [] if isinstance(m, Mapping)]


def manual_money(day: Mapping[str, Any]) -> int:
    """그날 직접 넣은 줄의 시공비 + 운임."""
    return sum(int(m.get("work") or 0) + int(m.get("freight") or 0) for m in day_manuals(day))


def manual_units(day: Mapping[str, Any]) -> float:
    """그날 직접 넣은 줄에 적어 둔 자수 합."""
    return round(sum(float(m.get("units") or 0) for m in day_manuals(day)), 2)
