"""상차지를 화면에 보일 글과 줄로 만든다."""

from __future__ import annotations

from typing import Any, Iterable, Optional

from foms.areas.ship_assign.service.item_load import (
    _visible_refs,
    item_load_lines,
    item_load_map,
    places_of_load,
)
from foms.services.orders.drawing_factory import factory_made, has_second_factory
from foms.services.orders.schedule_row_kind import row_is_as
from foms.services.orders.stage_override import STAGE_FORWARD_RANK
from foms.services.production.factory_constants import (
    FACTORIES,
    FACTORY_2,
    factory_label,
)

_PRODUCTION_RANK = STAGE_FORWARD_RANK["PRODUCTION"]


def load_split_by_item(order: Any, sd: Any) -> Optional[dict[str, Any]]:
    """상차 줄 — ``{text, factories: [{factory, items, done}]}`` 또는 None(위 설명). ``order`` 가 None 이면 AS 거르기를 건너뛴다."""
    if not isinstance(sd, dict) or (order is not None and row_is_as(order)):
        return None
    table = item_load_map(sd)
    if not table or not (has_second_factory(sd) or any(FACTORY_2 in places_of_load(load) for load, _made in table.values())):
        return None
    workflow = sd.get('workflow') if isinstance(sd.get('workflow'), dict) else {}
    in_production = STAGE_FORWARD_RANK.get(str(workflow.get('stage') or '')) == _PRODUCTION_RANK
    factories = []
    for place in FACTORIES:
        mine = [made for load, made in table.values() if place in places_of_load(load)]  # 두 곳(12) 제품은 양쪽에 한 개씩
        if mine:
            factories.append({'factory': place, 'items': len(mine), 'done': all(factory_made(sd, m) for m in set(mine))})
    text = ' · '.join(f"{factory_label(f['factory'])} {f['items']}개" + ('(제작 중)' if in_production and not f['done'] else '')
                      for f in factories)
    return {'text': f'상차 {text}', 'factories': factories}


def day_load_lines(order: Any) -> list[dict[str, Any]]:
    """``item_load_lines`` 중 그날 보이는 우리 품목만(AS 주문은 빈 목록 · 외주 품목은 상차에서 빠진다 — 사장님 2026-12-11)."""
    if row_is_as(order):
        return []
    lines = [ln for ln in item_load_lines(order) if not ln.get('outsource')]
    visible = _visible_refs(order)
    return lines if visible is None else [ln for ln in lines if ln['ref'] in visible]


def day_places_refs(order: Any) -> tuple[list[int], list[str]]:
    """``(들르는 상차지 정렬 목록, 그날 품목 참조 목록)``."""
    lines = day_load_lines(order)
    return sorted({p for ln in lines for p in places_of_load(ln['load'])}), [ln['ref'] for ln in lines]


def day_summary(orders: Iterable[Any]) -> dict[str, int]:
    """``{"homes", "items", "one", "two", "both"}`` — 그날 품목 기준(``item_load.day_load_summary`` 와 같은 모양)."""
    homes = items = one = two = both = 0
    for order in orders or []:
        lines = day_load_lines(order)
        if not lines:
            continue
        places = {p for ln in lines for p in places_of_load(ln['load'])}
        homes += 1
        items += len(lines)  # 두 곳 제품도 한 번만 센다.
        one += 1 if 1 in places else 0
        two += 1 if 2 in places else 0
        both += 1 if len(places) == 2 else 0
    return {'homes': homes, 'items': items, 'one': one, 'two': two, 'both': both}
