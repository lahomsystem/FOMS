"""도면 없이 가는 제품의 규칙."""

from __future__ import annotations

from typing import Any

from foms.areas.drawing_base.service.confirm_drawing_gate import effective_drawing_status
from foms.services.orders.structured_item_uid import item_uid_of

__all__ = ["NO_DRAWING_KEY", "drop_no_drawing", "is_no_drawing", "keep_item_no_drawing"]

#: 품목 dict 안의 키.
NO_DRAWING_KEY = "no_drawing"
_TRUE_TEXTS = frozenset({"true", "1", "on"})


def is_no_drawing(item: Any) -> bool:
    """품목이 "도면 없음"인가. ``True`` 또는 ``"true"`` 같은 글만 참으로 본다."""
    if not isinstance(item, dict):
        return False
    value = item.get(NO_DRAWING_KEY)
    if isinstance(value, bool):
        return value
    return isinstance(value, str) and value.strip().lower() in _TRUE_TEXTS


def drop_no_drawing(items: Any) -> list[Any]:
    """품목 목록에서 "도면 없음" 품목만 뺀다(공장 카드용 — 순서 · 나머지 그대로, 설계서 2026-12-16 (B)).

    품목이 전부 "도면 없음"이면 빼지 않고 그대로 돌려준다(카드 품목 칸이 비는 것보다 낫다).
    목록이 아니면 빈 목록.
    """
    if isinstance(items, dict):
        items = [items]
    if not isinstance(items, list):
        return []
    kept = [it for it in items if not is_no_drawing(it)]
    return kept if kept else list(items)


def _set(item: dict[str, Any], on: bool) -> None:
    if on:
        item[NO_DRAWING_KEY] = True
    else:
        item.pop(NO_DRAWING_KEY, None)


def keep_item_no_drawing(old_sd: Any, new_sd: Any) -> int:
    """저장될 문서의 품목 ``no_drawing`` 을 정리하고, 도면 확정 뒤면 옛 값으로 되돌린다(제자리).

    Args:
        old_sd: 저장 전 ``structured_data``.
        new_sd: 저장될 ``structured_data`` — 품목이 제자리에서 바뀐다.

    Returns:
        도면 확정 때문에 폼 값과 다르게 되돌린 품목 수.
    """
    if not isinstance(new_sd, dict):
        return 0
    old = old_sd if isinstance(old_sd, dict) else {}
    locked = effective_drawing_status(old) == "CONFIRMED"
    old_marks = {
        uid: is_no_drawing(it)
        for it in (old.get("items") or [])
        if isinstance(it, dict) and (uid := item_uid_of(it))
    }
    reverted = 0
    for item in new_sd.get("items") or []:
        if not isinstance(item, dict):
            continue
        before = old_marks.get(item_uid_of(item) or "", False)
        if locked:
            if NO_DRAWING_KEY in item and is_no_drawing(item) != before:
                reverted += 1
            _set(item, before)
        elif NO_DRAWING_KEY in item:
            _set(item, is_no_drawing(item))
        else:
            _set(item, before)
    return reverted
