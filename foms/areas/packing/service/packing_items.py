"""주문 하나의 패킹이 얼마나 됐는지."""

from __future__ import annotations

from typing import Any, Optional

from foms.areas.packing.queries.packing_factory import (
    factory_groups,
    is_factory_layout,
    stored_packing,
)
from foms.areas.packing.queries.packing_items import day_rows, derive_packing_items
from foms.areas.packing.service.packing_factory import packing_glance


def packing_state(sd: Any, day_items: Optional[list] = None) -> dict[str, Any]:
    """출고 준비 배지와 세부 창이 함께 읽는 패킹 숫자. 쿼리는 하지 않는다.

    `{checked, total, persisted, done, text}` 를 돌려준다. `day_items` 를 주면 그날 품목의 줄만 센다. 공장마다
    나눈 주문은 도면 장마다 한 줄이라 줄이지 않는다. 패킹을 저장한 적이 없으면 `done` 은 늘 False 다.
    """
    persisted = stored_packing(sd) is not None
    if is_factory_layout(sd):
        groups = factory_groups(sd)
        checked = sum(g["checked"] for g in groups)
        total = sum(g["total"] for g in groups)
        glance = packing_glance(sd) or {}
        text = str(glance.get("text") or f"{checked}/{total}")
    else:
        packing = stored_packing(sd)
        rows = [r for r in packing["items"] if isinstance(r, dict)] if packing else derive_packing_items(sd)
        rows = day_rows(sd, rows, day_items)
        checked = sum(1 for r in rows if r.get("checked"))
        total = len(rows)
        text = f"{checked}/{total}"
    return {"checked": checked, "total": total, "persisted": persisted,
            "done": persisted and total > 0 and checked == total, "text": text}
