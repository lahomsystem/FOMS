"""고른 도면을 그날 시공하는 제품에 잇는다. 이미 이어져 있는 제품은 지우지 않는다. 저장(commit)은 부른 쪽이 한다."""

from __future__ import annotations

import hashlib
import json
from typing import Any, NamedTuple, Optional

from sqlalchemy.orm import Session

from foms.areas.drawing_confirm.service.order_records import add_order_records
from foms.areas.drawing_item_pick.service.pick import EVENT, PickError
from foms.areas.drawing_item_pick.service.tags import POLICY_ID
from foms.areas.split_install.service.links import Links, read_links, rest_products, takers
from foms.services.split_install.rounds import Round, split_rounds
from foms.core.order_doc import editing, execute_order_mutation, read_doc
from foms.services.orders.drawing_confirm_partial import file_item_uids
from foms.services.orders.drawing_item_keep import fixed_refs
from models import Order, User


class Ask(NamedTuple):
    """그날 시공할 도면."""

    day: str
    keys: list[str]


def read_ask(body: Any) -> Ask:
    """보낸 본문을 다듬는다. 날이나 도면이 비었으면 :class:`PickError` 다."""
    sent = body if isinstance(body, dict) else {}
    day, raw = str(sent.get("day") or "").strip(), sent.get("keys")
    keys = list(dict.fromkeys(key for key in raw if isinstance(key, str) and key)) if isinstance(raw, list) else []
    if not day or not keys:
        raise PickError("그날 시공할 도면을 골라 주세요.", 400)
    return Ask(day, keys)


def _checked_round(rounds: tuple[Round, ...], links: Links, ask: Ask) -> Round:
    """잠근 주문에서 그날과 도면이 그대로 있는지 본다."""
    now = next((one for one in rounds if one.day == ask.day), None)
    if now is None:
        raise PickError("그사이 제품의 시공일이 바뀌었습니다. 화면을 새로 고쳐 주세요.")
    if not set(ask.keys) <= links.keys():
        raise PickError("그사이 도면이 바뀌었습니다. 화면을 새로 고쳐 주세요.")
    return now


def plan_links(rounds: tuple[Round, ...], links: Links, ask: Ask) -> Links:
    """도면마다 더할 제품. 고르지 않은 도면은 제품을 모르는 것만, 남을 날이 하나일 때 그날 제품에 잇는다."""
    now = _checked_round(rounds, links, ask)
    mine, rest = ([product.ref for product in products] for products in (takers(now.products, links), rest_products(rounds, now, links)))
    if not mine:
        raise PickError("그날 시공하는 제품에는 도면이 없습니다.")
    added = {key: mine if key in ask.keys else ([] if refs else rest) for key, refs in links.items()}
    return {key: new for key, refs in added.items() if (new := [ref for ref in refs if ref not in links[key]])}


def _joined(doc: dict[str, Any], row: dict[str, Any], new: list[str]) -> list[str]:
    """이어져 있던 제품 뒤에 새 제품을 더한다. 주문에서 빠진 제품이 적혀 있어도 그대로 둔다."""
    return list(dict.fromkeys(one for ref in [*file_item_uids(doc, row), *new] for one in fixed_refs(doc, [ref]) or [ref]))


def _write(db: Session, order: Order, ask: Ask, user: User) -> None:
    doc = read_doc(order.structured_data)
    rounds, links = split_rounds(order), read_links(doc)
    added = plan_links(rounds, links, ask)
    names = {product.ref: product.name for one in rounds for product in one.products}
    with editing(order) as new:
        new["drawing_current_files"] = [
            {**row, "item_uids": _joined(new, row, added[row["key"]])} if isinstance(row, dict) and row.get("key") in added else row
            for row in new["drawing_current_files"]]
    filenames = {row["key"]: str(row.get("filename") or "") for row in new["drawing_current_files"] if isinstance(row, dict) and row.get("key")}
    for number, (key, before) in enumerate(links.items(), 1):
        if key not in added:
            continue
        items, old = ([names[ref] for ref in refs if ref in names] for refs in ([*before, *added[key]], before))
        add_order_records(db, order, kind=EVENT, payload={"key": key, "filename": filenames[key], "items": items, "before": old},
                          note=f"도면 {number} · {', '.join(items)}", user_id=user.id)


def assign_drawings(db: Session, order_id: int, user: User, ask: Ask, *, version: Optional[int]) -> dict[str, int]:
    """주문을 잠그고 도면을 잇는다. 저장 앞뒤의 판 번호를 준다. ``version`` 을 주면 그새 주문이 바뀌었을 때 거절한다."""

    def mutate(session: Session, locked: list[Order]) -> dict[int, list[str]]:
        _write(session, locked[0], ask, user)
        return {order_id: [f"ORDER_DETAIL:{order_id}", "ORDERS_INDEX"]}

    return execute_order_mutation(
        db, actor_user_id=user.id, policy_id=POLICY_ID, order_ids=[order_id],
        expected_versions=None if version is None else {order_id: version},
        scope_hash=hashlib.sha256(f"{POLICY_ID}:{order_id}".encode()).hexdigest(),
        request_hash=hashlib.sha256(json.dumps(ask).encode()).hexdigest(), mutation=mutate).version_step()
