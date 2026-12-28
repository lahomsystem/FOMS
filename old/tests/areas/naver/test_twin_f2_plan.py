"""취소와 반품으로 보낼 대상을 미리 보여 주는 값을 옛 코드와 견준다."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from models import ExternalOrderLink
from tests.areas.naver.test_twin_f2 import (
    ADDON,
    BODY,
    CLAIMED,
    OLD,
    PARTIAL,
    SENT,
    SENT_AT,
    SWAPPING,
    _plant,
    _row,
)
from tests.support.naver_twin import fresh, pair, same_answer

# ---- 보낼 대상 미리 보기 ----

PLANNED = [
    [BODY, ADDON], [CLAIMED, BODY, ADDON], [_row(SENT), _row(SENT, addon=True), _row(sent=SENT_AT)],
    [_row(PARTIAL), _row(SENT, returned=True), _row(SENT), ADDON], [BODY, _row(SENT, addon=True)],
    [_row(SENT), ADDON, _row(SENT, addon=True, claim="RETURN_REQUEST")], [_row(goods=None), _row(PARTIAL, addon=True)],
    [_row(SENT, claim="CANCEL_DONE"), _row(PARTIAL, claim="EXCHANGE_REQUEST"), SWAPPING],
    [_row(PARTIAL), _row(SENT, returned=True)], [_row(SENT, addon=True), ADDON],
]
PICKS: list[Any] = [None, [], ["", None], ["집-0"], ["집-1", " 집-0 ", "집-1"], ["집-2", "집-0"], ["집-1"],
                    ["집-0", "없음", "집-1", "또 없음"]]


@pytest.mark.parametrize("action", ["cancel", "return"])
@pytest.mark.parametrize("house", range(len(PLANNED)))
def test_보낼_대상을_미리_보여_준다(twin, house, action) -> None:
    rows = _plant("집", PLANNED[house])

    def each(function: Callable) -> Callable:
        return lambda given: [function(given, action=action, product_order_ids=picked) for picked in PICKS]

    old, new = pair(OLD + "plan_claim_scope")
    plans = twin.same((each(old), each(new)), rows).result

    assert all(plan["ok"] == (not plan["message"]) for plan in plans)
    assert plans[-1]["unknown"][-1] == "또 없음" and plans[1]["message"] == plans[2]["message"] == "대상 상품주문을 고르세요."
    if (house, action) == (0, "cancel"):
        assert plans[3]["todo"] == ["집-1", "집-0"] and plans[3]["auto_added"] == ["집-1"]
        assert [row["external_id"] for row in plans[3]["rows"]] == ["집-1", "집-0"]
    if (house, action) == (4, "cancel"):
        assert plans[3]["gap"] == ["집-1"] and "먼저 처리하라고" in plans[3]["message"]


def test_줄마다_보낼_수_없는_까닭(twin) -> None:
    rows = _plant("집", [BODY, _row(SENT), _row(PARTIAL), CLAIMED, _row(SENT, returned=True), _row(SENT, claim="RETURN_DONE")])

    def each(function: Callable) -> Callable:
        return lambda given: [[function(row, action)[1] for row in given] for action in ("cancel", "return")]

    old, new = pair(OLD + "_claim_row_reason")
    assert twin.same((each(old), each(new)), rows).result == [
        ["", "dispatched", "canceled_ours", "claim", "dispatched", "dispatched"],
        ["not_dispatched", "", "not_dispatched", "not_dispatched", "return_requested", "claim"]]


def test_아직_저장하지_않은_줄과_모르는_일() -> None:
    unsaved = fresh(lambda _side: ExternalOrderLink(channel="NAVER", external_id="집-0", external_order_no="집"))
    plan = same_answer(OLD + "plan_claim_scope", [unsaved], action="cancel", product_order_ids=None).result
    assert plan["rows"][0]["link_id"] == 0 and plan["todo"] == ["집-0"]
    same_answer(OLD + "plan_claim_scope", [], action="confirm", product_order_ids=None, error="ValueError")
    assert same_answer(OLD + "_normalize_product_order_ids", [1, " 1", "", None, 0, "2"]).result == ["1", "0", "2"]
