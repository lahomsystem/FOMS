"""보류 창에서 고른 제품을 주문의 제품과 맞춘다."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Optional

from foms.services.order_hold.schemas import HoldInputError
from foms.services.order_hold.scope import SOME, held_uids, hold_scope
from foms.services.orders.item_construction_done import ItemLine, item_lines
from foms.services.orders.structured_item_uid import ensure_item_uids


def held_lines(sd: dict[str, Any], status: Any) -> list[ItemLine]:
    """지금 멈춘 제품. 주문 전체를 보류했으면 취소하지 않은 제품 모두다."""
    scope, held = hold_scope(sd, status), held_uids(sd)
    return [line for line in item_lines(sd) if scope != SOME or line.uid in held]


def names_of(lines: Sequence[ItemLine]) -> list[str]:
    """제품 이름."""
    return [line.name for line in lines]


def pick_lines(lines: Sequence[ItemLine], refs: Optional[Sequence[str]]) -> list[ItemLine]:
    """``refs`` 로 고른 제품. None 이면 모두다.

    Raises:
        HoldInputError: 고를 수 없는 제품이 섞여 있다.
    """
    if refs is None:
        return list(lines)
    picked = [line for line in lines if line.ref in refs]
    if len(picked) != len(set(refs)):
        raise HoldInputError("고를 수 없는 제품이 있습니다. 화면을 새로 고쳐 주세요.")
    return picked


def set_held_lines(doc: dict[str, Any], hold: dict[str, Any], lines: Sequence[ItemLine]) -> None:
    """``hold`` 에 멈출 제품을 적는다. 모두 멈추면 주문 전체 보류이므로 적지 않는다. uid 가 없는 옛 제품에는 새로 단다."""
    hold.pop("items", None)
    if len(lines) == len(item_lines(doc)):
        return
    ensure_item_uids(doc, doc)
    hold["items"] = [doc["items"][line.index]["uid"] for line in lines]
