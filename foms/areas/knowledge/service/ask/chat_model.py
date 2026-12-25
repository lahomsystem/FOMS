"""회사 지식 AI 부르기 한 곳 — 직원 챗봇 · 빈 지식 묶기 · AI 제안 부딪침 판정."""

from __future__ import annotations

import datetime
import logging
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Optional

from foms.areas.knowledge.service.ask.chat_settings import ChatSettings, SPEND_KEY, daily_cap
from foms.services.cs_agent import brain, brain_prompt as prompt
from foms.services.cs_agent.brain_spend import BAD_RESPONSE, BrainNotReady, BrainUnavailable, check_budget, settle_spend
from foms.services.cs_agent.settings import PanelSettings

logger = logging.getLogger(__name__)
NO_CAP = "chat_cap_missing"
REFUSED = "refused"
_ANSWERED = frozenset({"end_turn", "stop_sequence"})


@dataclass(frozen=True)
class Answered:
    """부르기 한 번 — 마지막 글 블록 · 실제 돈 · 걸린 ms · 답한 모델."""

    text: str
    cost: Decimal
    latency_ms: int
    model: str


def build_params(*, model: str, effort: str, max_tokens: int, system: str, user: str,
                 schema: dict[str, Any]) -> dict[str, Any]:
    """``beta.messages.create`` 인자(상담 두뇌 :func:`foms.services.cs_agent.brain._params` 와 같은 꼴 — 대체 없음)."""
    return {"model": model, "max_tokens": int(max_tokens), "thinking": {"type": "adaptive"},
            "output_config": {"effort": effort, "format": {"type": "json_schema", "schema": schema}},
            "system": [{"type": "text", "text": system}], "messages": [{"role": "user", "content": user}]}


def call_model(session: Any, params: dict[str, Any], *, cfg: ChatSettings, now: datetime.datetime,
               timeout_s: Optional[float] = None, client: Any = None) -> Answered:
    """한 번 부른다 — 상한 확인 → 예약 · 부르기(상담 두뇌 길) → 바로잡기 → 멈춤 확인.

    Raises:
        BrainNotReady: 하루 상한 비움 · env 틀림 · 키 없음 · 디버그 로그 · 401 · 403.
        SpendCapReached: 오늘 챗봇 돈(예약 포함)이 상한에 닿음.
        BrainUnavailable: 시간 초과 · 429 · API 오류 · 거절 · 쓸 수 없는 멈춤.
    """
    cap = daily_cap(cfg)
    if cap is None:
        raise BrainNotReady(NO_CAP)
    return ask_within(session, params, cap=cap, spend_key=SPEND_KEY, timeout_s=int(timeout_s or cfg.get("timeout_s")),
                      label="회사 지식 AI", now=now, client=client)


def ask_within(session: Any, params: dict[str, Any], *, cap: Decimal, spend_key: str, timeout_s: int, label: str,
               now: datetime.datetime, client: Any = None) -> Answered:
    """하루 상한 ``cap`` 안에서 한 번 부른다(돈 줄 ``spend_key``). ``label`` 은 로그 머리다. 오류는 :func:`call_model` 과 같다."""
    brain._check_environment(need_key=client is None)  # noqa: SLF001 — 두뇌 한 곳의 준비 확인
    check_budget(session, cap=cap, now=now, key=spend_key)
    session.commit()  # 부르는 동안 읽기 트랜잭션을 열어 두지 않는다
    limits = PanelSettings({"realtime_timeout_s": timeout_s, "realtime_retries": 0})
    api = client if client is not None else brain._default_client()  # noqa: SLF001 — 두뇌 한 곳이 만드는 클라이언트
    try:
        response, latency_ms, reserved = brain._send(api, params, realtime=True, session=session, cap=cap,  # noqa: SLF001 — 돈 예약까지 하는 두뇌의 보내기
                                                     now=now, cfg=limits, spend_key=spend_key)
    finally:
        if client is None:
            api.close()
    _tokens, cost = prompt.usage_cost(response, model=params["model"])
    settle_spend(session, reserved, cost, now=now, key=spend_key)
    stop = getattr(response, "stop_reason", None)
    logger.info("[%s] model=%s stop=%s cost=%s ms=%d", label, params["model"], stop, cost, latency_ms)
    if stop not in _ANSWERED:
        raise BrainUnavailable(REFUSED if stop == "refusal" else BAD_RESPONSE)
    return Answered(text=prompt.answer_text(response), cost=cost, latency_ms=latency_ms,
                    model=str(getattr(response, "model", None) or params["model"]))
