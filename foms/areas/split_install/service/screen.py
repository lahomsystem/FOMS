"""주문 화면에 그릴 값: 차수 줄, 제품마다 적는 작은 글, 도면을 고르는 창. 조회하지 않는다."""

from __future__ import annotations

from typing import Any, Optional

from foms.areas.drawing_item_pick.service.tags import can_pick
from foms.areas.split_install.service.links import Links, Question, question, read_links
from foms.services.split_install.rounds import Product, Round, split_rounds
from foms.services.split_install.view import split_install
from foms.core.order_doc import read_doc
from foms.services.files.list_thumb import PDF_TILE_URL, is_pdf_key, mid_thumb_url


def _numbers(product: Product, links: Links) -> list[int]:
    """그 제품만 그린 도면의 번호. 다른 제품과 함께 이어진 도면은 어느 쪽 것인지 말할 수 없어 뺀다."""
    return [number for number, refs in enumerate(links.values(), 1) if refs == [product.ref]]


def _note(one: Round, product: Product, links: Links, outside: frozenset[str]) -> str:
    """제품의 시공일 옆에 적는 글. 예: ``2차 · 도면 1번``"""
    numbers = ", ".join(f"{number}번" for number in _numbers(product, links))
    words = [f"{one.no}차", "외주" if product.ref in outside else "",
             (f"도면 {numbers}" if numbers else "") if product.has_drawing else "도면 없음"]
    return " · ".join(word for word in words if word)


def _round(one: Round, links: Links, outside: frozenset[str]) -> dict[str, Any]:
    products = [{"ref": product.ref, "name": product.name, "note": _note(one, product, links, outside)} for product in one.products]
    return {"no": one.no, "day": one.day, "label": one.label, "products": products}


def _files(rounds: tuple[Round, ...], links: Links) -> list[dict[str, Any]]:
    """창에 그릴 도면. ``label`` 은 이미 제품을 아는 도면의 시공일이다."""
    day_of = {product.ref: one.label for one in rounds for product in one.products}
    return [{"key": key, "no": number, "picture": PDF_TILE_URL if is_pdf_key(key) else mid_thumb_url(key) or f"/api/files/view/{key}",
             "label": " · ".join(dict.fromkeys(day_of[ref] for ref in refs if ref in day_of))}
            for number, (key, refs) in enumerate(links.items(), 1)]


def _ask(asked: Optional[Question]) -> Optional[dict[str, str]]:
    if asked is None:
        return None
    return {"day": asked.round.day, "label": asked.round.label, "names": " · ".join(product.name for product in asked.products),
            "rest": " · ".join(one.label for one in asked.rest)}


def order_screen(order: Any, user: Any) -> Optional[dict[str, Any]]:
    """주문 화면과 도면을 고르는 창이 함께 읽는 값. 분할시공이 아니면 ``None`` 이다."""
    rounds = split_rounds(order)
    if not rounds:
        return None
    seen = split_install(order, rounds[-1].day, "시공 전", by_first_day=True)
    links = read_links(read_doc(order.structured_data))
    return {
        "order_id": order.id, "mutation_version": order.mutation_version, "can_pick": can_pick(user, order),
        "rows": [row._asdict() for row in seen.rows] if seen else [],
        "rounds": [_round(one, links, seen.outside if seen else frozenset()) for one in rounds],
        "files": _files(rounds, links), "unknown": [key for key, refs in links.items() if not refs],
        "ask": _ask(question(rounds, links)),
    }
