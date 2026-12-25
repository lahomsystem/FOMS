"""첫 화면 줄의 제품마다 어느 공장에서 만드는지 알리는 칩 값을 만든다."""

from __future__ import annotations

from typing import Any, Iterable

from foms.areas.production_base.service.factory_constants import factory_label
from foms.areas.production_base.service.production_dashboard_display import (
    _production_product_label,
)
from foms.services.orders.drawing_confirm_partial import (
    file_item_uids,
    is_item_cancelled,
    item_ref,
)
from foms.services.orders.drawing_factory import current_factories
from foms.services.orders.item_no_drawing import is_no_drawing

#: 칩을 다는 줄 종류. 도면이나 컨펌을 기다리는 줄은 확정 도면이 없어 뺀다.
_CHIP_VIEWS = ("prod", "done")


def item_factory_chips(sd: Any, refs: set[str] | None = None) -> list[dict[str, Any]] | None:
    """제품마다 ``{name, labels}``(``labels`` 는 "1공장" 같은 글). 확정 도면이나 이름 있는 제품이 없으면 None.

    ``refs`` 가 있으면 그날 제품만 싣는다. 품목 칸 글도 그날 제품만 보이기 때문이다.
    """
    sd = sd if isinstance(sd, dict) else {}
    raw = sd.get("items") if isinstance(sd.get("items"), list) else []
    named = [(i, _production_product_label([it])) for i, it in enumerate(raw) if isinstance(it, dict) and not is_item_cancelled(it) and not is_no_drawing(it)]
    named = [(i, name) for i, name in named if name and (refs is None or item_ref(raw, i) in refs)]
    sheets = current_factories(sd)
    if not named or not sheets:
        return None
    factories = {f for _entry, f in sheets}
    by_ref: dict[str, set[int]] = {}
    if len(factories) > 1:
        for entry, factory in sheets:
            for uid in file_item_uids(sd, entry):
                by_ref.setdefault(uid, set()).add(factory)
    out = []
    for index, name in named:
        found = factories if len(factories) == 1 else by_ref.get(item_ref(raw, index), set())
        out.append({"name": name, "labels": [factory_label(f) for f in sorted(found)]})
    return out


def attach_item_factory_chips(rows: Iterable[dict[str, Any]]) -> None:
    """만들 것 · 제작 완료 행에 ``fac_items`` 를 단다. PC 에서 2공장 화면이 켜졌을 때만 부른다."""
    for row in rows:
        if row.get("home_view") not in _CHIP_VIEWS:
            continue
        chips = item_factory_chips(row.get("structured_data"))
        if chips:
            row["fac_items"] = chips
