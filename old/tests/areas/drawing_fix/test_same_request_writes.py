"""공장 요청을 찾고 · 반려하고 · 반영 완료로 적고 · 단계가 나갈 때 닫는 규칙을 옛것과 새것에 똑같이 시켜 견준다."""

from __future__ import annotations

import itertools
from typing import Any

import pytest

import foms.areas.drawing_fix.service.requests as new
import foms.services.orders.drawing_fix_requests as old
from tests.areas.drawing_fix.same_call import AT, ask, same, sheets_of

WHO = {"by_name": "홍길동", "at": AT}
TABLES: list[Any] = [
    None, "글", {}, {"requests": None}, {"requests": []}, {"requests": [None, "글", {}, {"state": "open"}]},
    {"requests": [ask(), ask("b", state="done"), ask(3, ("sheet:s1", "sheet:s0"), (2, 1), checked=True)], "log": ["글", {"act": "start"}]},
    {"requests": [ask("a", ("sheet:gone", "sheet:s0"), (9, 5), resolved=["sheet:s0"]), ask(None, ("sheet:s1",), (None,))], "log": [{"act": "x"}] * 50},
    {"requests": [ask("a", ("sheet:gone", "sheet:gone2"), (True, "3")), {"id": "b", "state": "open", "targets": None, "numbers": None}]},
    {"requests": [ask("a", [f"sheet:g{no}" for no in range(9, 0, -1)], [no * 7 for no in range(9, 0, -1)])]},
]


def test_same_names_and_words() -> None:
    """바깥에서 쓰는 이름과 글이 모두 같다."""
    assert new.__all__ == old.__all__
    names = [name for name in dir(old) if name.isupper()]
    assert len(names) > 20
    assert {name: getattr(new, name) for name in names} == {name: getattr(old, name) for name in names}
    for code, message in itertools.product(old.MESSAGES, (None, "", "따로 적은 글")):
        assert vars(new.RequestRefusal(409, code, message)) == vars(old.RequestRefusal(409, code, message))
    for raw in (None, "", "  ", " 깊이 ", 3, ["글"], b"a"):
        same(old, new, "clean_note", raw)


@pytest.mark.parametrize("table", TABLES, ids=[str(no) for no in range(len(TABLES))])
def test_finding_and_closing(table: Any) -> None:
    """요청 번호로 찾기 · 열린 요청 고르기 · 단계가 나갈 때 모두 닫기가 같다. 받은 옛 칸은 건드리지 않는다."""
    whole = [sheets_of(drawing_fix=table), {"drawing_fix": table}, None, []]
    for sd in whole:
        for rid in (None, "", "fr_a1", "a", "b", 3, "3", "없음"):
            same(old, new, "find_request", sd, rid)
        opened = same(old, new, "open_requests", sd)
        closed = same(old, new, "close_on_stage_exit", sd, to_stage="CONSTRUCTION", **WHO)
        assert len(closed) == len(opened)
    for module in (old, new):
        sd = dict(whole[0])
        before = repr(table)
        module.close_on_stage_exit(sd, to_stage="CONSTRUCTION", **WHO)
        assert repr(table) == before


@pytest.mark.parametrize("table", TABLES[6:], ids=["many", "gone", "odd", "long"])
def test_rejecting_and_checking(table: Any) -> None:
    """반려하면 남은 도면 번호를 돌려주고 기록을 남긴다. 반영 완료를 풀면 누른 사람과 때를 비운다."""
    sd = sheets_of(drawing_fix=table)
    for request in table["requests"]:
        for user_id in (None, 3):
            numbers = same(old, new, "reject_request", sd, request, note="도면대로", user_id=user_id, **WHO)
            assert numbers == same(old, new, "left_numbers", sd, request)
        for checked in (True, False):
            same(old, new, "check_request", request, checked, **WHO)
