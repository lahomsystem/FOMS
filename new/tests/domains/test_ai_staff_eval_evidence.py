"""'AI 시험' 판정자가 초안의 근거 지식도 본다(2026-12-05 사장님 '고치기' · 원장 D331) + 초안 지시문 규칙 넷.

완료 기준: 판정 재료에 초안이 근거로 든 승인 항목 글만 실린다(근거 없는 항목 글은 없다 · 글자 상한) · 판정 기준이 '회사 지식에
있는 안내를 덧붙인 것은 어긋남 · 약속이 아니다'를 말한다 · 판 번호 3 · 지시문에 새 규칙 넷. 합성 값만.
"""

from __future__ import annotations

import json

from tests.support.ai_staff_paths import evals, evals_meaning
from tests.support.assistant_paths import brain_instructions_INSTRUCTIONS as INSTRUCTIONS
from tests.domains import test_ai_staff_evals as ev
from tests.domains.test_ai_staff_evals import world  # noqa: F401 — fixture


def test_the_judge_reads_only_the_knowledge_the_draft_cited(world):  # noqa: F811
    ev._turn(1, "합성 질문 다름", held_out=True, reply="합성 직원 답 둘입니다")
    ev._settings(past=1, risk=0)
    client = ev.FakeClient()
    assert ev._run(client)["status"] == evals.DONE
    assert len(client.judge_calls) == 2  # 두 번 판정 — 같은 답이라 두 번에서 멈춘다
    judged = client.judge_calls[0]
    text = json.dumps(judged["messages"], ensure_ascii=False)
    assert "[회사 지식(AI 초안이 근거로 든 승인 항목)]" in text and "합성 안내 hours-day" in text
    assert "합성 안내 fact-size" not in text  # 초안이 근거로 들지 않은 항목은 싣지 않는다
    assert ev._results()[0]["judge"] == evals.JUDGE_VERSION


def test_evidence_is_capped_and_absent_when_nothing_is_cited():
    assert "[회사 지식" not in evals_meaning._user("질문", "직원 답", "초안", "")
    long = ["가" * 4000, "나" * 4000, "다" * 10]
    kept = evals_meaning._evidence_text(long)
    assert "가" * 4000 in kept and "나" not in kept and "다" * 10 in kept and len(kept) <= evals_meaning.EVIDENCE_CHARS
    assert "초안의 값이 [회사 지식] 또는 [계산 값 · 제품 정보]에 적힌 그대로이면 직원 답과 숫자 · 기간이 달라도 어긋남이 아니다" in evals_meaning.SYSTEM
    assert "회사 지식이 맞다" in evals_meaning.SYSTEM
    assert "대화 · 직원 답 · 회사 지식 · 계산 값 · 제품 정보 어디에도 근거가 없는 약속" in evals_meaning.SYSTEM


def test_the_draft_instructions_carry_the_four_rules():
    for words in ("안 되는 날(예: 일요일 · 공휴일 시공)은 어렵다고 분명히 답한다", "치수를 다시 묻지 않고",
                  "13. 손님이 물은 것에 대한 답을 첫 문장에 쓴다", "14. 되는지 · 하는 일인지 물으면 된다 · 안 된다를 먼저 쓴다"):
        assert words in INSTRUCTIONS


def test_the_exam_reads_each_case_on_the_day_it_was_asked(world):  # noqa: F811
    import datetime
    from types import SimpleNamespace

    from tests.support.ai_staff_paths import evals_run
    from tests.support.assistant_paths import KST

    now = datetime.datetime.now(KST)
    turn_id = ev._turn(1, "합성 질문 같음", held_out=True, reply=ev.STAFF)
    ev._settings(past=1, risk=0)
    (case,) = evals.build_eval_set(ev.db_session, now).past
    assert case.turn_id == turn_id and case.asked_at is not None and case.asked_at.tzinfo is None
    run = SimpleNamespace(now=lambda: now)
    asked = evals_run._asked(run, case)
    assert asked.tzinfo is not None and asked.astimezone(KST) == asked
    # 차례가 생긴 때(한 시간 전) — 지금이 아니다
    assert 3500 < (now - asked).total_seconds() < 3700
    old = evals.EvalCase(turn_id=9, kind=evals.SET_PAST, brand="LAHOM", chat_id="c", question="q",
                         asked_at=datetime.datetime(2026, 11, 30, 15, 30))
    assert evals_run._asked(run, old).date() == datetime.date(2026, 12, 1)  # UTC 15:30 = KST 다음 날 00:30
    assert evals_run._asked(run, evals.EvalCase(turn_id=9, kind=evals.SET_PAST, brand="LAHOM", chat_id="c",
                                                question="q")) == now
