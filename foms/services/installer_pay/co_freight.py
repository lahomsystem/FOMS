"""설치 시공비 — 같이 시공한 분의 운임을 같이 고친다(2026-12-29 사장님).

"공동 시공 시 A,B 시공자가 있을 때 A 시공자에 수정 된 운임을 넣으면 B 시공자에도 수정 된 운임이 자동 들어 가게 변경
(추후 각 각 수정 가능)".

운임은 하루에 한 번 붙는 값이라 주문 번호가 없다. 그래서 같은 날 같은 주문을 시공했고 자동 운임이 같은 분을 찾는다.
넣는 일은 :mod:`co_install` 이 한다.
"""
from __future__ import annotations

from typing import Any, Iterable, Mapping, NamedTuple, Optional

from foms.services.installer_pay.names import norm_name

__all__ = ["FreightMate", "freight_group", "mark_freight_mates"]

#: 같은 길을 다녀왔는지 보는 칸. 다른 집까지 들러 자동 운임이 다른 분은 같이 고치지 않는다.
_SAME_TRIP = ("freight_auto", "far_km", "freight_region")


class FreightMate(NamedTuple):
    """운임을 같이 고칠 한 분."""

    worker: str
    auto: Optional[int]
    entry_id: Optional[int]


def _orders_of(day: Mapping[str, Any]) -> set[Any]:
    """그날 시공하러 간 주문들(재시공 · 자수를 못 읽은 품목 포함, AS 방문은 뺀다)."""
    return {row.get("order_id") for key in ("lines", "remake_lines", "pending") for row in day.get(key) or []} - {None}


def _same_trip(day: Mapping[str, Any], other: Mapping[str, Any]) -> bool:
    """두 사람이 그날 같은 길을 다녀왔는지. 자동 운임을 못 셈한 날은 간 집이 모두 같아야 한다."""
    if day.get("freight_auto") is None and day.get("sites") != other.get("sites"):
        return False
    return all(other.get(key) == day.get(key) for key in _SAME_TRIP)


def mark_freight_mates(people: list[dict[str, Any]]) -> None:
    """날마다 운임을 같이 고칠 분 ``freight_with: [{worker, override_entry_id}]`` 를 붙인다. 없으면 칸을 만들지 않는다."""
    by_day: dict[Any, list[tuple[Any, dict[str, Any], set[Any]]]] = {}
    for person in people:
        for day in person.get("days") or []:
            if orders := _orders_of(day):
                by_day.setdefault(day.get("day"), []).append((person.get("worker"), day, orders))
    for members in by_day.values():
        for _worker, day, orders in members:
            mates = [{"worker": name, "override_entry_id": other.get("freight_entry_id")}
                     for name, other, theirs in members
                     if other is not day and orders & theirs and _same_trip(day, other)]
            if mates:
                day["freight_with"] = mates


def freight_group(people: Iterable[Mapping[str, Any]], day: str, worker_key: str) -> list[FreightMate]:
    """그날 그 사람과 운임을 같이 고칠 분들. 고치는 사람이 맨 앞이고, 그날 줄이 없으면 빈 목록."""
    days = {norm_name(p.get("worker")): (p.get("worker"), d)
            for p in people for d in p.get("days") or [] if d.get("day") == day}
    if worker_key not in days:
        return []
    keys = [worker_key, *(norm_name(mate["worker"]) for mate in days[worker_key][1].get("freight_with") or [])]
    return [FreightMate(days[k][0], days[k][1].get("freight_auto"), days[k][1].get("freight_entry_id"))
            for k in keys if k in days]
