"""여러 제품의 취소를 한꺼번에 승인하는데, 그사이 상태가 바뀐 제품이 섞여 있는 경우.

승인은 환불을 확정하는 일이라 되돌릴 수 없다. 네이버가 받아 준 제품은 다른 제품이 어떻게 되든 우리 DB 에 승인한 것으로
남아야 한다. 남지 않으면 돈은 나갔는데 화면에는 승인하지 못한 취소로 보인다.
"""

from __future__ import annotations

from typing import NamedTuple

import pytest

from db import db_session
from foms.services.integrations.naver_commerce import fulfillment
from foms.services.jobs import tasks
from tests.services.integrations.test_naver_claim_approve import _CancelClient, _link, _state

REFUSED = "HTTP 400 처리할 수 없는 상품주문입니다"


class Household(NamedTuple):
    """취소를 함께 요청한 제품 셋. 값은 연결 줄 번호다."""

    approved: int
    withdrawn: int
    refused: int


class Naver(_CancelClient):
    """한 제품은 받아 주고, 한 제품은 구매자가 취소를 거둔 뒤라 답하고, 한 제품은 거절한다."""

    def __init__(self, *, approved: str, withdrawn: str, refused: str):
        super().__init__(fresh={withdrawn: "CANCEL_REJECT"})
        self.approved, self.withdrawn, self.refused = approved, withdrawn, refused

    def approve_cancel_product_order(self, product_order_id):
        self.fail = REFUSED if product_order_id == self.refused else ""
        return super().approve_cancel_product_order(product_order_id)

    def times_sent(self) -> list[int]:
        """승인한 제품 · 상태가 바뀐 제품 · 거절당한 제품에 승인을 보낸 횟수."""
        return [self.calls.count(pid) for pid in (self.approved, self.withdrawn, self.refused)]


def make_household() -> tuple[Household, Naver]:
    """제품 셋과, 그 셋에 저마다 다르게 답하는 네이버를 만든다."""
    approved = _link()
    withdrawn, refused = (_link(order_no=approved.external_order_no) for _ in range(2))
    naver = Naver(approved=approved.external_id, withdrawn=withdrawn.external_id, refused=refused.external_id)
    return Household(int(approved.id), int(withdrawn.id), int(refused.id)), naver


def assert_each_product_keeps_its_own_result(home: Household) -> None:
    """승인된 제품은 승인으로, 나머지 둘은 저마다의 까닭으로 남았는지 DB 를 다시 읽어 본다."""
    approved = _state(home.approved, "cancel")
    assert approved.get("approved_at"), "네이버가 환불한 제품의 승인 기록이 사라졌다"
    assert approved.get("approve_skipped_reason") == ""
    assert not _state(home.approved, "fulfillment").get("last_error")

    withdrawn = _state(home.withdrawn, "cancel")
    assert not withdrawn.get("approved_at")
    assert withdrawn["approve_skipped_reason"].startswith("취소 승인 호출을 보낼 수 있는 상태가 아닙니다")
    assert "CANCEL_REJECT" in _state(home.withdrawn, "fulfillment")["last_error"]

    refused = _state(home.refused, "cancel")
    assert not refused.get("approved_at")
    assert refused["approve_skipped_reason"] == f"승인 실패: {REFUSED}"
    assert _state(home.refused, "fulfillment")["last_error"] == REFUSED


def test_approved_product_stays_approved_when_another_changed_meanwhile(app) -> None:
    home, naver = make_household()

    with pytest.raises(fulfillment.FulfillmentError) as error:
        fulfillment.approve_cancel(db_session, naver, link_id=home.approved, actor_user_id=1)
    db_session.commit()

    assert naver.times_sent() == [1, 0, 1]
    assert "CANCEL_REJECT" in str(error.value) and REFUSED in str(error.value)
    assert_each_product_keeps_its_own_result(home)


def test_worker_saves_the_approval_before_it_reports_the_failure(app, monkeypatch) -> None:
    home, naver = make_household()
    monkeypatch.setattr("foms.services.integrations.naver_commerce.client.NaverCommerceClient", lambda *a, **k: naver)

    with pytest.raises(fulfillment.FulfillmentError):
        tasks.run_naver_fulfillment_task(home.approved, "cancel-approve", 1)

    assert_each_product_keeps_its_own_result(home)


def test_pressing_again_does_not_send_the_approved_product_twice(app) -> None:
    home, naver = make_household()
    for _ in range(2):
        with pytest.raises(fulfillment.FulfillmentError):
            fulfillment.approve_cancel(db_session, naver, link_id=home.approved, actor_user_id=1)
        db_session.commit()

    assert naver.times_sent() == [1, 0, 2]
