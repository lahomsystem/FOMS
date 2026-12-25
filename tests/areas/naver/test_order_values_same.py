"""네이버 원본을 읽는 새 함수가 옛 함수와 같은 답을 주는지 견준다.

나눠 쓴 함수만 본다. 답은 칸의 차례까지 같아야 한다(주문 문서의 지문이 차례를 탄다).
"""

from __future__ import annotations

import json
import random

import pytest

from foms.areas.naver.service import axes, claim_phase, order_fields
from foms.areas.naver.service.constants import ADDON_PRODUCT_CLASS
from foms.areas.naver.service.detail import NaverMappingError as NewMappingError
from foms.services.integrations.naver_commerce import mapping as old

TODAY = "2031-01-02"
#: 갈래를 두루 지나도록 만든 원본의 수.
CASES = 400

_ADDRESSES = (
    None, {}, "글자",
    {"name": "받는이", "tel1": "010-0000-0001", "tel2": "02-000-0002", "baseAddress": "가상시 가상로 1",
     "detailedAddress": "101동 101호", "zipCode": "00001", "longitude": "127.1", "latitude": "37.1"},
    {"name": "", "tel1": "", "tel2": "02-000-0002", "baseAddress": "가상시 가상로 2", "zipCode": "00002"},
    {"name": "둘째", "tel1": "0501-000-0003", "baseAddress": "가상시 가상로 3", "detailedAddress": ""},
)
_CLAIM_STATUSES = (
    "", "CANCEL_REQUEST", "CANCEL_DONE", "CANCEL_REJECT", "RETURN_REQUEST", "COLLECTING", "COLLECT_DONE",
    "RETURN_DONE", "RETURN_REJECT", "EXCHANGE_REQUEST", "EXCHANGE_DONE", "처음보는값",
)
_COUPONS = (
    None, "글자", [], ["글자", None],
    [{"couponClassCode": "A", "couponDiscountAmount": 1005, "couponPublishNumber": "P1", "naverBurdenRatio": 50}],
    [{"couponDiscountAmount": "3000", "naverBurdenRatio": 0}, {"couponDiscountAmount": 700},
     {"couponClassCode": "B", "couponDiscountAmount": 999, "naverBurdenRatio": 100}],
)


def _maybe(rng: random.Random, values: dict, *, chance: float = 0.75) -> dict:
    """칸마다 넣거나 빼서 원본의 빈자리를 만든다."""
    return {key: rng.choice(choice) for key, choice in values.items() if rng.random() < chance}


def _claim_block(rng: random.Random) -> dict:
    return _maybe(rng, {
        "claimStatus": _CLAIM_STATUSES,
        "claimType": ("", "CANCEL", "RETURN", "EXCHANGE", "ADMIN_CANCEL"),
        "holdbackStatus": ("", None, "NOT_YET", "HOLDBACK"),
        "claimDeliveryFeePayMethod": ("", None, "환불금에서 차감", "직접 송금"),
        "collectDeliveryMethod": ("", "RETURN_INDIVIDUAL", "return_individual", "RETURN_DESIGNATED"),
        "collectCompletedDate": ("", "2031-01-03T09:00:00.000+09:00"),
        "returnCompletedDate": ("", "2031-01-04T09:00:00.000+09:00"),
        "refundExpectedDate": ("", "2031-01-05T09:00:00.000+09:00"),
        "refundStandbyStatus": ("", "환불처리완료", "환불대기", "REFUNDED"),
        "refundStandbyReason": ("", "구매확정후취소"),
        "collectAddress": _ADDRESSES,
        "returnReceiveAddress": _ADDRESSES,
        "returnReason": ("", "SIMPLE_INTENT_CHANGED"),
        "cancelReason": ("", "INTENT_CHANGED"),
        "requestChannel": ("", "구매회원"),
    })


def _claim_holder(rng: random.Random) -> dict:
    """클레임이 실려 오는 여러 꼴(이름 붙은 덩이 · 평평한 것 · 빈 것)."""
    holder = {
        key: rng.choice((None, {}, "글자", _claim_block(rng), _claim_block(rng)))
        for key in ("cancel", "returnInfo", "return", "exchange") if rng.random() < 0.4
    }
    if rng.random() < 0.2:
        holder.update(_claim_block(rng))
    return holder


def _detail(rng: random.Random, number: int) -> dict:
    product_order = _maybe(rng, {
        "productName": ("붙박이장", "수납 구성", "긴옷장", "붙박이장", "긴옷장", ""),
        "productOption": ("", "색상: 흰색 / 길이: 10자", "길이: 8자"),
        "productClass": ("", "조합형옵션상품", ADDON_PRODUCT_CLASS, ADDON_PRODUCT_CLASS),
        "quantity": (None, 0, 1, "2", 3),
        "totalPaymentAmount": (0, 1000, 1000, "250000", 990000),
        "unitPrice": (0, "1000"), "optionPrice": (0, 500), "productDiscountAmount": (0, 300),
        "expectedSettlementAmount": (0, 940000),
        "appliedCoupons": _COUPONS,
        "appliedCardPromotion": (None, "글자", {}, {"promotionName": "행사", "cardCompanyName": "가상카드",
                                                  "promotionApplyAmount": "1500"}),
        "productOrderStatus": ("PAYED", "CANCELED"),
        "shippingDueDate": ("", "2031-02-01T23:59:59.000+09:00"),
        "shippingMemo": ("", "문 앞", "전화 먼저", " 문 앞 "),
        "sellerProductCode": ("", "S1"), "productId": ("1", 2), "originalProductId": ("3",), "itemNo": ("", "9"),
        "inflowPath": ("", "검색"), "claimStatus": _CLAIM_STATUSES, "claimType": ("", "CANCEL", "RETURN"),
        "shippingAddress": _ADDRESSES[3:] * 3 + _ADDRESSES,
        "holdbackStatus": ("", "", "HOLDBACK"), "claimDeliveryFeePayMethod": ("", "", "직접 송금"),
    }, chance=0.92)
    if rng.random() < 0.95:
        product_order["productOrderId"] = f"PO-{number}"
    order = _maybe(rng, {
        "orderId": ("O-1", "O-2"), "ordererName": ("주문한이", ""), "ordererTel": ("010-0000-0009", ""),
        "paymentDate": ("2031-01-01T23:30:00.000Z", "2031-01-01T10:00:00.000+09:00", "", "읽을 수 없음"),
        "orderDate": ("2031-01-01T09:00:00.000+09:00",), "paymentMeans": ("신용카드", ""),
        "payLocationType": ("PC", "MOBILE"),
    })
    detail = {"order": order, "productOrder": product_order} if rng.random() < 0.9 else {**order, **product_order}
    if rng.random() < 0.5:
        detail.update(_claim_holder(rng))
    for key in ("currentClaim", "beforeClaim"):
        if rng.random() < 0.3:
            detail[key] = _claim_holder(rng)
    return detail


def _answer(function, *args, **kwargs) -> str:
    """답이나 예외를 칸 차례까지 드러나는 글로 바꾼다."""
    try:
        return json.dumps(function(*args, **kwargs), ensure_ascii=False)
    except (old.NaverMappingError, NewMappingError) as exc:
        return f"예외 {exc}"


def _groups() -> list[list[dict]]:
    rng = random.Random(20)
    return [[_detail(rng, number) for number in range(rng.choice((1, 1, 2, 3, 5)))] for _ in range(CASES)]


GROUPS = _groups()
SINGLES = [detail for group in GROUPS for detail in group]

_ONE_DETAIL = [
    (axes.extract_return_axis, old.extract_return_axis),
    (claim_phase.extract_claim_holdback, old.extract_claim_holdback),
    (order_fields.build_payment_info, old.build_payment_info),
    (order_fields.build_structured_data, old.build_structured_data),
]


@pytest.mark.parametrize(("new", "old_function"), _ONE_DETAIL, ids=lambda f: f.__name__)
def test_same_answer_for_one_detail(new, old_function):
    answers = [_answer(old_function, detail) for detail in SINGLES]
    assert [_answer(new, detail) for detail in SINGLES] == answers
    assert len(set(answers)) > 20, "원본이 한 갈래만 지난다"


@pytest.mark.parametrize("function", ["extract_return_axis", "extract_claim_holdback"])
@pytest.mark.parametrize("not_detail", [None, "글자", [], {}])
def test_same_answer_when_detail_is_missing(function, not_detail):
    new = getattr(axes, function, None) or getattr(claim_phase, function)
    assert _answer(new, not_detail) == _answer(getattr(old, function), not_detail)


def test_group_becomes_the_same_order():
    answers = [_answer(old.map_group, group, today=TODAY) for group in GROUPS]
    assert [_answer(order_fields.map_group, group, today=TODAY) for group in GROUPS] == answers
    made = [answer for answer in answers if not answer.startswith("예외")]
    assert len(made) > 100, "주문이 되는 묶음이 너무 적다"
    assert len(made) < len(answers), "막히는 묶음이 하나도 없다"


def test_empty_group_is_refused_the_same_way():
    assert _answer(order_fields.map_group, [], today=TODAY) == _answer(old.map_group, [], today=TODAY)
