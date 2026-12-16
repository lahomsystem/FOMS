"""상담 AI 평가 — 시험 초안의 앞 대화를 실제 초안처럼 최근 30개로(설계서 2026-12-16-eval-context-30-turns).

예전 시험은 저장된 앞 대화(``cs_agent_turns.masked_context`` — 6줄 · 줄당 200자 · 합 800자)만 모델에 줬다. 실제 초안은 채널톡에서
다시 읽은 최근 공개 글 30개(:data:`.drafting_read.CONVERSATION_LIMIT`)를 본다. 관리 칸 ``eval_live_context_enabled``
('시험 앞 대화 다시 읽기', 처음 끔)를 켜면 시험도 같은 길로 읽는다.

- **읽기**: :func:`.full_conversation.read_talk` — 가림 · 검사 · 읽기 한도(``BUCKET_MESSAGE``)가 실제 초안 길과 같다.
- **자르기**: 그 차례의 마지막 손님 글 번호(``last_user_message_id``) **앞**만 쓴다. 그 글과 그 뒤(직원의 실제 답 포함)는 절대
  넣지 않고, 바로 앞에 이어진 손님 글(질문 묶음)은 뺀다 — 질문은 ``masked_question`` 으로 따로 들어가기 때문이다.
- **30개 규칙**: :func:`.drafting_read.recent_turns` — 실제 초안과 같은 한 곳(마지막 상품 문의 줄은 맨 앞에 남김).
- **못 읽으면** 저장된 앞 대화로 푼다(``stored6``): 읽기 실패 · 한도 · 전체 대화 끔(글 수 상한 0) · 글 번호 없음 · 글을 못 찾음 ·
  가림 검사 0 아님. 차례마다 코드(``live30`` · ``stored6``)만 결과 줄 ``ctx_cases`` 에 남긴다 — 글은 로그 · 결과에 싣지 않는다.
- 스위치가 꺼져 있으면 읽기 도구도 만들지 않고 아무것도 읽지 않는다(예전과 바이트까지 같다).
"""

from __future__ import annotations

import dataclasses
import logging
from typing import Any, Optional

from foms.services.ai_staff.evals import EvalCase
from foms.services.cs_agent import brain_prompt as prompt
from foms.services.cs_agent.channel_read import ChannelReadError, OpenApiReader
from foms.services.cs_agent.drafting_read import recent_turns
from foms.services.cs_agent.edit_detail_settings import switch_value
from foms.services.cs_agent.full_conversation import read_talk
from foms.services.cs_agent.handoff_learn_settings import EVAL_LIVE_CONTEXT_FIELD
from foms.services.cs_agent.masking import leak_counts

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
