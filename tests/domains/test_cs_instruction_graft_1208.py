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


def _talk(*pairs: tuple[str, str]) -> prompt.DraftRequest:
    return dataclasses.replace(_request(), messages=list(pairs))


def test_eval_decides_quote_inquiry_from_the_last_customer_turn_only(monkeypatch):
    seen = {}
    monkeypatch.setattr(evals_quote, "prepare", lambda **kwargs: seen.update(kwargs))
    now = datetime.datetime(2026, 12, 8, 10, 0)
    talk = _talk((prompt.ROLE_USER, "안방 가로 2400 견적 부탁드려요"), (prompt.ROLE_MANAGER, "확인해 보겠습니다"),
                 (prompt.ROLE_USER, "그럼 배송은 언제쯤 되나요"))
    evals_quote.with_quote("s", "api", None, talk, now, {}, 1)
    assert seen["texts"] == ["그럼 배송은 언제쯤 되나요"]  # 앞 차례의 크기 말은 견적 문의 판정에 쓰지 않는다
    talk = _talk((prompt.ROLE_USER, "안방이에요"), (prompt.ROLE_MANAGER, "네"), (prompt.ROLE_USER, "가로 2400"),
                 (prompt.ROLE_USER, "견적 부탁드려요"))
    evals_quote.with_quote("s", "api", None, talk, now, {}, 1)
    assert seen["texts"] == ["가로 2400", "견적 부탁드려요"]  # 마지막 차례는 이어진 손님 글 전부


def test_eval_with_dimensions_only_in_earlier_turns_adds_no_calculator_line_and_calls_no_model():
    calls = []

    class Api:  # 뽑기 두뇌가 불리면 안 된다 — 불리면 기록하고 터뜨린다
        def __getattr__(self, name):
            calls.append(name)
            raise AssertionError("뽑기 두뇌를 불렀다")

    talk = _talk((prompt.ROLE_USER, "안방 가로 2400 견적 부탁드려요"), (prompt.ROLE_MANAGER, "확인해 보겠습니다"),
                 (prompt.ROLE_USER, "그럼 배송은 언제쯤 되나요"))
    out = evals_quote.with_quote("s", Api(), None, talk, datetime.datetime(2026, 12, 8, 10, 0), {}, 1)
    assert out is talk and calls == [] and not out.calculator_lines


def test_eval_quote_extraction_spends_on_the_eval_line_with_the_run_cap(monkeypatch):
    """시험의 견적 뽑기는 평가 돈 줄 · 넘겨받은 시험 상한으로 부른다 — 상한을 안 주면 0(부르지 않음)."""
    from decimal import Decimal
    from foms.services.cs_agent.brain_spend import EVAL_SPEND_KEY
    seen = []
    monkeypatch.setattr(evals_quote, "prepare", lambda **kwargs: seen.append(kwargs["quoter"]))
    monkeypatch.setattr(evals_quote, "stored_hook", lambda *args: None)
    now = datetime.datetime(2026, 12, 8, 10, 0)
    evals_quote.with_quote("s", "api", None, _request(), now, {}, 7, cap=Decimal("4.5"))
    evals_quote.with_quote("s", "api", None, _request(), now, {}, 7)
    assert [q.keywords for q in seen] == [
        {"client": "api", "spend_key": EVAL_SPEND_KEY, "cap": Decimal("4.5")},
        {"client": "api", "spend_key": EVAL_SPEND_KEY, "cap": Decimal(0)}]


def test_eval_passes_the_stored_drawing_hook_like_production(monkeypatch):
    seen, made = {}, []
    hook = object()
    monkeypatch.setattr(evals_quote, "prepare", lambda **kwargs: seen.update(kwargs))
    monkeypatch.setattr(evals_quote, "stored_hook", lambda *args: made.append(args) or hook)
    evals_quote.with_quote("세션", "api", None, _request(), datetime.datetime(2026, 12, 8, 10, 0), {}, 7)
    assert seen["drawing"] is hook and made == [("세션", 7, "c1")]


def test_stored_drawing_hook_reads_only_stored_rows_and_never_calls_the_model(monkeypatch):
    from foms.services.cs_agent import image_step
    from foms.services.cs_agent.image_read import BatchOutcome
    from foms.services.cs_agent.image_settings import MODE_DRAFT, MODE_FIELD, MODE_OFF
    from foms.services.cs_agent.quote_brain import QuoteAsk

    def forbidden(*_a, **_kw):
        raise AssertionError("그림 읽기 모델 · 파일 받기를 불렀다")

    cfg = {MODE_FIELD: MODE_OFF}
    monkeypatch.setattr(image_step, "read_settings", lambda *_a, **_kw: cfg)
    monkeypatch.setattr(image_step, "turn_read", forbidden)
    monkeypatch.setattr(image_step, "stored_outcome", lambda session, turn_id, chat_id: BatchOutcome(codes=("no_file",)))
    quote = QuoteAsk(quote_request=True, brand="LAHOM", spaces=())
    run = image_step.stored_hook("s", 7, "c1")
    assert run(quote) == image_step.DrawingUse()  # 끔이면 빈 쓰임(운영 turn_hook 과 같다)
    cfg[MODE_FIELD] = MODE_DRAFT
    use = run(quote)
    assert use.usage is None and use.ask is None and "읽지 못함" in use.note  # 읽어 둔 결과가 없으면 참고 줄만
