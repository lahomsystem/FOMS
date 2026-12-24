"""정산 구역이 주고받는 값의 모양."""

from __future__ import annotations

from typing import Any, Literal, TypedDict

__all__ = ["AgingCode", "DeductionEntry", "DocSpec", "OrderMoney", "ReceiptState"]

#: 주문 문서에서 남길 자리. 키마다 그 아래에서 남길 자리를 적고, `None` 이면 통째로 남긴다.
DocSpec = dict[str, Any]

#: 공제 한 건의 (부서 코드, 공제한 금액). 금액은 0 이상이다.
DeductionEntry = tuple[str, int]

#: 못 받은 돈이 며칠 밀렸는지 나눈 칸.
AgingCode = Literal["LE7", "D8_30", "D31_60", "D61_90", "D91_PLUS"]

#: 현금영수증 상태. 발행함 · 요청받음 · 없음.
ReceiptState = Literal["issued", "requested", "none"]


class OrderMoney(TypedDict):
    """주문 한 건의 돈. `None` 은 아직 모르는 금액이고 0원과 다르다.

    Attributes:
        shipping_price: 출고가. 할인까지 뺀 값이다.
        deposit: 예약금.
        balance: 아직 받을 돈. 0 아래로 내려가지 않는다.
        overpaid: 출고가보다 더 받은 돈. 출고가를 모르면 0 이다.
    """

    shipping_price: int | None
    deposit: int | None
    balance: int | None
    overpaid: int
