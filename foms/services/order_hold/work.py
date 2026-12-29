"""생산 · 출고 · 시공 화면에 보일 보류. 일을 막지 않고 알려만 준다. 이미 읽은 주문만 쓰고 조회하지 않는다."""

from __future__ import annotations

from typing import Any, Optional

from foms.core.order_doc import read_doc
from foms.services.drawing_confirm_cleanup import resolve_final_drawing_files
from foms.services.order_hold.access import enabled
from foms.services.order_hold.shown import hold_words
from foms.services.order_hold.scope import held_uids, with_badge
from foms.services.orders.drawing_confirm_partial import file_item_uids


def work_hold(sd: dict[str, Any], status: Any) -> Optional[dict[str, Any]]:
    """주문 하나에 보일 보류. 스위치가 꺼져 있거나 보류하지 않았으면 None 이다.

    ``label`` 은 주문 이름 옆에 붙일 표다. 일부만 보류했으면 "신발장 보류 중"처럼 제품 이름을 적는다.
    ``key`` 는 보류가 바뀌었는지 열려 있는 화면이 견주는 글이다.
    """
    words = hold_words(with_badge(sd, status), status) if enabled() else None
    if words is None:
        return None
    held = held_uids(sd)
    label = f"{words['only']} 보류 중" if held else words["tag"]
    return {**words, "label": label, "is_whole": not held, "held": held, "key": f"{label}/{words['why']}"}


def hold_of(order: Any) -> Optional[dict[str, Any]]:
    """주문을 그대로 그리는 출고 화면의 줄과 창에 보일 보류."""
    return work_hold(read_doc(order.structured_data), order.status) if enabled() else None


def hold_to_watch(sd: dict[str, Any], status: Any) -> dict[str, str]:
    """열려 있는 공장 화면이 받아 갈 보류 글. 보류하지 않았으면 빈 글이고, 스위치가 꺼져 있으면 아무것도 싣지 않는다."""
    if not enabled():
        return {}
    hold = work_hold(sd, status)
    return {"hold": hold["key"] if hold else ""}


def drawing_hold(hold: Optional[dict[str, Any]], sd: dict[str, Any], entry: dict[str, Any]) -> Optional[dict[str, Any]]:
    """도면 한 장에 보일 보류. 멈춘 제품의 도면이면 '보류'이고, 계속 만드는 제품의 도면이면 None 이다.

    어느 제품의 도면인지 모르면 짐작하지 않고 주문의 표("신발장 보류 중")를 그대로 보인다.
    """
    if hold is None or hold["is_whole"]:
        return hold
    linked = file_item_uids(sd, entry)
    if not linked:
        return hold
    return {**hold, "label": "보류"} if set(linked) & set(hold["held"]) else None


def mark_drawings(rows: list[dict[str, Any]], hold: Optional[dict[str, Any]], sd: dict[str, Any]) -> None:
    """일부만 보류한 주문에서 멈춘 제품의 도면 줄에 까닭(``hold``)을 적는다.

    어느 제품의 도면인지 모르는 줄은 그대로 둔다. 전체 보류와 그런 도면은 주문 머리의 표로 알린다.
    """
    if hold is None or hold["is_whole"]:
        return
    entries = {entry["key"]: entry for entry in resolve_final_drawing_files(sd)}
    for row in rows:
        linked = file_item_uids(sd, entries[row["key"]]) if row.get("key") in entries else []
        if set(linked) & set(hold["held"]):
            row["hold"] = hold["why"]
