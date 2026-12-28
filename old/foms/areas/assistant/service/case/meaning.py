"""③ 비슷한 지난 상담을 뜻으로도 찾기."""

from __future__ import annotations

import datetime
from typing import Any, Sequence

from sqlalchemy import String, cast

from foms.persistence.brain.vectors import brain_embeddings
from foms.persistence.main.models import CsAgentTurn
from foms.services.brain.chat_settings import CASE_FIELD, read_chat_settings
from foms.services.brain.embeddings import SOURCE_CASE, nearest_rows, off_reason, query_vector, safe_text

__all__ = ["CASE_MEANING_MIN", "RRF_K", "meaning_case_ids", "merge_ranks"]
CASE_MEANING_MIN = 0.5
RRF_K = 60


def meaning_case_ids(session: Any, query: str, *, usable: Sequence[Any], now: datetime.datetime, limit: int) -> list[int]:
    """가린 지금 손님 글 → 뜻이 가까운 사례 차례 번호(가까운 것부터). 못 쓰면 빈 목록(던지지 않는다 — DB 오류는 부르는 쪽)."""
    cfg = read_chat_settings(session)
    if not cfg.get(CASE_FIELD) or off_reason(session, cfg) is not None or not query or not safe_text(query):
        return []
    vector = query_vector(session, query, cfg=cfg, now=now)
    if vector is None:
        return []
    on = brain_embeddings.c.source_key == cast(CsAgentTurn.id, String)
    ranked = nearest_rows(session, vector, source_kind=SOURCE_CASE, target=CsAgentTurn, on=on, where=usable,
                          limit=limit)
    return [int(key) for key, score in ranked if score >= CASE_MEANING_MIN]


def merge_ranks(text_ids: Sequence[int], meaning_ids: Sequence[int], limit: int) -> list[int]:
    """두 순위(글자 비슷함 · 뜻 비슷함)를 RRF 로 섞어 위에서 ``limit`` 개 — 같은 점수면 글자 순위 · 새 사례 먼저."""
    score: dict[int, float] = {}
    for ranks in (text_ids, meaning_ids):
        for place, turn_id in enumerate(ranks):
            score[turn_id] = score.get(turn_id, 0.0) + 1.0 / (RRF_K + place + 1)
    first = {turn_id: place for place, turn_id in enumerate(text_ids)}
    order = sorted(score, key=lambda t: (-score[t], first.get(t, len(text_ids)), -t))
    return order[:int(limit)]
