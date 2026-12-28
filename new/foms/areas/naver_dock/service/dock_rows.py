"""네이버 창의 상품 한 줄과 추가 결제를 만든다."""

from __future__ import annotations

import logging
from typing import Any, Optional

from foms.areas.naver.service.attribution import attribute_addons, axis_values
from foms.areas.naver.service.claim_phase import claim_kind, extract_claim, is_money_back_claim
from foms.areas.naver.service.detail import NaverMappingError, extract_shipping_memo, unwrap_detail
from foms.areas.naver.service.order_fields import build_payment_info
from foms.areas.naver_dock.schemas.option_copy import LENGTH_ADDON_HINTS, clean_text, parse_length_mm, size_option_mm

logger = logging.getLogger("foms.services.integrations.naver_commerce.dock")


def _row_axes(row: dict[str, Any]) -> dict[str, str]:
    """상품 줄의 사양 값. 옵션을 먼저 보는 :func:`attribution.axis_values` 로 읽는다."""
    return axis_values(row.get("product_name") or "", row.get("option_text") or "")


def _width_unit_mm(row: dict[str, Any], *, is_main: bool) -> Optional[int]:
    """이 줄이 총폭에 보태는 한 개당 길이(mm)를 읽는다.

    본품은 옵션의 사이즈를 먼저 보고, 없으면 상품명과 옵션에서 길이를 찾는다. 추가 상품은 길이추가만
    총폭을 늘린다. 수납 구성이나 거울 도어에 적힌 숫자까지 더하면 총폭이 틀린다.

    Args:
        row: 상품 한 줄(``product_name`` 과 ``option_text`` 만 읽는다).
        is_main: 이 줄이 본품인가.

    Returns:
        mm 정수. 길이추가가 아니거나 길이를 읽지 못하면 None.
    """
    blob = f"{clean_text(row.get('product_name'))} {clean_text(row.get('option_text'))}"
    if not is_main and not any(hint in blob for hint in LENGTH_ADDON_HINTS):
        return None
    if is_main:
        size_mm = size_option_mm(row.get("option_text") or "")
        if size_mm:
            return size_mm
    return parse_length_mm(blob)


def row_width_facts(row: dict[str, Any], *, is_main: bool) -> dict[str, Any]:
    """상품 한 줄에서 총폭을 셀 때 쓰는 값을 뽑는다.

    담당자가 추가 상품을 다른 본품으로 옮기면 화면이 이 값으로 총폭을 다시 더한다. 글에서 길이를 읽는
    일은 서버에서만 한다.

    Args:
        row: 상품 한 줄.
        is_main: 이 줄이 본품인가(``role != "addon"``).

    Returns:
        ``{"width_unit_mm", "width_label", "width_axes"}``.
    """
    name = clean_text(row.get("product_name"))
    return {
        "width_unit_mm": _width_unit_mm(row, is_main=is_main),
        "width_label": name[:24] or ("본품" if is_main else "길이추가"),
        "width_axes": _row_axes(row),
    }


def build_width_hint(main: dict[str, Any], addons: list[dict[str, Any]]) -> Optional[dict[str, Any]]:
    """본품과 길이추가를 더해 총폭을 계산한다.

    30cm 모듈 12개에 1cm 추가 12개면 3,600 + 120 = 3,720mm 다. 담당자가 화면의 확인창에서 받아들이면
    이 값이 W 칸에 들어간다. 추가 상품을 다른 본품으로 옮기면 화면
    (``frontend/naver_dock/panel/width.ts`` 의 ``widthHintFor``)이 같은 식으로 다시 계산하므로, 식을 바꿀 때는 두 곳을
    함께 바꾼다.

    Args:
        main: 본품 줄.
        addons: 그 본품에 딸린 추가 상품 줄 목록.

    Returns:
        ``{"total_mm", "formula", "parts", "mismatch"}``. 본품의 길이를 읽지 못하면 None.
    """
    main_facts = row_width_facts(main, is_main=True)
    module_mm = main_facts["width_unit_mm"]
    if not module_mm:
        return None
    main_qty = main["quantity"] or 1
    parts = [{"label": main_facts["width_label"], "unit_mm": module_mm, "quantity": main_qty}]
    total = module_mm * main_qty
    mismatch: list[str] = []
    main_axes = main_facts["width_axes"]
    for addon in addons:
        facts = row_width_facts(addon, is_main=False)
        unit_mm = facts["width_unit_mm"]
        if not unit_mm:
            continue
        quantity = addon["quantity"] or 1
        parts.append({"label": facts["width_label"],
                      "unit_mm": unit_mm, "quantity": quantity})
        total += unit_mm * quantity
        for axis, main_value in main_axes.items():
            addon_value = facts["width_axes"].get(axis)
            if addon_value and addon_value != main_value:
                mismatch.append(f"{axis}: 본품 {main_value} · 추가 {addon_value}")
    formula = " + ".join(f"{part['unit_mm']:,}mm × {part['quantity']}" for part in parts)
    return {"total_mm": total, "formula": formula, "parts": parts,
            "mismatch": list(dict.fromkeys(mismatch))}


def _unread_source() -> dict[str, Any]:
    """원본을 읽지 못한 상품 줄의 값. 쿠폰은 0장이 아니라 모른다고 적는다(``coupon_known``)."""
    return {"product_name": "", "option_text": "", "quantity": None,
            "amount": None, "product_class": "", "seller_product_code": "",
            "recipient_name": "", "orderer_name": "", "shipping_memo": "",
            "claim_label": "", "claim_money_back": False,
            "claim_phase": "", "claim_kind": "",
            "recipient_tel2": "", "paid_at": "", "pay_means": "",
            "discount": 0,
            "coupon_count": 0, "coupon_discount": 0, "coupon_seller_burden": 0,
            "coupon_known": False, "coupons": []}


def _product_cells(product_order: dict[str, Any]) -> dict[str, Any]:
    """상품 이름 · 옵션 · 수량 · 금액. 수량과 금액이 정수가 아니면 None 으로 둔다."""
    quantity = product_order.get("quantity")
    amount = product_order.get("totalPaymentAmount")
    return {
        "product_name": clean_text(product_order.get("productName")),
        "option_text": clean_text(product_order.get("productOption")),
        "quantity": int(quantity) if isinstance(quantity, int) else None,
        "amount": int(amount) if isinstance(amount, int) else None,
        "product_class": clean_text(product_order.get("productClass")),
        "seller_product_code": clean_text(product_order.get("sellerProductCode")),
    }


def _claim_cells(claim: dict[str, Any]) -> dict[str, Any]:
    """취소 · 반품 · 교환의 이름과 단계, 그 일로 돈을 돌려주는지."""
    return {
        "claim_label": claim["label"],
        # 이름만 보면 환불이 없는 `반품 거부` 도 진행 중인 반품으로 세게 되므로 따로 적는다.
        "claim_money_back": is_money_back_claim(claim),
        "claim_phase": claim["phase"],
        "claim_kind": claim_kind(claim),
    }


def _payment_cells(payment: dict[str, Any]) -> dict[str, Any]:
    """결제한 때와 방법, 할인과 쿠폰. ``discount`` 는 상품 할인과 쿠폰 할인을 더한 값이다."""
    coupons = payment["coupons"]
    coupon_discount = sum(coupon["discount_amount"] for coupon in coupons)
    return {
        "paid_at": payment["paid_at"][:16],
        "pay_means": payment["means"],
        "discount": payment["product_discount_amount"] + coupon_discount,
        "coupon_count": len(coupons),
        "coupon_discount": coupon_discount,
        "coupon_seller_burden": sum(
            coupon["seller_burden_amount"] for coupon in coupons
            if coupon.get("seller_burden_amount") is not None),
        "coupon_known": True,
        "coupons": coupons,
    }


def row_source(link: Any) -> dict[str, Any]:
    """연결 줄에 담긴 네이버 원본에서 창에 보일 값만 뽑는다. 읽지 못하면 빈 값을 준다."""
    snapshot = link.raw_snapshot
    if not isinstance(snapshot, dict) or not snapshot:
        return _unread_source()
    try:
        order, product_order, shipping = unwrap_detail(snapshot)
        shipping_memo = extract_shipping_memo(snapshot)
        claim = extract_claim(snapshot)
        payment = build_payment_info(snapshot)
    except (NaverMappingError, ValueError, TypeError, AttributeError, KeyError) as exc:
        # 한 줄의 원본이 깨졌다고 창 전체가 멈추면 안 되므로, 그 줄만 비워 둔다.
        logger.warning("[NAVER] 도크 행 원본 파싱 실패(link %s): %s", link.id, exc)
        return _unread_source()
    return {
        **_product_cells(product_order or {}),
        "recipient_name": clean_text((shipping or {}).get("name")),
        "orderer_name": clean_text((order or {}).get("ordererName")),
        "shipping_memo": shipping_memo,
        **_claim_cells(claim),
        "recipient_tel2": clean_text((shipping or {}).get("tel2")),
        **_payment_cells(payment),
    }


def apply_attribution(rows: list[dict[str, Any]]) -> None:
    """추가 상품 줄마다 어느 본품에 딸린 것인지 짐작해 ``guess_main`` 과 ``guess_reason`` 에 적는다.

    받은 줄을 그대로 고친다. 담당자가 고른 ``assigned_main`` 이 있으면 부르는 쪽이 그 값을 먼저 쓴다.

    Args:
        rows: 들어온 차례(``link.id`` 가 작은 것부터)로 놓인 상품 줄 목록.
    """
    signals = [{"is_main": row["role"] != "addon",
                "product_name": row["product_name"],
                "option_text": row["option_text"]} for row in rows]
    owners = attribute_addons(signals)
    for index, row in enumerate(rows):
        if row["role"] != "addon":
            row["guess_main"], row["guess_reason"] = (None, "")
            continue
        owner, reason = owners[index]
        row["guess_main"] = rows[owner]["external_id"] if owner is not None else None
        row["guess_reason"] = reason


def _extra_payment_bucket(entry: dict[str, Any]) -> str:
    """추가로 낸 돈의 기록 하나가 재결제인지 추가 결제인지 고른다.

    ``relation`` 이 ``REPAY`` 일 때만 재결제다. ``relation`` 이 없는 오래된 기록은 추가 결제로 본다.

    Args:
        entry: ``pricing.extra_payments`` 의 한 항목.

    Returns:
        ``"repay"`` 또는 ``"addon"``.
    """
    relation = entry.get("relation")
    if isinstance(relation, str) and relation.strip().upper() == "REPAY":
        return "repay"
    return "addon"


def extra_payment_summary(order: Any) -> dict[str, Any]:
    """주문에 적어 둔 추가 결제와 재결제의 건수와 합계를 센다.

    이 돈은 출고가와 잔금에 반영하지 않고 적어 두기만 하므로, 얼마가 더 들어왔는지 화면에서 보여 준다.
    추가 결제는 원래 주문에 더 낸 돈이고, 재결제는 환불받은 뒤 같은 물건값을 다시 낸 돈이다. 둘을 합쳐서
    추가 결제라고 부르면 총액을 부풀려 읽게 되므로 따로 센다.

    Args:
        order: :class:`models.Order`.

    Returns:
        ``{"count", "total", "addon": {"count", "total"}, "repay": {"count", "total"}}``.
        바깥의 ``count`` 와 ``total`` 은 둘을 합친 값이다. 금액이 정수가 아닌 기록은 건수에만 넣는다.
    """
    data = getattr(order, "structured_data", None)
    pricing = data.get("pricing") if isinstance(data, dict) else None
    rows = pricing.get("extra_payments") if isinstance(pricing, dict) else None
    by_relation = {"addon": {"count": 0, "total": 0}, "repay": {"count": 0, "total": 0}}
    if not isinstance(rows, list):
        return {"count": 0, "total": 0, **by_relation}
    total = 0
    count = 0
    for row in rows:
        if not isinstance(row, dict):
            continue
        bucket = by_relation[_extra_payment_bucket(row)]
        count += 1
        bucket["count"] += 1
        amount = row.get("amount")
        if isinstance(amount, int):
            total += amount
            bucket["total"] += amount
    return {"count": count, "total": total, **by_relation}
