"""입력 창 도면 목록에 보일 설명 글을 만든다. 도면만 봐서는 어느 품목인지 알 수 없어서 품목 이름과 폭을 붙인다."""

from __future__ import annotations

from typing import Any

from foms.areas.production_base.service.production_dashboard_display import (
    _production_product_label,
    _spec_rows_whd,
    _whd_text,
)
from foms.services.orders.drawing_confirm_partial import file_item_uids, item_ref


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
