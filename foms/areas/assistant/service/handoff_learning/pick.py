"""밤 배우기가 이번에 읽을 사례 묶음을 고르고, 어려운 정도에 맞춰 AI 모델을 정한다.

AI 를 따로 부르지 않고 사례의 겉모습만 보고 가른다. 그래서 고르는 데 돈이 들지 않는다.
- 어려운 사례(hard_case): 넘긴 까닭이 HARD_REASONS 에 있거나, AI 초안이 함께 있거나, 손님 글과 직원 답을 합쳐 LONG_CHARS 자를 넘는다.
- 갈래는 상담마다 정한다. 한 상담의 사례는 전체 대화를 한 번만 싣고 함께 보므로 나누지 않는다. 어려운 사례가 하나라도 있거나,
  손님 사진 설명이 있거나, 사례가 BUSY_CHAT 개 이상이면 상담 전체가 어려운 갈래다.
- 묶음(pick_batch): 가장 새 사례와 같은 갈래만 새 것부터 담는다. 어려운 묶음은 더 작게 잡는다. 다른 갈래는 다음에 읽는다.
- 모델(model_for): 어려운 묶음은 가장 센 모델, 쉬운 묶음은 한 단계 아래 모델이 읽는다.
"""

from __future__ import annotations

from typing import Any, Iterable, Sequence

from foms.areas.assistant.service.ai import prompt

__all__ = ["BUSY_CHAT", "EASY", "HARD", "HARD_REASONS", "HARD_SHARE", "LONG_CHARS", "hard_case", "hard_chats",
           "model_for", "more_in_tier", "pick_batch"]
HARD, EASY = "hard", "easy"

#: 어려운 넘긴 까닭 — 고쳐 보냄 · 불만 · 할인 환불 · 사람이 정하는 금액 · 보내기 전 검사 걸림 · 사진 · 제작 조건.
HARD_REASONS: frozenset[str] = frozenset({"edited", "complaint", "discount_refund", "human_only_amount", "check_failed",
                                          "photo", "constraint"})
LONG_CHARS, BUSY_CHAT = 700, 3

#: 어려운 묶음 크기 = 쉬운 묶음(패널 '한 번에 읽는 사례 수')의 이 몫(적어도 :data:`HARD_MIN`).
HARD_SHARE, HARD_MIN = 3, 4
_MODELS = {HARD: (prompt.MODEL, "medium"), EASY: (prompt.MODEL_SONNET, "medium")}


def hard_case(case: dict[str, Any]) -> bool:
    """사례 하나가 어려운가(모듈 설명)."""
    if case.get("reason") in HARD_REASONS or case.get("draft"):
        return True
    return len(case.get("question") or "") + len(case.get("reply") or "") > LONG_CHARS


def hard_chats(cases: Sequence[dict[str, Any]], photo_chats: Iterable[str] = ()) -> set[str]:
    """어려운 갈래 상담 id — 어려운 사례가 있거나 · 손님 사진 설명이 있거나 · 사례가 많은 상담."""
    counts: dict[str, int] = {}
    hard = {str(chat) for chat in photo_chats}
    for case in cases:
        chat = str(case.get("chat_id") or "")
        counts[chat] = counts.get(chat, 0) + 1
        if hard_case(case):
            hard.add(chat)
    return hard | {chat for chat, n in counts.items() if n >= BUSY_CHAT}


def pick_batch(cases: Sequence[dict[str, Any]], photo_chats: Iterable[str], cap: int) -> tuple[str, list[dict[str, Any]]]:
    """(갈래, 이번 묶음) — ``cases`` 는 새 것부터. 가장 새 사례의 갈래만 담는다. 사례가 없으면 (쉬움, 빈 목록)."""
    if not cases:
        return EASY, []
    hard = hard_chats(cases, photo_chats)
    tier = HARD if str(cases[0].get("chat_id") or "") in hard else EASY
    size = max(HARD_MIN, cap // HARD_SHARE) if tier == HARD else cap
    mine = [case for case in cases if (str(case.get("chat_id") or "") in hard) == (tier == HARD)]
    return tier, mine[:size]


def more_in_tier(cases: Sequence[dict[str, Any]], photo_chats: Iterable[str], tier: str, taken: int) -> bool:
    """이번 묶음(``taken`` 개) 뒤에도 같은 갈래 사례가 남나 — 그 밤 같은 모델을 또 부를지(:func:`pick_batch` 와 같은 갈래 셈).
    밤 배우기 아껴 보내기가 캐시 표시를 달지 정할 때 쓴다(:func:`handoff_learning.cache.cache_wanted`)."""
    hard = hard_chats(cases, photo_chats)
    return sum(1 for case in cases if (str(case.get("chat_id") or "") in hard) == (tier == HARD)) > taken


def model_for(tier: str) -> tuple[str, str]:
    """(모델 id, 생각 세기) — 어려운 묶음은 가장 센 모델, 쉬운 묶음은 한 단계 아래."""
    return _MODELS[HARD if tier == HARD else EASY]
