"""고른 제품을 확인해 도면 줄에 적는다. 저장(commit)은 부른 쪽이 한다."""

from __future__ import annotations

import hashlib
import json
from typing import Any, NamedTuple, Optional

from sqlalchemy.orm import Session

from foms.areas.drawing_confirm.service.order_records import add_order_records
from foms.areas.drawing_item_pick.service.tags import POLICY_ID
from foms.core.order_doc import editing, execute_order_mutation, read_doc
from foms.services.common.dashboard_cache import (
    DASHBOARD_FAMILY_CONSTRUCTION,
    DASHBOARD_FAMILY_DRAWING,
    DASHBOARD_FAMILY_PRODUCTION,
    DASHBOARD_FAMILY_SHIPMENT,
    invalidate_order_dashboard_families,
)
from foms.services.production.drawing_item_link import item_link_view, write_item_links
from models import Order, User

EVENT = "DRAWING_ITEM_PICKED"


class PickError(ValueError):
    """고른 것을 적을 수 없는 까닭. 화면에 그대로 보인다."""

    def __init__(self, message: str, status: int = 409) -> None:
        super().__init__(message)
        self.status = status


class Ask(NamedTuple):
    """어느 도면을 어느 제품으로."""

    key: str
    refs: list[str]


def read_ask(body: Any) -> Ask:
    """보낸 본문을 다듬는다. 도면이나 제품이 비었으면 :class:`PickError` 다."""
    sent = body if isinstance(body, dict) else {}
    key, raw = str(sent.get("key") or "").strip(), sent.get("items")
    refs = list(dict.fromkeys(ref for ref in raw if isinstance(ref, str) and ref)) if isinstance(raw, list) else []
    if not key or not refs:
        raise PickError("어느 제품 도면인지 골라 주세요.", 400)
    return Ask(key, refs)


def _names(view: dict[str, Any], refs: list[str]) -> list[str]:
    return [item["name"] for item in view["items"] if item["ref"] in refs]


def _checked(order: Order, ask: Ask) -> dict[str, Any]:
    """잠근 주문에서 그 도면과 제품이 그대로 있는지 본다. 고를 때 쓴 제품 목록을 준다."""
    view = item_link_view(order, read_doc(order.structured_data))
    if view is None:
        raise PickError("제품이 하나뿐인 주문이라 고르지 않아도 됩니다.")
    if ask.key not in view["files"]:
        raise PickError("그사이 이 도면이 바뀌었습니다. 화면을 새로 고쳐 주세요.")
    if not set(ask.refs) <= {item["ref"] for item in view["items"]}:
        raise PickError("그사이 주문의 제품이 바뀌었습니다. 화면을 새로 고친 뒤 다시 골라 주세요.")
    return view


def _write(db: Session, order: Order, ask: Ask, user: User) -> list[str]:
    """제품을 적고 기록을 남긴다. 고른 제품의 이름을 준다."""
    view = _checked(order, ask)
    with editing(order) as doc:
        write_item_links(doc, {ask.key: ask.refs})
        files = doc["drawing_current_files"]
    number, filename = next((at, str(f.get("filename") or "")) for at, f in enumerate(files, 1) if f.get("key") == ask.key)
    names = _names(view, ask.refs)
    payload = {"key": ask.key, "filename": filename, "items": names, "before": _names(view, view["files"][ask.key])}
    add_order_records(db, order, kind=EVENT, payload=payload, note=f"도면 {number} · {', '.join(names)}", user_id=user.id)
    return names


def pick_items(db: Session, order_id: int, user: User, ask: Ask, *, version: Optional[int]) -> list[str]:
    """주문을 잠그고 도면 한 장의 제품을 적는다. ``version`` 을 주면 그새 주문이 바뀌었을 때 거절한다."""
    names: list[str] = []

    def mutate(session: Session, locked: list[Order]) -> dict[int, list[str]]:
        names.extend(_write(session, locked[0], ask, user))
        return {order_id: [f"ORDER_DETAIL:{order_id}", "ORDERS_INDEX"]}

    execute_order_mutation(
        db, actor_user_id=user.id, policy_id=POLICY_ID, order_ids=[order_id],
        expected_versions=None if version is None else {order_id: version},
        scope_hash=hashlib.sha256(f"{POLICY_ID}:{order_id}".encode()).hexdigest(),
        request_hash=hashlib.sha256(json.dumps(ask).encode()).hexdigest(), mutation=mutate)
    return names


def refresh_boards(db: Session, order_id: int) -> None:
    """도면을 제품마다 나눠 보이는 화면들이 다시 읽게 한다. 저장한 뒤에 부른다."""
    order = db.get(Order, order_id)
    if order is not None:
        invalidate_order_dashboard_families(order, extra=(
            DASHBOARD_FAMILY_DRAWING, DASHBOARD_FAMILY_PRODUCTION,
            DASHBOARD_FAMILY_CONSTRUCTION, DASHBOARD_FAMILY_SHIPMENT))
