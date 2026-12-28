"""어느 공장에서 싣는지. 제품마다 고른 상차지를 도면 장에 맞춘다."""

from __future__ import annotations

import datetime
from typing import Any, Iterable, Optional

from foms.areas.production_base.service.factory_constants import FACTORIES, FACTORY_2
from foms.services.orders.drawing_confirm_partial import file_item_uids
from foms.services.orders.drawing_factory import factory_done_entry, factory_made
from foms.services.shipment.item_load import item_load_map


def moved_loads(sd: Any) -> dict[str, int]:
    """만든 공장과 다른 곳에서 싣기로 한 제품만 `{품목: 상차지}`. 두 곳에서 나눠 싣는 제품은 넣지 않는다."""
    return {ref: load for ref, (load, made) in item_load_map(sd).items() if load != made and load in FACTORIES}


def second_load_chosen(sd: Any) -> bool:
    """만든 공장이 아닌 2공장에서 싣기로 한 제품이 있는지."""
    return FACTORY_2 in moved_loads(sd).values()


def sheet_load_factory(sd: Any, entry: dict[str, Any], own: int, loads: dict[str, tuple[int, int]],
                       moved: dict[str, int]) -> int:
    """도면 한 장을 싣는 공장. `own` 은 그 장을 만든 공장이다.

    장에 든 제품의 상차지 가운데 가장 많은 곳을 고른다. 수가 같으면 만든 공장이 먼저다.
    """
    if not moved:
        return own
    refs = [ref for ref in file_item_uids(sd, entry) if ref in loads]
    if not any(ref in moved for ref in refs):
        return own
    counts: dict[int, int] = {}
    for ref in refs:
        place = loads[ref][0] if ref in moved or loads[ref][0] == loads[ref][1] else loads[ref][1]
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
    """묶음의 제작이 끝났는지와, 가장 늦은 제작 완료 시각.

    묶음에 든 장을 만든 공장이 모두 끝나야 한다. 장이 없으면 그 공장만 본다. 시각은 상차 완료 뒤에 제작 완료를
    취소했다가 다시 했는지 가릴 때 쓴다.
    """
    made = sorted(set(made_factories)) or [factory]
    stamps = [(_at(e.get("at")), e.get("at")) for e in (factory_done_entry(sd, f) or {} for f in made)]
    stamps = [s for s in stamps if s[0] is not None]
    latest = max(stamps, key=lambda s: s[0])[1] if stamps else None
    return all(factory_made(sd, f) for f in made), latest
