"""승인을 청한 답에, 우리 주문에 없는 상품주문번호를 거절했다는 말이 섞여 온 경우.

승인은 환불을 확정하는 일이라 되돌릴 수 없다. 모르는 번호 때문에 멈추면 앞에서 환불된 제품의 승인 기록까지 사라지고,
누구를 거절했는지 모르는데 승인됐다고 적으면 환불되지 않은 제품이 화면에서 끝난 일로 보인다.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, NamedTuple

import pytest

from db import db_session
from foms.services.integrations.naver_commerce import fulfillment
from tests.services.integrations.test_naver_claim_approve import _CancelClient, _link, _state
from tests.services.integrations.test_naver_return_approve import _ApproveClient

UNKNOWN = {"productOrderId": "모르는 번호", "message": "처리할 수 없음"}


class Press(NamedTuple):
    """승인을 청하는 단추 하나. ``claim`` 은 누르기 전 상태, ``part`` 는 결과를 적는 칸이다."""

    claim: str
    part: str
    naver: Callable[[], Any]
    asks: str
    go: Callable[[Any, int], dict[str, Any]]


PRESSES = {
    "취소 승인": Press("CANCEL_REQUEST", "cancel", _CancelClient, "approve_cancel_product_order", lambda naver, link_id: (
        fulfillment.approve_cancel(db_session, naver, link_id=link_id, actor_user_id=7))),
    "반품 승인": Press("RETURN_REQUEST", "return", _ApproveClient, "approve_return_product_order", lambda naver, link_id: (
        fulfillment.approve_return(db_session, naver, link_id=link_id, actor_user_id=7))),
    "반품을 접수하면서 승인": Press("", "return", _ApproveClient, "approve_return_product_order", lambda naver, link_id: (
        fulfillment.request_return(db_session, naver, link_id=link_id, reason="COLOR_AND_SIZE", actor_user_id=7,
                                   approve=True))),
}

NOT_CONFIRMED = {
    "성공 목록이 비어 있음": (
        {"successProductOrderIds": [], "failProductOrderInfos": [UNKNOWN]},
        "네이버가 성공 목록에 넣지 않았습니다. 사유: 처리할 수 없음"),
    "성공 목록이 없음": (
        {"failProductOrderInfos": [UNKNOWN]},
        "네이버가 실패를 알렸으나 우리 주문에 없는 번호입니다: 처리할 수 없음 "
        "— 다시 보내기 전에 판매자센터에서 처리 상태를 확인하세요."),
}


class Household:
    """한 집의 제품 둘. 앞 제품은 네이버가 받아 주고, 뒤 제품을 청하면 정해 둔 답이 온다."""

    def __init__(self, press: Press, answer: Callable[[str], dict[str, Any]]):
        sent = {"fulfillment": {"dispatched_at": "2026-09-11T01:00:00"}}
        self.press, self.naver = press, press.naver()
        self.refunded = _link(claim=press.claim, state=sent)
        self.odd = _link(claim=press.claim, state=sent, order_no=self.refunded.external_order_no)
        self.asked: list[str] = []
        accept, odd = getattr(self.naver, press.asks), self.odd.external_id

        def ask(pid: str) -> dict[str, Any]:
            self.asked.append(pid)
            return {"data": answer(pid)} if pid == odd else accept(pid)

        setattr(self.naver, press.asks, ask)

    def go(self) -> dict[str, Any]:
        return self.press.go(self.naver, int(self.refunded.id))

    def written(self) -> tuple[dict[str, Any], dict[str, Any]]:
        """DB 에 남은 (앞 제품, 뒤 제품)의 승인 칸. 워커는 오류가 나도 여기까지 적은 것을 저장한다."""
        db_session.commit()
        return _state(self.refunded.id, self.press.part), _state(self.odd.id, self.press.part)


@pytest.mark.parametrize("shape", NOT_CONFIRMED)
@pytest.mark.parametrize("name", PRESSES)
def test_only_the_product_naver_accepted_is_written_as_approved(app, name, shape) -> None:
    answer, reason = NOT_CONFIRMED[shape]
    home = Household(PRESSES[name], lambda _pid: answer)

    with pytest.raises(fulfillment.FulfillmentError) as error:
        home.go()
    refunded, odd = home.written()

    assert home.asked == [home.refunded.external_id, home.odd.external_id]
    assert refunded.get("approved_at"), "네이버가 환불한 제품의 승인 기록이 사라졌다"
    assert not odd.get("approved_at"), "네이버가 받았다고 하지 않은 제품을 승인됐다고 적었다"
    assert odd["approve_skipped_reason"] == f"승인 실패: {reason}"
    assert reason in str(error.value) and home.odd.external_id in str(error.value)
    assert home.refunded.external_id not in str(error.value)


@pytest.mark.parametrize("name", PRESSES)
def test_product_named_as_accepted_is_approved(app, name) -> None:
    """성공이라고 적혀 왔으면 모르는 번호의 거절이 함께 있어도 승인된 것이다."""
    home = Household(PRESSES[name], lambda pid: {"successProductOrderIds": [pid], "failProductOrderInfos": [UNKNOWN]})

    done = home.go()

    assert done["approved"] == [home.refunded.external_id, home.odd.external_id]
    assert all(state.get("approved_at") and not state.get("approve_skipped_reason") for state in home.written())
