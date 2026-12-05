"""'AI 시험' 판정자가 초안의 근거 지식도 본다(2026-12-05 사장님 '고치기' · 원장 D331) + 초안 지시문 규칙 넷.

완료 기준: 판정 재료에 초안이 근거로 든 승인 항목 글만 실린다(근거 없는 항목 글은 없다 · 글자 상한) · 판정 기준이 '회사 지식에
있는 안내를 덧붙인 것은 어긋남 · 약속이 아니다'를 말한다 · 판 번호 3 · 지시문에 새 규칙 넷. 합성 값만.
"""

from __future__ import annotations

import json

from foms.services.ai_staff import evals, evals_meaning
from foms.services.cs_agent.brain_instructions import INSTRUCTIONS
from tests.domains import test_ai_staff_evals as ev
from tests.domains.test_ai_staff_evals import world  # noqa: F401 — fixture


def test_the_judge_reads_only_the_knowledge_the_draft_cited(world):  # noqa: F811
    ev._turn(1, "합성 질문 다름", held_out=True, reply="합성 직원 답 둘입니다")
    ev._settings(past=1, risk=0)
    client = ev.FakeClient()
    assert ev._run(client)["status"] == evals.DONE
    (judged,) = client.judge_calls
    text = json.dumps(judged["messages"], ensure_ascii=False)
    assert "[회사 지식(AI 초안이 근거로 든 승인 항목)]" in text and "합성 안내 hours-day" in text
    assert "합성 안내 fact-size" not in text  # 초안이 근거로 들지 않은 항목은 싣지 않는다
    assert ev._results()[0]["judge"] == evals.JUDGE_VERSION == 3


def test_evidence_is_capped_and_absent_when_nothing_is_cited():
    assert "[회사 지식" not in evals_meaning._user("질문", "직원 답", "초안", "")
    long = ["가" * 4000, "나" * 4000, "다" * 10]
    kept = evals_meaning._evidence_text(long)
    assert "가" * 4000 in kept and "나" not in kept and "다" * 10 in kept and len(kept) <= evals_meaning.EVIDENCE_CHARS
    assert "회사 지식에 있는 그대로면 어긋남이 아니다" in evals_meaning.SYSTEM
    assert "대화 · 직원 답 · 회사 지식 어디에도 근거가 없는 약속" in evals_meaning.SYSTEM


def test_the_draft_instructions_carry_the_four_rules():
    for words in ("안 되는 날(예: 일요일 · 공휴일 시공)은 어렵다고 분명히 답한다", "치수를 다시 묻지 않고",
                  "13. 손님이 물은 것에 대한 답을 첫 문장에 쓴다", "14. 되는지 · 하는 일인지 물으면 된다 · 안 된다를 먼저 쓴다"):
        assert words in INSTRUCTIONS
