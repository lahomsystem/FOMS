"""운영 상담 AI 시험 실패 줄이기(2026-12-08) — 넘김 까닭 고르는 법 · 인사 규칙 · 시험 초안의 견적 계산 줄."""
from __future__ import annotations

import dataclasses
import datetime

from foms.services.ai_staff import evals_quote
from foms.services.cs_agent import brain_prompt as prompt
from foms.services.cs_agent.brain_instructions import INSTRUCTIONS
from foms.services.cs_agent.knowledge_doc import ApprovedKnowledge
from foms.services.cs_agent.quote_step import QuoteStep


def test_reason_choice_line_prefers_specific_reasons():
    for words in ("까닭이 여럿 맞으면 complaint · order_lookup · ", "human_only_amount · photo · schedule 중에서 고르고",
                  "unsure · other 는 어느 것도 안 맞을 때만 쓴다", "열 수 없는 파일만 오면 order_lookup",
                  "손님이 그 금액을 물을 때만 넘기고", "그 항목이 같은 대화에 있어도 답한다"):
        assert words in INSTRUCTIONS, words


def test_greeting_rule_is_its_own_numbered_rule_not_tail_of_rule_8():
    rule8 = next(line for line in INSTRUCTIONS.splitlines() if line.startswith("8. "))
    assert "인사만" not in rule8
    greeting = next(line for line in INSTRUCTIONS.splitlines() if "인사만 온 글" in line)
    assert greeting.startswith("16. ") and "앞 대화에 주문 · 일정 이야기가 있어도" in greeting


def _request() -> prompt.DraftRequest:
    return prompt.DraftRequest(brand="LAHOM", chat_id="c1", medium=None, purpose=prompt.PURPOSE_DRAFT, daytime=True,
                               messages=[(prompt.ROLE_USER, "2100 3000 견적 부탁드려요")], customer_names=(),
                               staff_names=(), knowledge=ApprovedKnowledge("LAHOM", 3, ()), realtime=False)


def test_eval_draft_gets_calculator_lines_from_the_production_prepare(monkeypatch):
    seen = {}

    def fake_prepare(**kwargs):
        seen.update(kwargs)
        return QuoteStep("ok", lines=("계산 결과: 가로 3000 = 1,000,000원",), allowed=("1,000,000원",))

    monkeypatch.setattr(evals_quote, "prepare", fake_prepare)
    allowed: dict[int, tuple[str, ...]] = {7: ("기존",)}
    now = datetime.datetime(2026, 12, 8, 10, 0)
    out = evals_quote.with_quote("세션", "api", None, _request(), now, allowed, 7)
    assert out.calculator_lines == ("계산 결과: 가로 3000 = 1,000,000원",)
    assert allowed[7] == ("기존", "1,000,000원")
    assert seen["texts"] == ["2100 3000 견적 부탁드려요"] and seen["session"] == "세션"


def test_eval_draft_unchanged_when_quote_step_is_off_or_not_a_quote(monkeypatch):
    monkeypatch.setattr(evals_quote, "prepare", lambda **_kw: None)
    request, allowed = _request(), {}
    assert evals_quote.with_quote("s", "api", None, request, datetime.datetime(2026, 12, 8), allowed, 1) is request
    assert allowed == {} and dataclasses.is_dataclass(request)
