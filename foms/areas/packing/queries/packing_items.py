"""1공장뿐인 주문의 패킹 줄. 품목마다 본체 · 도어 · 철물 세 줄이다."""

from __future__ import annotations

from typing import Any, Optional

from foms.areas.packing.schemas.packing_items import _ITEM_KEY, PACKING_PART_SUFFIXES
from foms.services.erp_shipment_settings import current_separate_map
from foms.services.orders.drawing_confirm_partial import is_item_cancelled, item_ref
from foms.services.shipment.item_workers import outsource_refs


def derive_packing_items(sd: Any) -> list[dict[str, Any]]:
    """품목에서 기본 줄을 만든다. 저장하지 않는다.

    취소한 품목과 외주 품목은 뺀다. 외주는 우리 공장에서 만들지 않아 우리가 싸지 않는다. 외주인지는 이 요청이
    읽어 둔 별도 시공 설정으로 가리므로 요청 밖에서는 빼지 않는다. 줄 열쇠는 품목 자리를 따르므로 빼도 밀리지 않는다.
    """
    items = sd.get("items") if isinstance(sd, dict) else None
    derived: list[dict[str, Any]] = []
    if not isinstance(items, list):
        return derived
    sep_map = current_separate_map()
    skip = outsource_refs(sd, sep_map) if sep_map else frozenset()
    for idx, item in enumerate(items):
        if not isinstance(item, dict) or is_item_cancelled(item):
            continue
        if skip and item_ref(items, idx) in skip:
            continue
        name = (item.get("product_name") or item.get("name") or "").strip() or f"제품 {idx + 1}"
        for suffix_key, suffix_label in PACKING_PART_SUFFIXES:
            derived.append({"key": f"item{idx}_{suffix_key}", "label": f"{name} {suffix_label}", "qty": 1,
                            "checked": False, "at": None, "by_name": None, "issue": None})
    return derived


def day_rows(sd: Any, rows: list[dict[str, Any]], day_items: Optional[list]) -> list[dict[str, Any]]:
    """그날 시공하는 품목의 줄만 남긴다. 시공일이 나뉜 주문에서 쓴다.

    `day_items` 는 `sd["items"]` 안의 바로 그 사전들이어야 한다. 없거나 모든 품목이면 줄을 그대로 돌려준다.
    손으로 더한 줄은 어느 날 것인지 모르므로 늘 남긴다.
    """
    items = sd.get("items") if isinstance(sd, dict) else None
    if not isinstance(day_items, list) or not isinstance(items, list):
        return rows
    ids = {id(it) for it in day_items}
    keep = {i for i, it in enumerate(items) if id(it) in ids}
    if not keep or all(i in keep for i, it in enumerate(items) if isinstance(it, dict) and not is_item_cancelled(it)):
        return rows
    out = []
    for r in rows:
        m = _ITEM_KEY.match(str(r.get("key") or ""))
        if m is None or int(m.group(1)) in keep:
            out.append(r)
    return out
