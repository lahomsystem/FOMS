"""도면과 제품이 어떻게 이어져 있는지 읽어, 직원에게 도면을 물어야 하는지 정한다. 조회하지 않는다."""

from __future__ import annotations

from typing import Any, NamedTuple, Optional

from foms.services.orders.drawing_confirm_partial import file_item_uids
from foms.services.orders.drawing_item_keep import known_refs
from foms.services.split_install.rounds import Product, Round

Links = dict[str, list[str]]


class Question(NamedTuple):
    """물을 차수. ``rest`` 는 고르지 않은 도면이 남을 차수들이다."""

    round: Round
    products: tuple[Product, ...]
    rest: tuple[Round, ...]


def read_links(doc: dict[str, Any]) -> Links:
    """지금 도면의 key 마다 이어진 제품. 비었으면 어느 제품 도면인지 아직 모른다. 주문에서 없어진 제품은 세지 않는다."""
    files = [entry for entry in doc.get("drawing_current_files") or [] if isinstance(entry, dict) and entry.get("key")]
    return {str(entry["key"]): known_refs(doc, file_item_uids(doc, entry)) for entry in files}


def _drawn(products: tuple[Product, ...]) -> tuple[Product, ...]:
    """도면을 이을 제품. 외주 제품에만 이으면 우리 기사님 화면에서 그 도면이 사라질 수 있어 뺀다."""
    return tuple(product for product in products if product.has_drawing and not product.is_outside)


def without_drawing(products: tuple[Product, ...], links: Links) -> tuple[Product, ...]:
    """도면이 있어야 하는데 이어진 도면이 없는 제품."""
    linked = {ref for refs in links.values() for ref in refs}
    return tuple(product for product in _drawn(products) if product.ref not in linked)


def takers(products: tuple[Product, ...], links: Links) -> tuple[Product, ...]:
    """고른 도면을 이을 그날 제품. 아직 도면이 없는 제품이 먼저고, 모두 있으면 도면이 필요한 제품 모두다."""
    return without_drawing(products, links) or _drawn(products)


def rest_rounds(rounds: tuple[Round, ...], now: Round, links: Links) -> tuple[Round, ...]:
    """고르지 않은 도면이 남을 차수. 아직 도면이 없는 제품이 있는 차수가 먼저다."""
    others = tuple(one for one in rounds if one is not now and _drawn(one.products))
    return tuple(one for one in others if without_drawing(one.products, links)) or others


def rest_products(rounds: tuple[Round, ...], now: Round, links: Links) -> tuple[Product, ...]:
    """고르지 않은 도면을 이을 제품. 어느 제품 도면인지는 모르니 그날 제품 모두다.

    남을 차수가 둘 이상이면 비운다. 어느 날 도면인지 아직 모르므로 다음 차수를 이어서 묻는다.
    """
    left = rest_rounds(rounds, now, links)
    return _drawn(left[0].products) if len(left) == 1 else ()


def question(rounds: tuple[Round, ...], links: Links) -> Optional[Question]:
    """도면을 물어야 하면 물을 차수. 도면이 없거나, 다 정해졌거나, 시공이 모두 끝났으면 ``None`` 이다."""
    if all(links.values()) or all(one.is_done for one in rounds):
        return None
    for now in reversed(rounds):
        products = without_drawing(now.products, links)
        if products:
            return Question(now, products, rest_rounds(rounds, now, links))
    return None
