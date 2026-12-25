"""네이버에 발주확인과 발송처리를 적는 호출."""

from __future__ import annotations

from collections.abc import Callable
from typing import Sequence


class DispatchCalls:
    """발주확인과 발송처리."""

    _request: Callable[..., dict]

    def confirm_place_orders(self, product_order_ids: Sequence[str]) -> dict:
        """발주확인을 보낸다. 네이버의 ``placeOrderStatus`` 가 확인 완료로 바뀐다.

        결제가 끝난 주문을 판매자가 받았다고 네이버에 알리는 단계다. 이것을 하지 않으면 발송
        단계로 넘어가지 않는다.

        Args:
            product_order_ids: 발주확인할 ``productOrderId`` 목록.

        Returns:
            네이버가 준 응답 그대로. 실패하면 :class:`NaverCommerceHTTPError` 를 낸다.

        Raises:
            ValueError: 상품주문번호가 비었을 때. 빈 요청은 보내지 않는다.
        """
        ids = [str(x) for x in product_order_ids if x]
        if not ids:
            raise ValueError("발주확인할 상품주문번호가 없습니다.")
        return self._request(
            "POST", "/v1/pay-order/seller/product-orders/confirm",
            json_body={"productOrderIds": ids},
            headers={"Content-Type": "application/json"},
        )

    def dispatch_product_orders(self, dispatches: Sequence[dict]) -> dict:
        """발송처리를 보낸다. 네이버에 배송이 시작됐다고 남는다.

        가구는 우리가 직접 배송하고 시공해서 택배사와 송장번호가 없다. 그래서 배송방법은
        ``DIRECT_DELIVERY``(직접 전달)를 쓴다. 구매자는 배송을 추적할 수 없고, 자동 구매확정
        기준이 택배와 달라 정산 시점도 달라진다.

        Args:
            dispatches: ``{"productOrderId", "deliveryMethod", "dispatchDate", ...}`` 목록.
                ``dispatchDate`` 는 밀리초와 시간대가 붙은 ISO-8601 이어야 한다.

        Returns:
            네이버가 준 응답 그대로.

        Raises:
            ValueError: 목록이 비었거나 꼭 있어야 할 값이 없을 때.
        """
        rows = [row for row in (dispatches or []) if isinstance(row, dict)]
        if not rows:
            raise ValueError("발송처리할 항목이 없습니다.")
        for row in rows:
            if not str(row.get("productOrderId") or "").strip():
                raise ValueError("발송처리 항목에 상품주문번호가 없습니다.")
            if not str(row.get("deliveryMethod") or "").strip():
                raise ValueError("발송처리 항목에 배송방법이 없습니다.")
        return self._request(
            "POST", "/v1/pay-order/seller/product-orders/dispatch",
            json_body={"dispatchProductOrders": rows},
            headers={"Content-Type": "application/json"},
        )
