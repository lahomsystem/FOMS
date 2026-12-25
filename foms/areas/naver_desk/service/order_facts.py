"""우리 주문의 제품 줄과 결제를 간추린다."""

from __future__ import annotations

from typing import Any

from foms.areas.naver.service.order_fields import build_payment_info


def order_has_spec_rows(order: Any) -> bool:
    """주문에 규격표가 한 줄이라도 입력됐는가. CS 가 끝났는지 가릴 때 쓴다.

    규격은 품목 안의 ``structured_data['items'][*]['spec_rows']`` 에 있다. 맨 위의 ``spec_rows`` 를
    찾으면 늘 비어 있는 것으로 잘못 읽는다.

    Args:
        order: :class:`models.Order` 또는 None.

    Returns:
        규격 줄이 하나라도 있으면 True.
    """
    data = getattr(order, "structured_data", None)
    if not isinstance(data, dict):
        return False
    items = data.get("items")
    if not isinstance(items, list):
        return False
    for item in items:
        rows = item.get("spec_rows") if isinstance(item, dict) else None
        if isinstance(rows, list) and rows:
            return True
    return False


def payment_summary(raw_snapshot: Any) -> dict[str, Any]:
    """전체 내역 표에 실을 결제 요약(결제일 · 결제 수단 · 할인 합계).

    Args:
        raw_snapshot: ``ExternalOrderLink.raw_snapshot``.

    Returns:
        ``{"paid_at", "means", "discount"}``. 원본이 없으면 빈 값.
    """

    if not isinstance(raw_snapshot, dict) or not raw_snapshot:
        return {"paid_at": "", "means": "", "discount": 0}
    payment = build_payment_info(raw_snapshot)
    discount = payment["product_discount_amount"] + sum(
        coupon["discount_amount"] for coupon in payment["coupons"])
    return {"paid_at": payment["paid_at"][:16], "means": payment["means"],
            "discount": discount}
