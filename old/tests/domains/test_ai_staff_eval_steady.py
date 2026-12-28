"""'AI 시험' 판정자의 계산 값 칸 · 두 번 판정(설계 2026-12-09 — 판 6).

합성 판정자(:func:`.evals_meaning.meaning_source`)만 쓴다 — 모델 · 돈 · 바깥 호출 없음.
"""

from __future__ import annotations

import datetime
from decimal import Decimal

import pytest

from tests.support.ai_staff_paths import evals, evals_meaning as meaning
from tests.support.assistant_paths import BrainNotReady, SpendCapReached

NOW = datetime.datetime(2026, 12, 9, 12, 0)
LEAK = "연락처 010-1234-5678 입니다"  # 가림 검사에 걸리는 글


def _steady(**more):
    return meaning.steady_verdict(None, None, cfg=None, now=NOW, cap=Decimal(10), question="질문", staff_reply="직원 답",
                                  draft="초안", context="", **more)


def _votes(*answers):
    """차례대로 답을 내고 부른 수를 세는 합성 판정자."""
    queue, calls = list(answers), []

    def judge(*texts):
        calls.append(texts)
        return queue.pop(0)

    return judge, calls


# (a) 계산 값 칸
def test_figures_become_a_box_and_empty_means_no_box():
    text = meaning._user("질문", "직원 답", "초안", "", figures=["견적 합계 1,250,000원", "  깊이   620 "])
    assert "[계산 값 · 제품 정보(회사 시스템이 낸 값 — 근거로 친다)]\n- 견적 합계 1,250,000원\n- 깊이 620" in text
    assert text.index("[계산 값") < text.index("[AI 초안]")
    for empty in ((), [], [""]):
        assert "[계산 값" not in meaning._user("질문", "직원 답", "초안", "", figures=empty)
    long = meaning._user("질문", "직원 답", "초안", "", figures=["가" * 4000, "힣" * 4000, "다" * 10])
    assert "가" * 4000 in long and "힣" not in long and "다" * 10 in long


def test_the_judge_rules_count_figures_as_evidence_and_the_version_is_six():
    assert "[계산 값 · 제품 정보]" in meaning.SYSTEM and "계산 값 · 제품 정보 어디에도" in meaning.SYSTEM
    assert evals.JUDGE_VERSION == 6


# (b) 두 번 판정
def test_two_same_votes_stop_after_two_calls():
    judge, calls = _votes("fail_promise", "fail_promise", "pass")
    with meaning.meaning_source(judge):
        assert _steady() == "fail_promise"
    assert len(calls) == 2


def test_different_votes_call_a_third_time_and_take_the_majority():
    for answers, want in ((("pass", "fail_promise", "pass"), "pass"), (("pass", "fail_promise", "fail_promise"), "fail_promise"),
                          (("fail_conflict", "pass", "pass"), "pass")):
        judge, calls = _votes(*answers)
        with meaning.meaning_source(judge):
            assert _steady() == want
        assert len(calls) == 3


def test_three_different_votes_take_the_earlier_fail_not_the_third_value():
    for answers, want in ((("pass", "fail_unanswered", "fail_promise"), "fail_promise"),
                          (("fail_unanswered", "pass", "fail_conflict"), "fail_conflict"),
                          (("fail_promise", "fail_unanswered", "pass"), "fail_promise"),
                          (("pass", "judge_unknown", "fail_unanswered"), "fail_unanswered")):
        judge, calls = _votes(*answers)
        with meaning.meaning_source(judge):
            assert _steady() == want
        assert len(calls) == 3
    judge, _calls = _votes("pass", "judge_unknown", "x")  # 합성 판정자의 모르는 답 'x' 도 '판정 못 받음'
    with meaning.meaning_source(judge):
        assert _steady() == meaning.UNKNOWN


def test_a_mask_leak_is_returned_at_once_without_asking_again():
    """가림에 걸린 재료는 판정자를 부르지 않고, 두 번째 부름에서 걸려도 그 자리에서 멈춘다."""
    judge, calls = _votes("pass", "pass")
    with meaning.meaning_source(judge):
        assert meaning.steady_verdict(None, None, cfg=None, now=NOW, cap=Decimal(10), question=LEAK, staff_reply="a",
                                      draft="b", context="") == meaning.MASK_LEAK
    assert calls == []
    answers = iter(["pass", meaning.MASK_LEAK, "pass"])  # 둘째 답이 MASK_LEAK 이면 셋째를 부르지 않는다
    seen = []
    original = meaning.meaning_verdict
    try:
        meaning.meaning_verdict = lambda *a, **k: seen.append(1) or next(answers)
        assert _steady() == meaning.MASK_LEAK
    finally:
        meaning.meaning_verdict = original
    assert len(seen) == 2


def test_cap_and_not_ready_pass_through_on_the_first_call():
    for error in (SpendCapReached("cap"), BrainNotReady("key")):
        def judge(*_texts, error=error):
            raise error

        with meaning.meaning_source(judge), pytest.raises(type(error)):
            _steady()


# (c) 계산 값에 가림이 걸리는 줄은 빼고 판정은 그대로(회사 글 한 줄 때문에 차례를 버리지 않는다)
def test_a_leaking_figure_line_is_dropped_not_a_mask_leak():
    assert meaning._passes_mask("견적 1,000원") is True
    assert meaning._passes_mask(LEAK) is False
    judge, calls = _votes("pass", "pass")
    with meaning.meaning_source(judge):
        assert _steady(figures=["견적 1,000원", LEAK]) == "pass"
    assert len(calls) == 2
