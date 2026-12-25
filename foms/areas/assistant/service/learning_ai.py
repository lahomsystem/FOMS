"""학습 길에서 두뇌를 부르는 곳을 하나로 모은다(사진 설명 · 주간 고침 · 직원 답 배우기 등이 같이 쓴다).

- 켜는 조건(off_reason): 패널의 그 길 칸이 켜짐, 비상 정지 아님, 초안 스위치가 끔이 아님, 학습 돈 상한이 있음.
  학습 돈 상한을 비우면 부르지 않는다.
- 돈 두 줄: 보내기 전 최악값을 학습 돈 줄에 학습 상한으로 예약하고, ai.call 이 하루 돈 줄에 하루 상한으로
  한 번 더 예약한다(학습 돈은 하루 돈 안에서도 센다). 응답이 오면 두 줄을 실제 값으로 바로잡는다.
- 부르기에 실패하면 학습 줄은 준비 안 됨(키 · 권한 거절 등)과 상한 막힘일 때는 버린 답의 돈만 남기고,
  그 밖의 오류는 청구됐을 수 있어 최악값까지 남긴다.
- 다시 하지 않는다. 시간 상한은 부르는 쪽이 정한다. 모델 글 · 사진 · 상담 글은 로그에 싣지 않는다.
"""

from __future__ import annotations

import datetime
import logging
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any, Optional

from foms.areas.assistant.service.ai.spend import (
    BrainNotReady,
    LEARNING_SPEND_KEY,
    SpendCapReached,
    check_budget,
    daily_cap_usd,
    reserve_spend,
    settle_spend,
)
from foms.areas.assistant.service.edit.detail_settings import switch_value
from foms.areas.assistant.service.settings import PanelSettings, read_settings
from foms.areas.assistant.service.turns import DRAFT_OFF, draft_mode, read_switch
from foms.areas.assistant.service import latest_models
from foms.areas.assistant.service.ai import call as brain, prompt

logger = logging.getLogger("foms.services.cs_agent.learning_brain")

__all__ = [
    "LEARNING_CAP_FIELD", "OFF_CAP", "OFF_DRAFT", "OFF_STOP", "OFF_SWITCH", "Called", "call_learning", "learning_cap",
    "off_reason",
]
LEARNING_CAP_FIELD = "learning_cap_usd_panel"
OFF_SWITCH, OFF_STOP, OFF_DRAFT, OFF_CAP = "switch_off", "emergency_stop", "draft_off", "no_learning_cap"


@dataclass(frozen=True)
class Called:
    """부르기 한 번 — 응답 · 토큰 · 돈(대체까지 넣은 실제 값) · 걸린 ms."""

    response: Any
    tokens: prompt.Tokens
    cost: Decimal
    latency_ms: int


def learning_cap(cfg: PanelSettings) -> Optional[Decimal]:
    """패널 학습 돈 상한(달러) — 비었거나 틀리면 ``None``(학습 길을 부르지 않는다)."""
    raw = cfg.get(LEARNING_CAP_FIELD)
    if raw is None or isinstance(raw, bool):
        return None
    try:
        value = Decimal(str(raw))
    except InvalidOperation:
        return None
    return value if value.is_finite() and value >= 0 else None


def off_reason(session: Any, field: str) -> tuple[Optional[str], PanelSettings]:
    """이 학습 길을 지금 부르면 안 되는 까닭 코드(되면 ``None``)와 새로 읽은 패널 설정."""
    cfg = read_settings(session, log=False)
    if not switch_value(cfg, field):
        return OFF_SWITCH, cfg
    if not read_switch(session):
        return OFF_STOP, cfg
    if draft_mode(session) == DRAFT_OFF:
        return OFF_DRAFT, cfg
    if learning_cap(cfg) is None:
        return OFF_CAP, cfg
    return None, cfg


def _limited(cfg: PanelSettings, timeout_s: float) -> PanelSettings:
    """이 부르기의 시간 상한 · 다시 하기 0(시간 초과는 다시 보내지 않는다)."""
    values = {**cfg.values, "realtime_timeout_s": max(1, int(timeout_s)), "realtime_retries": 0}
    return PanelSettings(values, cfg.version, cfg.fallback_fields)


def call_learning(session: Any, params: dict[str, Any], *, cfg: PanelSettings, now: datetime.datetime,
                  timeout_s: float, client: Any = None) -> Called:
    """학습 길 한 번 부르기(모듈 설명의 돈 두 줄). 커밋한다.

    Raises:
        BrainNotReady: 키 · 하루 상한 env · 돈 줄 꼴 · 디버그 로그 · 401 · 403. SpendCapReached: 학습 · 하루 상한.
        BrainUnavailable: 시간 넘김 · 오류 응답.
    """
    cap = learning_cap(cfg)
    if cap is None:
        raise BrainNotReady(OFF_CAP)
    brain._check_environment(need_key=client is None)  # noqa: SLF001 — 두뇌 한 곳의 준비 확인
    day_cap = cfg.daily_cap(daily_cap_usd())
    check_budget(session, cap=day_cap, now=now)
    check_budget(session, cap=cap, now=now, key=LEARNING_SPEND_KEY)
    worst = prompt.worst_case_cost({**params, "model": latest_models.resolve(session, params["model"]).model})
    reserve_spend(session, worst, cap=cap, now=now, key=LEARNING_SPEND_KEY)
    wasted: list[Decimal] = []  # 새 모델이 못 답해 버린 답의 돈
    api = client if client is not None else brain._default_client()  # noqa: SLF001 — 같은 구역이 함께 쓰는 안쪽 함수다
    try:
        response, latency_ms, reserved = brain._send(api, params, realtime=True, session=session, cap=day_cap,  # noqa: SLF001 — 같은 구역이 함께 쓰는 안쪽 함수다
                                                     now=now, cfg=_limited(cfg, timeout_s), wasted=wasted)
    except (BrainNotReady, SpendCapReached):
        settle_spend(session, worst, sum(wasted, Decimal(0)), now=now, key=LEARNING_SPEND_KEY)  # 보내지 않았거나 돈 0 인 거절
        raise
    except brain.BrainError:
        settle_spend(session, worst, sum(wasted, worst), now=now, key=LEARNING_SPEND_KEY)  # 청구됐을 수 있다 — 최악값을 남긴다
        raise
    finally:
        if client is None:
            api.close()
    tokens, cost = prompt.usage_cost(response, model=params["model"])
    settle_spend(session, reserved, cost, now=now)
    cost = sum(wasted, cost)
    settle_spend(session, worst, cost, now=now, key=LEARNING_SPEND_KEY)
    return Called(response=response, tokens=tokens, cost=cost, latency_ms=latency_ms)
