"""packing_items.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

from typing import Any, Optional

from foms.areas.packing.schemas.packing_items import PACKING_PART_SUFFIXES, _ITEM_KEY
from foms.services.erp_shipment_settings import current_separate_map
from foms.services.orders.drawing_confirm_partial import is_item_cancelled, item_ref
from foms.services.shipment.item_workers import outsource_refs


def derive_packing_items(sd: Any) -> list[dict[str, Any]]:
    """``sd['items']`` 에서 기본 패킹 항목을 만든다(품목마다 3줄, 취소 품목 · 외주 품목은 뺌). 저장하지 않는다.

    외주 품목 = 시공자가 모두 '외주 시공' 이름인 품목 — 우리 공장에서 만들지 않아 우리가 싸지 않는다(사장님 2026-12-11 '따로 표시').
    이 요청의 별도 시공 상자로 가른다(요청 밖이면 빼지 않는다). 줄 열쇠는 품목 자리(``item<자리>_``) 그대로라 빼도 다른 줄 열쇠가 안 밀린다.

    Args:
        sd: 주문 ``structured_data``(읽기만).

    Returns:
        ``[{key, label, qty, checked, at, by_name, issue}]`` — items 가 없으면 빈 목록.
    """
    items = sd.get("items") if isinstance(sd, dict) else None
    derived: list[dict[str, Any]] = []
    if not isinstance(items, list):
        return derived
    sep_map = current_separate_map()
    skip = outsource_refs(sd, sep_map) if sep_map else frozenset()
    for idx, item in enumerate(items):
        if not isinstance(item, dict) or is_item_cancelled(item):  # 취소 품목은 포장 대상 아님
            continue
        if skip and item_ref(items, idx) in skip:  # 외주 품목은 우리가 싸지 않는다
            continue
        name = (item.get("product_name") or item.get("name") or "").strip() or f"제품 {idx + 1}"
        for suffix_key, suffix_label in PACKING_PART_SUFFIXES:
            derived.append({"key": f"item{idx}_{suffix_key}", "label": f"{name} {suffix_label}", "qty": 1,
                            "checked": False, "at": None, "by_name": None, "issue": None})
    return derived


def day_rows(sd: Any, rows: list[dict[str, Any]], day_items: Optional[list]) -> list[dict[str, Any]]:
    """그날 품목 줄만(시공일이 나뉜 주문 — 사장님 2026-12-11 '패킹 개수도 그날 것만').

    ``day_items`` = 그날 보이는 품목(``visible_items_for_dates`` 결과, ``sd['items']`` 와 같은 사전 객체). 없거나 모든 품목이면 그대로.
    품목 자리 열쇠(``item<자리>_``)가 아닌 줄(손으로 더한 줄)은 날을 모르니 늘 센다.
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
