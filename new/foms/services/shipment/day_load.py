"""그 줄(그 날짜)에 보이는 품목만으로 센 상차지 — 주문 줄 단추 · 줄 칩 · 하루치 요약이 같이 쓴다.

시공일이 나뉜 주문(별도 시공 · 날마다 다른 품목)에서 "전부 여기서" 가 다른 날 제품까지 바꾸지 않게,
줄에 붙은 ``shipment_visible_items``(``visible_items_for_dates`` 결과)에 든 품목만 본다. 쿼리 0(이미 읽은 order 만).
붙은 것이 없으면(시공일이 하나인 보통 주문 · 줄 아닌 곳) 주문 전체 — 지금과 같다.
"""
from __future__ import annotations

from typing import Any, Iterable

from foms.services.shipment.item_load import _visible_refs, item_load_lines, places_of_load
from foms.services.orders.schedule_row_kind import row_is_as


def day_load_lines(order: Any) -> list[dict[str, Any]]:
    """``item_load_lines`` 중 그날 보이는 우리 품목만(AS 주문은 빈 목록 · 외주 품목은 상차에서 빠진다 — 사장님 2026-12-11)."""
    if row_is_as(order):
        return []
    lines = [ln for ln in item_load_lines(order) if not ln.get('outsource')]
    visible = _visible_refs(order)
    return lines if visible is None else [ln for ln in lines if ln['ref'] in visible]


def day_places_refs(order: Any) -> tuple[list[int], list[str]]:
    """``(들르는 상차지 정렬 목록, 그날 품목 참조 목록)``."""
    lines = day_load_lines(order)
    return sorted({p for ln in lines for p in places_of_load(ln['load'])}), [ln['ref'] for ln in lines]


def day_summary(orders: Iterable[Any]) -> dict[str, int]:
    """``{"homes", "items", "one", "two", "both"}`` — 그날 품목 기준(``item_load.day_load_summary`` 와 같은 모양)."""
    homes = items = one = two = both = 0
    for order in orders or []:
        lines = day_load_lines(order)
        if not lines:
            continue
        places = {p for ln in lines for p in places_of_load(ln['load'])}
        homes += 1
        items += len(lines)  # 두 곳 제품도 한 번만 센다.
        one += 1 if 1 in places else 0
        two += 1 if 2 in places else 0
        both += 1 if len(places) == 2 else 0
    return {'homes': homes, 'items': items, 'one': one, 'two': two, 'both': both}
