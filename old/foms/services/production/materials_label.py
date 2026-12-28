"""입력 창 왼쪽 도면 목록의 설명 — 그 도면의 제품과 폭(예: ``슬라이딩 붙박이장 W1800``). 시안 탭 ① ``.ds``.

쿼리 0 — ``order_sheets`` 가 이미 읽은 주문의 ``structured_data`` 만 본다. 정하는 순서:

1. 도면이 묶인 품목(``file_item_uids`` — 전달본 ``item_uids`` 또는 마법사 시트 ``product_index``)이 있으면 그 첫 품목의 제품 이름 + 폭.
2. 묶인 품목이 없으면 주문의 제품 요약(품목이 하나면 그 품목의 이름 + 폭, 여럿이면 이름만 쉼표로).
3. 그것도 없으면 None — 화면이 파일 이름을 쓴다.
"""

from __future__ import annotations

from typing import Any

from foms.services.orders.drawing_confirm_partial import file_item_uids, item_ref
from foms.services.production_dashboard_display import _production_product_label, _spec_rows_whd, _whd_text


def _width(item: dict[str, Any]) -> str:
    """품목의 폭 글('W1800') — 가로 칸이 없으면 빈 글."""
    whd = _whd_text(item) or _spec_rows_whd(item)
    for part in whd.split(" / ")[0].split(" × "):
        if part.startswith("W"):
            return part
    return ""


def _one(item: dict[str, Any]) -> str:
    name = _production_product_label([item])
    return " ".join(t for t in (name, _width(item)) if t)


def sheet_labels(sd: Any, entries: list[dict[str, Any]]) -> list[str | None]:
    """도면 항목마다 설명 글(없으면 None). ``entries`` 와 같은 순서 · 같은 길이."""
    data = sd if isinstance(sd, dict) else {}
    raw = data.get("items") if isinstance(data.get("items"), list) else []
    by_ref = {item_ref(raw, i): it for i, it in enumerate(raw) if isinstance(it, dict)}
    whole = ""
    items = [it for it in raw if isinstance(it, dict)]
    if len(items) == 1:
        whole = _one(items[0])
    elif items:
        whole = _production_product_label(items)
    out: list[str | None] = []
    for entry in entries:
        linked = next((by_ref[u] for u in file_item_uids(data, entry) if u in by_ref), None)
        out.append((_one(linked) if linked else whole) or None)
    return out
