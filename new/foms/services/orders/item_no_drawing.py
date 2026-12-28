"""품목 "도면 없음" 표시 — ``structured_data['items'][].no_drawing`` (설계서 2026-12-16-blank-drawing-sheets (B)).

운임추가 · 철거비 · 외부 시공처럼 도면이 필요 없는 품목을 영업이 주문 입력에서 체크한다.
값은 ``True`` 일 때만 싣고, 아니면 키를 지운다(``False`` 와 "없음"을 같은 뜻으로 둔다).

규칙(사장님 12-16 "확정 뒤에는 잠그기"):
- 도면이 확정된 주문(:func:`~foms.services.orders.confirm_drawing_gate.effective_drawing_status` 가
  ``CONFIRMED``)이면 폼이 무엇을 보내든 품목마다 옛 값을 그대로 지킨다. 확정 뒤 새로 넣은 품목은 표시가 없다.
- 확정 전이면 폼이 보낸 값을 따른다. 키를 아예 안 보낸 품목(이 칸을 모르는 입력 경로 — 태블릿 실측 폼 ·
  도면 마법사 등)은 옛 값을 지킨다.

품목 짝짓기는 ``uid`` 로 한다 — :func:`~foms.services.orders.structured_item_uid.ensure_item_uids`
**뒤에** 불러야 한다(위치로 짝지으면 품목 하나를 끼울 때 표시가 옆 품목으로 옮겨 간다).
"""
from __future__ import annotations

from typing import Any

from foms.services.orders.confirm_drawing_gate import effective_drawing_status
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
