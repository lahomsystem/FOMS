"""출고 패킹 줄 수 · 체크 수 — 순수 함수(쿼리 0). 설계서 2026-12-03-mobile-shipment-my-schedule §3.

패킹 API(``foms/api/shipment/packing.py``)가 패킹을 한 번도 안 연 주문에 보여 주는 기본 목록(품목마다 "본체 패널 · 도어 · 철물"
3줄)을 여기로 옮겼다 — 출고 준비 상태(``foms.services.shipment.readiness``)가 세부 창 "패킹 0/6" 을 같은 목록으로 세고, 서비스가
API 를 부르지 않게. API 는 이 함수를 그대로 부른다(저장 안 함 · 지금 응답 그대로).

공장 꼴(2공장 장이 섞인 주문)은 ``packing_factory`` 의 줄 · 묶음을 그대로 쓴다.
"""

from __future__ import annotations

import re
from typing import Any, Optional

from foms.services.erp_shipment_settings import current_separate_map
from foms.services.orders.drawing_confirm_partial import is_item_cancelled, item_ref
from foms.services.shipment.item_workers import outsource_refs
from foms.services.shipment.packing_factory import factory_groups, is_factory_layout, packing_glance, stored_packing

#: 파생 기본 항목: (key 접미사, 라벨 접미사) — 패킹 API 의 지금 목록 그대로.
PACKING_PART_SUFFIXES: tuple[tuple[str, str], ...] = (
    ("body", "본체 패널"),
    ("door", "도어"),
    ("hardware", "철물"),
)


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


_ITEM_KEY = re.compile(r"^item(\d+)_")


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


def packing_state(sd: Any, day_items: Optional[list] = None) -> dict[str, Any]:
    """패킹 체크 상태 — 출고 준비 배지 · 세부 창 패킹 줄이 같이 읽는다(쿼리 0).

    Args:
        sd: 주문 ``structured_data``(읽기만).
        day_items: 그날 보이는 품목(줄에 붙은 ``shipment_visible_items``) — 주면 그날 품목 줄만 센다(공장 꼴은 도면 장 단위라 그대로).

    Returns:
        ``{checked, total, persisted, done, text}`` — ``done`` = 줄이 있고 모두 체크(사장님 2026-12-03 답 1 "패킹 체크가 다 끝나면").
        패킹을 한 번도 안 연 주문(저장 없음)은 1공장 목록이면 기본 목록 수(체크 0), 공장 꼴이면 공장 줄 수(체크 0) — 늘 ``done`` 아님.
        ``text`` = "3/6" · 공장 꼴 두 공장이면 "1공장 3/4 · 2공장 0/3"(지금 폰 카드 · 시공 태블릿과 같은 글).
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


__all__ = ["PACKING_PART_SUFFIXES", "day_rows", "derive_packing_items", "packing_state"]
