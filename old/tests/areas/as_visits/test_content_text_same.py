"""공장 · 접수 화면에 보일 AS 내용 글이 옛 함수와 같은지 본다."""

from __future__ import annotations

import copy
import itertools
from typing import Any

import pytest

from foms.areas.as_visits.service import content_text
from foms.services.orders import as_content_text as old_text

TEXTS = [
    None, "", " ", "문짝 교체", "출장비 5만원 입금", "문짝 교체 5만 5천 원 입금 완료", "문짝 교체비용 3만 원", "비용 안내",
    "문짝 교체, 5만원 받기로 함, 서랍 레일 조정", "문짝 교체 / 유상 청구 / 경첩 수리", "12/18 문짝 교체 3만원", "1. 문짝 교체 2. 잔금 확인",
    "문짝 교체(5만원)", "문짝 교체(12/18 출장비)", "문짝 (경첩 수리 2만원 입금)", "문짝 교체(안쪽)", "(5만원) 문짝 교체 3만원",
    "원판 3 원판 교체", "선반 800*2000 교체", "950,820 상판", "4월 8일", "2026-04-08", "4/8(수)", "수요일 방문", "4/8 문짝",
    "홍길동 123456789012 계좌 문짝", "홍길동 010-0000-0000 입금 문짝", "₩30000 문짝 조정", "3만원\n문짝 교체\n\n잔금 2만",
    "<p>문짝 <b>교체</b></p><p>5만원 입금</p>", "&lt;문짝&gt; 교체", "카드로 결제 문짝", "문짝 유상 3만", "문짝 무상", "3 만 문짝", "3천 원 문짝",
    "문짝·경첩 3만원", "문짝.  서랍 3만원", "총 10만원 받음 문짝 수리 완료",
    "문짝 교체 / 경첩 수리", "문짝(경첩 3만원 입금) / 서랍 수리", "문짝 교체(안쪽), 5만원 입금", "문짝 교체 ,  3만원 입금 / 경첩 수리  ", "  서랍 조정  \n \n 문짝 3만원 입금 ", "안내비용 3만원 문짝",
    "문짝 안내비용 3만원", "4/8 5만원 ~ 3만원", "3만원. 문짝 교체.", "4/8, (수)",
]


def answers(module: Any, sd: Any) -> list[Any]:
    """주문 하나로 만든 세 가지 글."""
    return [getattr(module, name)(copy.deepcopy(sd))
            for name in ("current_as_content_text", "as_factory_text", "as_reception_text")]


@pytest.mark.parametrize("text", TEXTS)
def test_without_money(text):
    if text is not None:
        assert content_text.without_money(text) == old_text.without_money(text)
    for where in ("reception", "memo", "as_content"):
        line = {"id": "a", "type": where, "text": text, "ts": "2026-04-01T00:00:00"}
        shipment = {"as_content": text} if where == "as_content" else {"as_log": [line]}
        assert answers(content_text, {"shipment": shipment}) == answers(old_text, {"shipment": shipment})


def note(name: str, kind: str, text: Any, case: str | None, ts: str | None, **more: Any) -> dict[str, Any]:
    return {"id": name, "type": kind, "text": text, "cycle_id": case, "ts": ts, **more}


EARLY, LATE = "2026-04-01T00:00:00", "2026-04-03T00:00:00"
LOGS = {
    "없음": None,
    "목록이 아님": {"a": 1},
    "접수만": [note("r", "reception", "<p>문짝 교체 3만원</p>", "c1", EARLY)],
    "날짜뿐인 접수와 메모": [note("r", "reception", "4월 8일", "c1", EARLY), note("a", "memo", "서랍 수리", "c1", EARLY),
                    note("b", "memo", "2만원 입금", "c1", LATE)],
    "같은 때 메모": [note("a", "memo", "서랍 수리", "c1", LATE), note("b", "memo", "문짝 수리", "c1", LATE)],
    "다른 건 메모": [note("a", "memo", "서랍 수리", None, EARLY), note("b", "memo", "문짝 수리", "c0", LATE)],
    "지운 메모와 옛 글": [note("a", "memo", "서랍 수리", "c1", None), note("b", "memo", "문짝 수리", "c1", LATE, deleted=True),
                  note("c", "memo", "경첩 수리", "c1", LATE, legacy=True), "글"],
    "때가 뒤섞인 메모": [note("a", "memo", "서랍 수리", "c1", LATE), note("b", "memo", "문짝 수리", "c1", EARLY),
                  note("c", "memo", "경첩 수리", "c1", None)],
    "시스템 글": [note("a", "system", "문짝 수리", "c1", LATE)],
}
CASES: dict[str, Any] = {
    "건 없음": {},
    "접수한 건": {"as_lifecycle": {"current_cycle_id": "c1", "cycles": [{"cycle_id": "c1"}]}},
    "옛 주문에서 이은 건": {"as_lifecycle": {"current_cycle_id": "c1", "cycles": [{"cycle_id": "c1", "origin": "LEGACY_BRIDGE"}]}},
}


@pytest.mark.parametrize(("log", "case", "before"), itertools.product(LOGS, CASES, [None, "<p>선반 처짐</p>", "4/8", "3만원 입금"]))
def test_which_line_is_shown(log, case, before):
    sd = {**CASES[case], "shipment": {"as_log": LOGS[log], "as_content": before}}
    assert answers(content_text, sd) == answers(old_text, sd)


def test_newest_useful_memo_wins():
    sd = {**CASES["접수한 건"], "shipment": {"as_log": LOGS["날짜뿐인 접수와 메모"]}}
    assert answers(content_text, sd) == ["2만원 입금", "서랍 수리", "4월 8일"]
    assert content_text.without_money("문짝 교체 5만 5천 원 입금 완료") == "문짝 교체"


def test_newest_memo_is_read_first():
    for name, answer in (("같은 때 메모", "문짝 수리"), ("때가 뒤섞인 메모", "서랍 수리")):
        assert content_text.as_factory_text({**CASES["접수한 건"], "shipment": {"as_log": LOGS[name]}}) == answer


@pytest.mark.parametrize("sd", [{}, {"shipment": None}, {"shipment": {}}])
def test_empty_order(sd):
    assert answers(content_text, sd) == answers(old_text, sd) == ["", "", ""]
