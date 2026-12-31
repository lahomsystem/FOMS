"""승인 · 거부에 앞서 네이버에 다시 물은 상태를 읽는 코드를 옛 코드와 견준다."""

from __future__ import annotations

import functools
from collections.abc import Callable
from datetime import datetime
from typing import Any

import pytest

from models import ExternalOrderLink
from tests.areas.naver.test_twin_f3 import HELD, LONG, OLD, SENT, _detail, _plant, _row
from tests.support.naver_twin import DB, pair, same_answer


class _Asked:
    """상태를 다시 물으면 정해진 답을 주는 클라이언트."""

    def __init__(self, found: Any) -> None:
        self.found = found

    def get_product_orders(self, _pids: list[str]) -> Any:
        if isinstance(self.found, Exception):
            raise self.found
        return self.found


FOUND = [None, [], ConnectionError("끊어짐"), RuntimeError(LONG),
         ["깨진 줄", {}, _detail("1", "cancel_request", "CANCEL"), _detail("2", "CANCEL_DONE", "CANCEL"), _detail("9", "CANCELING")],
         [_detail("1", ""), _detail("2", "RETURN_REQUEST")]]


@pytest.mark.parametrize("found", FOUND)
def test_지금_상태로_다시_가린다(found) -> None:
    asked = _Asked(found)
    failures = {"2": "거절", "1": "거절", "3": "거절"}
    fresh = same_answer(OLD + "fresh_claim_statuses", asked, ["1", "2", "3"]).result
    assert bool(fresh[1]) is isinstance(found, Exception) and len(fresh[1]) <= 500
    same_answer(OLD + "_buyer_claim_superseded", asked, failures)
    for allowed in (("CANCEL_REQUEST",), ("RETURN_REQUEST", "CANCEL_DONE")):
        guards = tuple(functools.partial(guard, what="취소 승인") for guard in pair(OLD + "_stale_scope_guard"))
        blocked = same_answer(guards, asked, list(failures), allowed).result
        assert "3" in blocked


@pytest.mark.parametrize("found", [None, ["깨진 줄", None], [HELD, 3]])
def test_승인_전에_읽은_답이_깨져도_멈추지_않는다(twin, found) -> None:
    row = _plant("보류", [_row(SENT)])[0]

    def ask(function: Callable) -> Callable:
        return lambda session, at: function(
            _Asked(found), {"보류-0": session.get(ExternalOrderLink, at)}, ["보류-0"],
            stamp=datetime(2026, 9, 15), actor_user_id=7, link_id=at)

    old, new = pair(OLD + "_approve_returns")
    assert twin.same((ask(old), ask(new)), DB, row.id).result == []
    assert row.triage_state["return"]["approve_skipped_reason"]


def test_물을_것이_없으면_묻지_않는다() -> None:
    asked = _Asked(AssertionError("불렀다"))
    assert same_answer(OLD + "fresh_claim_statuses", asked, []).result == ({}, "")
    assert same_answer(OLD + "_buyer_claim_superseded", asked, {}).result == {}
