"""네이버 원본에서 창의 상품 한 줄을 뽑는 일이 옛 코드와 같은지 견준다."""

from __future__ import annotations

import copy
import itertools
from types import SimpleNamespace
from typing import Any

import pytest

from foms.areas.naver.service.detail import NaverMappingError
from foms.areas.naver_dock.service.dock_rows import _row_source
from tests.areas.naver.samples import runner
from tests.support.naver_twin import DB, same_answer

SOURCE = "dock:_row_source"
CLAIMS = [(None, None), ("CANCEL_DONE", "CANCEL"), ("CANCEL_REQUEST", "CANCEL"), ("CANCEL_REJECT", "CANCEL"),
          ("RETURN_DONE", "RETURN"), ("COLLECTING", "RETURN"), ("RETURN_REJECT", "RETURN"),
          ("EXCHANGE_DONE", "EXCHANGE")]
OURS = {"couponClassCode": "NMP_PRD_DCNT", "couponDiscountAmount": 12000, "naverBurdenRatio": 0}
SHARED = {"couponClassCode": "NMP_PRD_DCNT", "couponDiscountAmount": 3000, "naverBurdenRatio": 40}
UNKNOWN = {"couponClassCode": "모르는 종류", "couponDiscountAmount": 7000, "naverBurdenRatio": None}
COUPONS = [None, [], [OURS], [SHARED], [UNKNOWN], [OURS, UNKNOWN], [OURS, SHARED, UNKNOWN], ["글자", OURS]]


def _snapshot(*, status: Any = None, kind: Any = None, coupons: Any = None, **item: Any) -> dict[str, Any]:
    """칸마다 값이 서로 다른 원본. 칸이 뒤바뀌면 바로 드러난다."""
    product = {"productOrderId": "P-1", "productName": " 보기 붙박이장 ", "productOption": "사이즈: 180 / 색상: 오크",
               "quantity": 2, "totalPaymentAmount": 250000, "productClass": "조합형옵션상품",
               "sellerProductCode": "S-1", "shippingMemo": "문 앞", "productDiscountAmount": 1000,
               "claimStatus": status, "claimType": kind, "appliedCoupons": coupons,
               "shippingAddress": {"name": "홍길동", "tel1": "01000000000", "tel2": "0299990000"}}
    return {"order": {"orderId": "N-1", "ordererName": "이영희", "paymentMeans": "신용카드",
                      "paymentDate": "2026-09-10T11:22:33.000+09:00"},
            "productOrder": {**product, **item}}


def _same(snapshots: list[Any]) -> list[Any]:
    """원본들을 옛 함수와 새 함수에 넣어 견주고, 새 함수의 답을 준다."""
    def ask(snapshot: Any) -> Any:
        return lambda function, _session: function(SimpleNamespace(id=7, raw_snapshot=copy.deepcopy(snapshot)))
    return same_answer(runner(SOURCE, [ask(one) for one in snapshots]), None).result


def test_취소와_쿠폰이_있는_상품_줄이_같다() -> None:
    cases = [_snapshot(status=status, kind=kind, coupons=coupons)
             for (status, kind), coupons in itertools.product(CLAIMS, COUPONS)]
    seen = _same(cases)
    assert all(isinstance(one, dict) and one["coupon_known"] for one in seen)
    assert {one["claim_money_back"] for one in seen} == {True, False}
    assert len({one["claim_phase"] for one in seen}) >= 3 and len({one["claim_kind"] for one in seen}) >= 3
    assert {one["coupon_count"] for one in seen} == {0, 1, 2, 3}
    assert {one["discount"] - one["coupon_discount"] for one in seen} == {1000}
    assert len({one["coupon_seller_burden"] for one in seen}) >= 3
    assert seen[0]["paid_at"] == "2026-09-10T11:22"


def test_수량과_금액이_정수가_아닌_상품_줄도_같다() -> None:
    odd = [None, 0, 1, 2.5, "3", True, []]
    seen = _same([_snapshot(quantity=quantity, totalPaymentAmount=amount) for quantity, amount in zip(odd, odd[::-1])])
    assert [one["quantity"] for one in seen] == [None, 0, 1, None, None, 1, None]
    assert [one["amount"] for one in seen] == [None, 1, None, None, 1, 0, None]


def test_받는_사람이나_상품_글이_비어도_같다() -> None:
    bare = [_snapshot(shippingAddress=address, productName=name, productOption=None, productClass=None)
            for address, name in [(None, None), ({}, ""), ({"name": " 김철수 "}, "보기장"), ({"tel2": None}, 5)]]
    seen = _same([*bare, {"productOrder": _snapshot()["productOrder"]}, {"order": None, **_snapshot()}])
    assert all(isinstance(one, dict) for one in seen)
    assert {one["recipient_name"] for one in seen} == {"", "김철수", "홍길동"}


def test_원본이_없으면_빈_값을_주고_줄마다_새로_만든다() -> None:
    seen = _same([None, {}, [], "글자"])
    assert all(one == seen[0] for one in seen) and seen[0]["coupon_known"] is False and seen[0]["quantity"] is None
    one, other = (_row_source(SimpleNamespace(id=7, raw_snapshot=None)) for _ in range(2))
    one["coupons"].append("덧붙임")
    assert other["coupons"] == []


@pytest.mark.parametrize(("error", "kept"), [
    (NaverMappingError, True), (ValueError, True), (TypeError, True), (AttributeError, True), (KeyError, True),
    (RuntimeError, False),
])
def test_원본을_읽다_오류가_나면_그_줄만_비우고_기록을_남긴다(twin, caplog, error: type[Exception], kept: bool) -> None:
    def fail(_snapshot: Any) -> Any:
        raise error("깨진 원본")

    twin.swap("mapping:extract_claim", fail)
    link = SimpleNamespace(id=7, raw_snapshot=_snapshot())
    seen = twin.same(runner(SOURCE, [lambda function, _session: function(link)]), DB).result[0]
    said = {name: [(row.name, row.levelname, row.getMessage()) for row in caplog.records if row.filename == name]
            for name in ("dock.py", "dock_rows.py")}
    assert said["dock.py"] == said["dock_rows.py"] and len(said["dock_rows.py"]) == int(kept)
    if kept:
        assert seen["coupon_known"] is False and seen["product_name"] == ""
    else:
        assert seen == ["RuntimeError", "깨진 원본"]
