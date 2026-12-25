"""packing_items.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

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
    """패킹 체크 상태 — 출고 준비 배지 · 세부 창 패킹 줄이 같이 읽는다(쿼리 0).

    Args:
        sd: 주문 ``structured_data``(읽기만).
        day_items: 그날 보이는 품목(줄에 붙은 ``shipment_visible_items``) — 주면 그날 품목 줄만 센다(공장 꼴은 도면 장 단위라 그대로).

    Returns:
        ``{checked, total, persisted, done, text}`` — ``done`` = 줄이 있고 모두 체크(사장님 2026-12-03 답 1 "패킹 체크가 다 끝나면").
        패킹을 한 번도 안 연 주문(저장 없음)은 1공장 목록이면 기본 목록 수(체크 0), 공장 꼴이면 공장 줄 수(체크 0) — 늘 ``done`` 아님.
        ``text`` = "3/6" · 공장 꼴 두 공장이면 "1공장 3/4 · 2공장 0/3"(시공 태블릿과 같은 글).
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
