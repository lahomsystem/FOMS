"""상담 AI 평가."""

from __future__ import annotations

import dataclasses
import logging
from typing import Any, Optional

from foms.areas.ai_staff.service.evals.base import EvalCase
from foms.areas.assistant.service.channel_read import ChannelReadError, OpenApiReader
from foms.areas.assistant.service.drafting.read import recent_turns
from foms.areas.assistant.service.edit.detail_settings import switch_value
from foms.areas.assistant.service.full_conversation import read_talk
from foms.areas.assistant.service.handoff.learn_settings import EVAL_LIVE_CONTEXT_FIELD
from foms.areas.assistant.service.masking.mask import leak_counts
from foms.services.cs_agent import brain_prompt as prompt

logger = logging.getLogger(__name__)
__all__ = ["LIVE", "STORED", "expand", "live_turns"]
LIVE = "live30"  # 채널톡에서 다시 읽은 앞 대화(최근 30개)
STORED = "stored6"  # 저장된 앞 대화(6줄 · 800자)


def live_turns(reader: Any, case: EvalCase, cfg: Any) -> Optional[list[tuple[str, str]]]:
    """그 차례 앞의 공개 대화 — (말한 사람, 가린 글) 목록(오래된 것부터, 최대 30개). 못 읽으면 ``None``(저장된 앞 대화로).

    그 차례의 마지막 손님 글과 그 뒤는 넣지 않는다. 앞 대화가 아예 없으면 빈 목록(실제 초안도 질문만 본다)."""
    anchor = case.last_user_message_id
    if not anchor:
        return None
    try:
        talk = read_talk(reader, case.brand, case.chat_id, cfg)
    except (ChannelReadError, ValueError) as exc:
        logger.warning("[AI 시험] 앞 대화 읽기 실패 turn=%s err=%s", case.turn_id, type(exc).__name__)
        return None
    if talk is None or anchor not in talk.ids:
        logger.info("[AI 시험] 앞 대화를 못 씀 turn=%s read=%s", case.turn_id, talk is not None)
        return None
    before = list(talk.turns[:talk.ids.index(anchor)])
    while before and before[-1][0] == prompt.ROLE_USER:  # 질문 묶음 — 질문은 따로 들어간다
        before.pop()
    turns = recent_turns(before)
    counts = leak_counts("\n".join(text for _, text in turns))
    if any(counts.values()):
        logger.warning("[AI 시험] 앞 대화 가림 검사 0 아님 turn=%s fields=%d", case.turn_id, sum(1 for v in counts.values() if v))
        return None
    return turns


def expand(run: Any, case: EvalCase) -> EvalCase:
    """스위치가 켜져 있으면 그 차례의 앞 대화를 최근 30개로 바꾼 차례(``turns`` · ``context``), 아니면 그대로. 결과 코드는
    ``run.tally.ctx_cases`` 에 적는다. 읽기 도구는 처음 필요할 때 한 번만 만든다(``run.reader``). 차례당 한 번 부른다."""
    if not switch_value(run.cfg, EVAL_LIVE_CONTEXT_FIELD):
        return case
    turns: Optional[list[tuple[str, str]]] = None
    try:
        if run.reader is None:
            run.reader = OpenApiReader()
        turns = live_turns(run.reader, case, run.cfg)
    except ChannelReadError:  # 읽기 도구를 만들다 실패 — 이 차례는 저장된 앞 대화로
        turns = None
    run.tally.ctx_cases = {**run.tally.ctx_cases, str(case.turn_id): LIVE if turns is not None else STORED}
    if turns is None:
        return case
    return dataclasses.replace(case, turns=tuple(turns), context=prompt.render_conversation(turns))
