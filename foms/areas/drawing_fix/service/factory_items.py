"""공장별 제품 묶음의 규칙."""

from __future__ import annotations

from typing import Any

from foms.areas.drawing_base.service.confirm_partial import file_item_uids
from foms.areas.drawing_base.service.factory import current_factories, factory_table
from foms.services.production.factory_constants import FACTORY_2


def factory_by_item(sd: Any) -> dict[str, dict[int, int]]:
    """제품마다 묶인 도면의 공장 — ``{품목 참조: {공장: 장수}}``. 쿼리 0(이미 든 주문 JSON).

    출고 화면 제품 줄 칩(시안 2)의 재료. 품목 참조는 ``item_ref`` 값(uid 또는 ``idx:<자리>``), 도면이 어느 제품에
    묶였는지는 ``file_item_uids``(명시 ``item_uids`` 우선, 없으면 마법사 시트의 ``product_index``)가 정한다. 도면이 안 묶인
    제품은 키가 없다(칩 없음). 2공장 장이 하나도 없는 주문은 ``{}`` — 1공장뿐인 화면은 지금 그대로.
    """
    if not isinstance(sd, dict):
        return {}
    sheets, files = factory_table(sd)
    if not sheets and not files:
        return {}
    current = current_factories(sd)
    if not any(factory == FACTORY_2 for _entry, factory in current):
        return {}
    out: dict[str, dict[int, int]] = {}
    for entry, factory in current:
        for ref in file_item_uids(sd, entry):
            counts = out.setdefault(ref, {})
            counts[factory] = counts.get(factory, 0) + 1
    return out


def factory_tag(sd: Any) -> str:
    """주문 하나의 공장 꼬리표 — 2공장 장이 없으면 ``""``, 장이 모두 2공장이면 ``"only2"``, 두 공장이 섞이면 ``"mixed"``.

    협력사 희망 시공일 판 이름표용(쿼리 0).
    """
    if not isinstance(sd, dict):
        return ""
    sheets, files = factory_table(sd)
    if not sheets and not files:
        return ""
    found = {factory for _entry, factory in current_factories(sd)}
    if FACTORY_2 not in found:
        return ""
    return "mixed" if len(found) > 1 else "only2"
