"""시공 탭 '출고' 칸 아래 상차 줄 — 제품마다 고른 상차지(1 · 2공장)로 센다(설계서: 출고 탭 상차지 정하기, 2026-12-07).

예 "상차 1공장 3개 · 2공장 2개(제작 중)". 옛 줄(``drawing_factory.load_split``)은 도면 장 수를 만든 공장으로 셌다 — 이제 싣는 곳이 중요하다.
2공장이 한 번도 안 나오는 주문(장도 없고 고른 제품도 없음) · AS 주문 · 제품 없는 주문은 None(지금 화면 그대로). 쿼리 0(이미 든 주문 JSON).
"(제작 중)" 은 생산 단계에서, 그 상차지로 가는 제품 중 하나라도 만든 공장이 아직 제작 완료가 아닐 때(``drawing_factory.factory_made``).
"""
from __future__ import annotations

from typing import Any, Optional

from foms.services.orders.drawing_factory import factory_made, has_second_factory
from foms.services.orders.schedule_row_kind import row_is_as
from foms.services.orders.stage_override import STAGE_FORWARD_RANK
from foms.services.production.factory_constants import FACTORIES, FACTORY_2, factory_label
from foms.services.shipment.item_load import item_load_map, places_of_load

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
