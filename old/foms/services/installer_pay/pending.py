"""자수를 못 읽어 줄이 안 생긴 품목('자수 0') — 내역 창에 '자수를 못 읽음' 줄로 보이게 하는 자료.

돈 셈(합계 · 자수 합 · 5자 최소 · 운임)과 확인 필요 건수에는 들어가지 않는다. 보이기만 한다.
"""
from __future__ import annotations

from typing import Any, Callable, Iterable, Mapping

from foms.services.installer_pay.line_types import ItemIn, PendingItem
from foms.services.installer_pay.names import norm_name


def pending_of(ours: Iterable[str], key_fn: Callable[[str], str], used_overrides: set, day: str, order_id: int,
               item: ItemIn) -> list[PendingItem]:
    """그 품목의 시공자 가운데 자수를 아직 안 넣어(줄이 안 생긴) 분마다 하나씩."""
    return [PendingItem(key_fn(n), day, order_id, item.ref, item.name)
            for n in ours if (day, norm_name(n), order_id, item.ref) not in used_overrides]


def pending_by_day(items: Iterable[PendingItem]) -> dict[tuple[str, str], list[PendingItem]]:
    """(기사 열쇠, 날) → 그날 못 읽은 품목들(같은 품목은 한 번만)."""
    out: dict[tuple[str, str], list[PendingItem]] = {}
    for p in items:
        slot = out.setdefault((p.worker_key, p.day), [])
        if not any(q.order_id == p.order_id and q.item_ref == p.item_ref for q in slot):
            slot.append(p)
    return out


def pending_dicts(items: Iterable[PendingItem], info: Mapping[int, Mapping[str, Any]],
                  no_customer: Mapping[str, Any]) -> list[dict[str, Any]]:
    """화면에 보낼 모양. 고객 이름 · 주소는 줄과 같은 방식으로 붙인다."""
    return [{"order_id": p.order_id, "item_ref": p.item_ref, "item_name": p.item_name,
             **info.get(p.order_id, no_customer)} for p in items]
