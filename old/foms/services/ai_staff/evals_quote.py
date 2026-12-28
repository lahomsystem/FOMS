"""'AI 시험' 초안 재료의 견적 계산 줄 — 운영 초안 길과 같은 함수(:func:`foms.services.cs_agent.quote_step.prepare`)를 부른다.

운영은 관리 화면 '견적 계산 넣기'(``quote_calc_enabled``)가 켜져 있고 손님 글이 견적 문의로 보이면 두뇌 전에 견적 재료를 뽑아
계산기 값 줄(``calculator_lines``)을 초안 재료에 넣는다. 시험 초안도 같은 설정을 따라 같은 줄을 받는다(꺼져 있거나 견적 말이
없으면 ``None`` — 예전 그대로). 뽑기 두뇌는 시험 초안과 같은 클라이언트로 부른다.

견적 계산이 안 돼 사람에게 가는 차례(``QuoteStep.human``)는 운영과 달리 초안을 막지 않고 줄 없이 초안을 받는다 — 시험은 그 차례의
두뇌 판단을 보려는 것이다.
"""

from __future__ import annotations

import dataclasses
import datetime
import functools
from decimal import Decimal
from typing import Any, Optional

from foms.services.cs_agent.brain_prompt import DraftRequest
from foms.services.cs_agent.brain_spend import EVAL_SPEND_KEY
from foms.services.cs_agent.drafting_summary import DraftSummary
from foms.services.cs_agent.knowledge_doc import ApprovedKnowledge
from foms.services.cs_agent.quote_brain import extract_quote
from foms.services.cs_agent.image_step import stored_hook
from foms.services.cs_agent.quote_step import QuoteStep, last_customer_turn, prepare

__all__ = ["with_quote"]


class _NoStop:
    """운영 바퀴의 멈춤 깃발 자리 — 시험은 따로 멈춤 깃발이 없다."""

    def check(self) -> None:
        return None


def with_quote(session: Any, api: Any, knowledge: ApprovedKnowledge, request: DraftRequest, now: datetime.datetime,
               allowed: dict[int, tuple[str, ...]], turn_id: int, *, cap: Optional[Decimal] = None) -> DraftRequest:
    """초안 재료에 견적 계산 줄을 넣는다. 보내기 전 검사가 더 허용할 금액 글은 ``allowed[turn_id]`` 에 보탠다.
    끔 · 견적 말 없음이면 재료 그대로.

    견적 문의인지는 **마지막 손님 차례**의 글로만 가른다(운영이 마지막 공개 직원 글 뒤 손님 글만 넘기는 것과 같은 범위 — 앞 차례의
    크기 말만 있고 이번 글이 다른 물음이면 계산 줄을 넣지 않는다). 그림 읽기는 운영과 같은 갈림에 이미 읽어 둔 결과만 쓴다
    (:func:`.image_step.stored_hook` — 모델 0번). 뽑기 돈은 평가 줄에 적고 ``cap`` 은 평가 줄 상한이다(실제 상담 하루 줄을
    쓰지 않는다 — 상한을 안 주면 뽑기를 부르지 않는다)."""
    texts = last_customer_turn(request.messages)
    step: Optional[QuoteStep] = prepare(session=session, knowledge=knowledge, request=request, texts=texts, now=now,
                                        stop=_NoStop(), summary=DraftSummary(),
                                        quoter=functools.partial(extract_quote, client=api, spend_key=EVAL_SPEND_KEY,
                                                                 cap=Decimal(0) if cap is None else cap),
                                        drawing=stored_hook(session, turn_id, request.chat_id))
    if step is None or not step.lines:
        return request
    allowed[turn_id] = (*allowed.get(turn_id, ()), *step.allowed)
    return dataclasses.replace(request, calculator_lines=step.lines)
