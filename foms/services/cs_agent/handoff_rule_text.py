"""지식 규칙으로 먼저 답하기 지시문 글 — 8번 · 14번에 한 문장씩 끼운다(설계서 2026-12-14 상담 AI 괜한 넘김 줄이기 1.3 · 2.2).

:func:`.brain_prompt.instructions` 가 부른다. 지시문 원문(:data:`.brain_instructions.INSTRUCTIONS`)은 고치지 않고, 스위치가 켜졌을 때만
글을 바꿔 낀다. 끄면 글을 그대로 돌려줘서 지시문이 바이트까지 같다(앞부분 캐시도 안 깨진다). 아무것도 읽지 않는 순수 글 모듈이다.
"""

from __future__ import annotations

import logging

__all__ = ["ANCHOR_14", "ANCHOR_8", "MODES", "MODE_EVAL", "MODE_OFF", "MODE_ON", "SENTENCE_14", "SENTENCE_8", "apply"]

logger = logging.getLogger(__name__)

#: 스위치(관리 칸 ``general_rule_answer_mode``)의 세 값 — 끔 · AI 시험에만 · 실제 초안에도.
MODE_OFF, MODE_EVAL, MODE_ON = "off", "eval", "on"
MODES: tuple[str, ...] = (MODE_OFF, MODE_EVAL, MODE_ON)

#: 8번에 끼울 문장. 끼우는 자리는 ``다만 견적에 꼭 필요한`` 바로 앞이라, 8번이 같은 뜻 답하기 글로 바뀐 때에도 그 뒤에 붙는다.
ANCHOR_8 = "다만 견적에 꼭 필요한"
SENTENCE_8 = ("그러나 승인 지식에 손님이 물은 경우를 아우르는 일반 규칙이나 손님이 쓴 낱말의 풀이가 있으면 근거가 있는 것이니 "
              "넘기지 말고 그 규칙대로 답한 뒤, 어느 기준으로 답했는지 짧은 한 문장으로 밝힌다(그 문장에 손님이 말하지 않은 숫자를 새로 "
              "넣지 않는다). 이때도 금액 · 날짜 · 할인 · 환불 · 하자 · 보상과 [사람] · [내부] 항목은 1 · 2 · 3 · 12번과 "
              "handoff_reason 의 넘기는 까닭을 먼저 따른다.")
#: 14번 앞 문장 바로 뒤에 붙일 한 문장.
ANCHOR_14 = "자리 모양처럼 사진을 봐야 아는 것은 단정하지 않는다."
SENTENCE_14 = ("다만 손님이 자리 사정을 글로 말했고 승인 지식에 그런 자리에 맞는 일반 규칙이 있으면, 손님 말을 그대로 받아 그 규칙으로 "
               "된다 · 안 된다 · 필요하다를 먼저 답하고 '말씀하신 자리 기준'이라고 밝힌다. 이 말이 8번의 기준 문장을 대신한다.")


def _insert(text: str, anchor: str, new: str, *, before: bool) -> str:
    """기준 글이 하나 있을 때만 ``new`` 를 앞(``before``) 또는 뒤에 끼운다. 못 찾으면 바꾸지 않고 경고를 남긴다."""
    if text.count(anchor) != 1:
        logger.warning("[CS 지시문] 지식 규칙으로 먼저 답하기 — 끼울 자리를 못 찾아 글을 바꾸지 않는다 anchor=%r found=%d",
                       anchor, text.count(anchor))
        return text
    return text.replace(anchor, f"{new} {anchor}" if before else f"{anchor} {new}")


def apply(text: str, on: bool) -> str:
    """지시문 글 — ``on`` 이면 8번 · 14번에 한 문장씩 끼우고, 아니면 ``text`` 를 그대로(같은 바이트) 돌려준다."""
    if not on:
        return text
    text = _insert(text, ANCHOR_8, SENTENCE_8, before=True)
    return _insert(text, ANCHOR_14, SENTENCE_14, before=False)
