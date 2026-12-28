"""네이버 창 머리말에 보일 값을 주문에 붙은 상품주문 전부에서 모은다."""

from __future__ import annotations

from typing import Any


def _first(sources: list[dict[str, Any]], name: str) -> str:
    """처음으로 비어 있지 않은 값. 모두 비었으면 빈 글자."""
    return next((source[name] for source in sources if source[name]), "")


def claim_entry(source: dict[str, Any]) -> dict[str, str]:
    """상품주문 하나의 취소 · 반품 단계와 종류."""
    return {"phase": source["claim_phase"], "type": source["claim_kind"]}


def claims_by_house(house_nos: list[str], sources: list[dict[str, Any]]) -> dict[str, list[dict[str, str]]]:
    """네이버 주문번호마다 상품주문들의 취소 · 반품 단계와 종류를 모은다.

    Args:
        house_nos: 상품주문마다 그것이 든 네이버 주문번호. ``sources`` 와 차례가 같다.
        sources: 상품주문마다 읽어 낸 값.
    """
    found: dict[str, list[dict[str, str]]] = {}
    for house_no, source in zip(house_nos, sources):
        found.setdefault(house_no, []).append(claim_entry(source))
    return found


def people_part(sources: list[dict[str, Any]]) -> dict[str, Any]:
    """머리말의 받는 사람 · 주문한 사람 · 배송 메모 칸."""
    recipient_name = _first(sources, "recipient_name")
    orderer_name = _first(sources, "orderer_name")
    # 상품주문마다 메모가 다를 수 있다. 다른 것은 모두 남긴다.
    memos = dict.fromkeys(source["shipping_memo"] for source in sources if source["shipping_memo"])
    return {
        "recipient_name": recipient_name,
        "orderer_name": orderer_name,
        # 이름을 못 읽은 것은 다른 사람이 주문한 것이 아니다.
        "orderer_differs": bool(recipient_name and orderer_name
                                and recipient_name != orderer_name),
        "shipping_memo": "\n".join(memos),
    }


def paid_part(sources: list[dict[str, Any]]) -> dict[str, Any]:
    """머리말의 둘째 전화 · 결제 시각 · 결제 수단 · 할인 칸."""
    return {
        "recipient_tel2": _first(sources, "recipient_tel2"),
        "paid_at": _first(sources, "paid_at"),
        "pay_means": _first(sources, "pay_means"),
        # 할인은 상품주문마다 따로 온다. 모두 더한 것이 주문 전체의 할인이다.
        "discount": sum(source["discount"] for source in sources),
    }
