"""도면과 제품이 어떻게 이어져 있는지 읽어, 직원에게 도면을 물어야 하는지 정한다. 조회하지 않는다."""

from __future__ import annotations

from typing import Any, NamedTuple, Optional

from foms.areas.split_install.service.rounds import Product, Round
from foms.services.orders.drawing_confirm_partial import file_item_uids

Links = dict[str, list[str]]


class Question(NamedTuple):
    """물을 차수. ``rest`` 는 고르지 않은 도면이 남을 차수들이다."""

    round: Round
    products: tuple[Product, ...]
    rest: tuple[Round, ...]


def read_links(doc: dict[str, Any]) -> Links:
    """지금 도면의 key 마다 이어진 제품. 비었으면 어느 제품 도면인지 아직 모른다."""
    files = [entry for entry in doc.get("drawing_current_files") or [] if isinstance(entry, dict) and entry.get("key")]
    return {str(entry["key"]): file_item_uids(doc, entry) for entry in files}


def without_drawing(products: tuple[Product, ...], links: Links) -> tuple[Product, ...]:
    """도면이 있어야 하는데 이어진 도면이 없는 제품."""
    linked = {ref for refs in links.values() for ref in refs}
    return tuple(product for product in products if product.has_drawing and product.ref not in linked)


def takers(products: tuple[Product, ...], links: Links) -> tuple[Product, ...]:
    """도면을 새로 이을 제품. 아직 도면이 없는 제품이 먼저고, 모두 있으면 도면이 필요한 제품 모두다."""
    return without_drawing(products, links) or tuple(product for product in products if product.has_drawing)


def other_products(rounds: tuple[Round, ...], now: Round) -> tuple[Product, ...]:
    return tuple(product for one in rounds if one is not now for product in one.products)


def question(rounds: tuple[Round, ...], links: Links) -> Optional[Question]:
    """도면을 물어야 하면 물을 차수. 도면이 없거나, 다 정해졌거나, 시공이 모두 끝났으면 ``None`` 이다."""
    if all(links.values()) or all(one.is_done for one in rounds):
        return None
    for now in reversed(rounds):
        products = without_drawing(now.products, links)
        if products:
            rest = takers(other_products(rounds, now), links)
            return Question(now, products, tuple(one for one in rounds if one is not now and set(one.products) & set(rest)))
    return None
