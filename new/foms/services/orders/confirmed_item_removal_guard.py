"""도면 확정 뒤 주문 폼 저장이 제품 줄을 몰래 지우지 못하게 막는다(2026-12-04 사장님 결정).

주문 6121: 생산 단계에서 영업이 주문 화면의 × 로 제품 한 줄을 지웠다. 폼 저장은 품목 배열을
통째로 받으므로 그대로 저장됐고, 그 제품 도면은 최종 도면에 남았고, 생산 · CS 알림도
가지 않았다. 확정 뒤 제품 빼기는 '확정 뒤 제품 취소'(``POST /api/orders/<id>/items/<uid>/cancel``)만
쓴다 — 거기서 취소 표시 · 도면 제외 · 알림이 한 번에 일어난다.

화면(``erp-order-shared.js`` 의 ×)은 같은 판정으로 취소 창을 연다. 여기는 자동 저장 · 옛 화면 등
다른 길로 들어온 저장을 막는 마지막 문이다. 거부는 422 — 409 는 화면이 "다른 사람이 먼저
고쳤다 → 덮어쓸까요?" 창으로 받기 때문이다.
"""
from __future__ import annotations

from typing import Any

from foms.services.orders.drawing_confirm_partial import is_item_cancelled
from foms.services.orders.revision import RevisionError
from foms.services.orders.structured_item_uid import item_uid_of

__all__ = ["ConfirmedItemRemovedError", "guard_confirmed_item_removal"]

REMOVED_MESSAGE = (
    "도면이 확정된 주문이라 제품 줄을 그냥 지울 수 없어요. "
    "제품 줄의 × 를 눌러 '제품 취소'로 처리해 주세요. 화면을 새로 고치면 지운 제품이 다시 보여요."
)


class ConfirmedItemRemovedError(RevisionError):
    """확정 뒤 폼 저장에서 살아 있던 제품이 사라졌다."""

    status_code = 422
    error_code = "ITEM_REMOVED_AFTER_CONFIRM"

    def __init__(self) -> None:
        super().__init__(REMOVED_MESSAGE)


def _alive(items: Any) -> list[dict[str, Any]]:
    return [it for it in (items or []) if isinstance(it, dict) and not is_item_cancelled(it)]


def guard_confirmed_item_removal(old_sd: Any, new_sd: Any) -> None:
    """확정된 주문에서 살아 있던 제품이 새 문서에 없으면 거부한다.

    ``ensure_item_uids`` · ``preserve_item_cancel_state`` **뒤에** 부른다(uid 와 취소 표시가 맞춰진 뒤).
    uid 로 사라진 제품을 찾고, uid 없이 들어온 입력은 위치로 uid 를 물려받아 사라짐이 숨으므로
    살아 있는 제품 수가 줄었는지도 본다. 확정 전 · 새로 추가한 줄을 지우는 것은 막지 않는다.

    Raises:
        ConfirmedItemRemovedError: 확정 뒤 제품이 줄었다.
    """
    old = old_sd if isinstance(old_sd, dict) else {}
    if old.get("drawing_status") != "CONFIRMED":
        return
    new = new_sd if isinstance(new_sd, dict) else {}
    old_alive = _alive(old.get("items"))
    if not old_alive:
        return
    new_items = [it for it in (new.get("items") or []) if isinstance(it, dict)]
    new_uids = {item_uid_of(it) for it in new_items}
    missing = [it for it in old_alive if item_uid_of(it) and item_uid_of(it) not in new_uids]
    if missing or len(_alive(new_items)) < len(old_alive):
        raise ConfirmedItemRemovedError()
