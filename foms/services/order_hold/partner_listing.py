"""협력사 주문 목록의 보류. 목록이 이미 하는 조회에 칸만 더 읽는다. 스위치가 꺼져 있으면 아무것도 더하지 않는다."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Optional

from sqlalchemy import case

from foms.services.order_hold.access import enabled, is_owned_by_partner
from foms.services.order_hold.items import names_of
from foms.services.order_hold.listing_queries import saved_text
from foms.services.order_hold.reasons import PARTNER_REASONS
from foms.services.order_hold.scope import read_hold_doc
from foms.services.order_hold.shown import hold_words
from foms.services.orders.item_construction_done import item_lines
from models import Order

#: '보류만' 볼 때의 차례. 다시 확인할 날이 이른 것부터.
CHECK_SORT = "check"


def hold_columns() -> tuple[Any, ...]:
    """목록 조회에 더할 칸. 제품은 일부 제품만 보류한 주문에서만 읽는다."""
    if not enabled():
        return ()
    items = case((saved_text("items").not_in(("", "[]")), Order.structured_data["items"]))
    return Order.status.label("status"), Order.structured_data[("workflow", "hold")].label("hold"), items.label("hold_items")


def partner_hold_row(row: Any, stage_label: str, org_id: int) -> Optional[dict[str, Any]]:
    """목록의 한 줄에 그릴 표 · 까닭 · 단추. 직원 메모는 담지 않고, 확인 담당이 자기 회사인 보류에만 [보류 풀기]를 준다."""
    if not enabled():
        return None
    doc = {"workflow": {"hold": row.hold}, "items": row.hold_items or []}
    words = hold_words(doc, row.status, org_id)
    if words is None:
        return {"tag": "", "button": "hold" if stage_label in PARTNER_REASONS else ""}
    button = "free" if is_owned_by_partner(doc, org_id) else ""
    return {**words, "button": button, "check_date": read_hold_doc(doc).get("check_date") or ""}


def product_names(row: Any) -> str:
    """일부 제품만 보류한 주문의 제품 칸. 멈춘 제품이 칸에 없으면 어긋나 보여 제품 이름을 모두 적는다. 다른 주문은 원래 값이다."""
    names = names_of(item_lines({"items": row.hold_items})) if enabled() and row.hold_items else []
    return ", ".join(names) or row.product


def hold_filter(args: Mapping[str, Any]) -> dict[str, str]:
    """주소의 ``hold=1``. 보류한 주문만 본다."""
    return {"hold": "1" if args.get("hold") == "1" else ""} if enabled() else {}


def picks_check_sort(filters: Mapping[str, str], sort: Optional[str]) -> bool:
    """'보류만' 보면서 다른 차례를 고르지 않았는지."""
    return bool(filters.get("hold")) and (sort or CHECK_SORT) == CHECK_SORT


def is_shown(row: Mapping[str, Any], filters: Mapping[str, str]) -> bool:
    """'보류만' 거르기에 남는 줄인지."""
    return not filters.get("hold") or bool(row["hold"]["tag"])


def in_check_order(rows: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """다시 확인할 날이 이른 것부터. 날짜가 없는 옛 보류는 맨 뒤이고, 날짜가 같으면 받은 차례를 지킨다."""
    return sorted(rows, key=lambda row: row["hold"]["check_date"] or "9999-99-99")


def count_holds(rows: Sequence[Mapping[str, Any]], stage_label: str) -> dict[str, int]:
    """그 단계의 보류 주문 수."""
    return {"hold": sum(bool(row["hold"]["tag"]) for row in rows if row["stage_label"] == stage_label)} if enabled() else {}
