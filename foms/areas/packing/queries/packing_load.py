"""packing_load.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

import datetime
from typing import Any, Iterable, Optional

from foms.areas.production_base.service.factory_constants import FACTORIES, FACTORY_2
from foms.services.orders.drawing_confirm_partial import file_item_uids
from foms.services.orders.drawing_factory import factory_done_entry, factory_made
from foms.services.shipment.item_load import item_load_map


def moved_loads(sd: Any) -> dict[str, int]:
    """상차지가 만든 공장과 다른 제품만 ``{품목 참조: 상차지}`` — 고른 것이 없으면 빈 사전.

    두 곳에서 나눠 싣는 제품(12)은 옮긴 것이 아니다(사장님 결정 12-08) — 도면 줄은 만든 공장 묶음에 그대로 둔다.
    """
    return {ref: load for ref, (load, made) in item_load_map(sd).items() if load != made and load in FACTORIES}


def second_load_chosen(sd: Any) -> bool:
    """어느 제품이든 2공장 상차를 골랐는가(2공장 장이 없어도 포장이 공장 꼴이 된다)."""
    return FACTORY_2 in moved_loads(sd).values()


def sheet_load_factory(sd: Any, entry: dict[str, Any], own: int, loads: dict[str, tuple[int, int]],
                       moved: dict[str, int]) -> int:
    """도면 장 하나가 드는 공장 묶음 — ``own`` 은 장의 공장(만든 공장), ``loads`` = ``item_load_map``, ``moved`` = :func:`moved_loads`."""
    if not moved:
        return own
    refs = [ref for ref in file_item_uids(sd, entry) if ref in loads]
    if not any(ref in moved for ref in refs):
        return own
    counts: dict[int, int] = {}
    for ref in refs:
        place = loads[ref][0] if ref in moved or loads[ref][0] == loads[ref][1] else loads[ref][1]  # 두 곳(12)은 만든 공장으로 센다
        counts[place] = counts.get(place, 0) + 1
    best = max(counts.values())
    top = sorted(f for f, n in counts.items() if n == best)
    return top[0] if len(top) == 1 else (own if own in top else top[0])


def _at(raw: Any) -> Optional[datetime.datetime]:
    try:
        at = datetime.datetime.fromisoformat(str(raw))
    except (TypeError, ValueError):
        return None
    return at if at.tzinfo else at.replace(tzinfo=datetime.timezone.utc)


def group_made(sd: Any, factory: int, made_factories: Iterable[int]) -> tuple[bool, Any]:
    """묶음이 제작 완료인가 — 묶음에 든 장을 **만든** 공장이 모두 제작 완료여야 한다(장이 없는 묶음은 그 공장 자신).

    Returns:
        ``(제작 완료, 완료 표지 시각 중 가장 늦은 것)`` — 시각은 상차 완료 뒤 제작 완료를 취소했다 다시 한 것을 가리는 데 쓴다.
    """
    made = sorted(set(made_factories)) or [factory]
    stamps = [(_at(e.get("at")), e.get("at")) for e in (factory_done_entry(sd, f) or {} for f in made)]
    stamps = [s for s in stamps if s[0] is not None]
    latest = max(stamps, key=lambda s: s[0])[1] if stamps else None
    return all(factory_made(sd, f) for f in made), latest
