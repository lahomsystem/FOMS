"""네이버에 취소와 반품을 보내는 호출. 모두 되돌릴 수 없다."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Optional


def _required(value: Any, message: str) -> str:
    """앞뒤 빈칸을 뗀 글을 준다. 비었으면 네이버로 보내기 전에 ``ValueError`` 로 막는다."""
    text = str(value or "").strip()
    if not text:
        raise ValueError(message)
    return text


class ClaimCalls:
    """취소 요청 · 승인과 반품 접수 · 승인 · 거부.

    상품주문을 한 건씩 부른다. 답은 네이버가 준 그대로이고, 건별 성공과 실패가
    ``data.successProductOrderIds`` 와 ``data.failProductOrderInfos`` 에 들어 있다.
    이미 처리된 건은 오류가 아니라 실패 목록으로 온다.
    """

    _request: Callable[..., dict]

    def _claim(self, product_order_id: str, step: str, json_body: Optional[dict] = None) -> dict:
        """클레임 호출 하나를 보낸다. 두 번 처리되지 않게 재시도를 끄고, 한도를 넘지 않게 간격을 벌린다."""
        return self._request(
            "POST", f"/v1/pay-order/seller/product-orders/{product_order_id}/{step}",
            json_body=json_body,
            headers=None if json_body is None else {"Content-Type": "application/json"},
            retry=False, throttle=True,
        )

    def request_cancel_product_order(self, product_order_id: str, *, reason: str,
                                     detail: Optional[str] = None,
                                     quantity: Optional[int] = None) -> dict:
        """판매자가 직접 취소를 요청한다.

        Args:
            product_order_id: 취소할 ``productOrderId``.
            reason: 취소 사유 코드(``CANCEL_REASONS``).
            detail: 자세한 사유. 500자까지만 보낸다.
            quantity: 취소 수량. 없으면 전체 수량이다.
        """
        pid = _required(product_order_id, "취소할 상품주문번호가 없습니다.")
        body: dict[str, Any] = {"cancelReason": _required(reason, "취소 사유가 없습니다.")}
        if detail:
            body["cancelDetailedReason"] = str(detail)[:500]
        if quantity is not None:
            body["cancelQuantity"] = int(quantity)
        return self._claim(pid, "claim/cancel/request", json_body=body)

    def approve_cancel_product_order(self, product_order_id: str) -> dict:
        """구매자가 낸 취소 요청을 승인한다. 환불이 확정된다.

        네이버 문서에 요청 본문이 없으므로 아무것도 싣지 않는다. 취소 요청을 거부하는 API 는 따로
        없고, 발송처리를 하면 거부가 된다(네이버 공개 토론 #2823). 우리는 취소 요청이 들어온
        주문의 발송처리를 막아 두었으므로 거부는 판매자센터에서 한다.
        """
        pid = _required(product_order_id, "승인할 상품주문번호가 없습니다.")
        return self._claim(pid, "claim/cancel/approve")

    def request_return_product_order(self, product_order_id: str, *, reason: str,
                                     collect_method: str,
                                     detail: Optional[str] = None,
                                     quantity: Optional[int] = None) -> dict:
        """판매자가 반품을 접수한다.

        Args:
            product_order_id: 반품할 ``productOrderId``.
            reason: 반품 사유 코드(``RETURN_REASONS``). 취소 사유와 목록이 다르다.
            collect_method: 회수 방법 코드. 실제로는 ``RETURN_INDIVIDUAL`` 만 쓴다. 비우거나 다른
                값을 보내면 상품에 정해 둔 택배사가 고객 집으로 수거를 갈 수 있다.
            detail: 자세한 사유. 500자까지만 보낸다.
            quantity: 반품 수량. 없으면 전체 수량이다.
        """
        pid = _required(product_order_id, "반품할 상품주문번호가 없습니다.")
        body: dict[str, Any] = {
            "returnReason": _required(reason, "반품 사유가 없습니다."),
            "collectDeliveryMethod": _required(collect_method, "회수 방법이 없습니다."),
        }
        if detail:
            body["returnDetailedReason"] = str(detail)[:500]
        if quantity is not None:
            body["returnQuantity"] = int(quantity)
        return self._claim(pid, "claim/return/request", json_body=body)

    def approve_return_product_order(self, product_order_id: str) -> dict:
        """반품 요청을 승인한다. 환불이 확정된다. 네이버 문서에 요청 본문이 없으므로 아무것도 싣지 않는다."""
        pid = _required(product_order_id, "승인할 상품주문번호가 없습니다.")
        return self._claim(pid, "claim/return/approve")

    def reject_return_product_order(self, product_order_id: str, *, reason: str) -> dict:
        """반품 요청을 거부한다. 주문은 반품 신청 전 상태로 돌아가고, 구매자는 다시 신청할 수 있다.

        Args:
            product_order_id: 거부할 ``productOrderId``.
            reason: 거부 사유. 적은 그대로 구매자에게 간다.
        """
        pid = _required(product_order_id, "거부할 상품주문번호가 없습니다.")
        text = _required(reason, "거부 사유 문장이 없습니다.")
        return self._claim(pid, "claim/return/reject", json_body={"rejectReturnReason": text})
