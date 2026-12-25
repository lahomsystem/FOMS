"""네이버 창에 보일 상품 줄 전부와 본품마다의 총폭을 만든다."""

from __future__ import annotations

from typing import Any

from foms.areas.naver.service.constants import ADDON_PRODUCT_CLASS
from foms.areas.naver_dock.schemas.option_copy import clean_text, option_copy_chips, split_option_copies
from foms.areas.naver_dock.service.dock_rows import apply_attribution, row_width_facts, build_width_hint


def _copy_part(source: dict[str, Any], *, is_addon: bool) -> dict[str, Any]:
    """눌러서 옮겨 적는 글 조각. 본품은 옵션마다 하나씩, 추가 상품은 이름(과 수량) 하나다.

    ``copy_chips`` 는 같은 조각에 들어갈 칸을 붙인 것이다. 배포 바로 뒤에는 브라우저에 남은 옛 스크립트가
    새 값을 읽을 수 있어서, 글만 읽는 ``copies`` 도 함께 보낸다.
    """
    if not is_addon:
        return {"copies": split_option_copies(source["option_text"]),
                "copy_chips": option_copy_chips(source["option_text"])}
    name = source["product_name"]
    if not name:
        return {"copies": [], "copy_chips": []}
    quantity = source["quantity"]
    if quantity and quantity > 1:
        name = f"{name} ×{quantity}"
    # 수량이 붙은 이름은 우리 제품명이 아니라서 들어갈 칸을 비워 둔다.
    return {"copies": [name], "copy_chips": [{"value": name, "target": ""}]}


def _line(link: Any, source: dict[str, Any]) -> dict[str, Any]:
    """상품주문 하나를 보일 줄."""
    is_addon = source["product_class"] == ADDON_PRODUCT_CLASS
    state = link.triage_state if isinstance(link.triage_state, dict) else {}
    return {
        "link_id": link.id,
        "external_id": link.external_id,
        # 네이버 주문이 둘 이상 붙은 주문에서 화면이 줄을 주문별로 가르는 데 쓴다.
        "external_order_no": clean_text(link.external_order_no),
        "relation": clean_text(link.relation).upper() or "NEW",
        "role": "addon" if is_addon else "main",
        "product_name": source["product_name"],
        "option_text": source["option_text"],
        "quantity": source["quantity"],
        "amount": source["amount"],
        "seller_product_code": source["seller_product_code"],
        **_copy_part(source, is_addon=is_addon),
        "checked": bool(state.get("checked")),
        "assigned_main": state.get("assigned_main"),
        "reviewed": link.reviewed_at is not None,
        "coupon_count": source["coupon_count"],
        "coupon_discount": source["coupon_discount"],
        "coupon_seller_burden": source["coupon_seller_burden"],
    }


def _pick_mains(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """본품인 줄. 하나도 없으면 가장 비싼 줄을 본품으로 바꿔 놓는다."""
    mains = [row for row in rows if row["role"] == "main"]
    if not mains and rows:
        lead = max(rows, key=lambda row: row["amount"] or 0)
        lead["role"] = "main"
        mains = [lead]
    return mains


def build_lines(links: list[Any],
                sources: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """상품 줄 전부와 그 가운데 본품인 줄을 만든다.

    Args:
        links: 주문에 붙은 네이버 연결 줄. 수집한 차례다.
        sources: 연결 줄마다 읽어 낸 값. ``links`` 와 차례가 같다.
    """
    rows = [_line(link, source) for link, source in zip(links, sources)]
    mains = _pick_mains(rows)
    # 본품으로 바뀐 줄은 본품 규칙으로 폭을 재야 하므로 본품을 고른 뒤에 잰다.
    for row in rows:
        row.update(row_width_facts(row, is_main=row["role"] != "addon"))
    apply_attribution(rows)
    return rows, mains


def width_hints(rows: list[dict[str, Any]], mains: list[dict[str, Any]]) -> dict[str, Any]:
    """본품마다 딸린 추가 상품까지 더한 총폭. 잴 것이 없는 본품은 뺀다.

    추가 상품은 사람이 고른 본품에 먼저 붙이고, 고르지 않았으면 짐작한 본품에 붙인다.
    """
    hints: dict[str, Any] = {}
    for main in mains:
        addons = [row for row in rows
                  if row["role"] == "addon"
                  and (row["assigned_main"] or row.get("guess_main")) == main["external_id"]]
        hint = build_width_hint(main, addons)
        if hint:
            hints[main["external_id"]] = hint
    return hints
