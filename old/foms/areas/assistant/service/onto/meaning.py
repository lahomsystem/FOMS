"""단계 2 보조 '뜻으로도 물건 찾기'."""

from __future__ import annotations

import datetime
from typing import Any, Iterable, Sequence

from foms.areas.assistant.service.masking.mask import mask
from foms.areas.assistant.service.onto.find import ITEM_TYPES, OntoHit, hits_for, visible
from foms.persistence.brain.models import BrainObject
from foms.services.brain.chat_settings import read_chat_settings
from foms.services.brain.embeddings import nearest_where, off_reason, query_vector, safe_text

__all__ = ["MAX_MEANING", "MIN_SIMILARITY", "QUERY_CHARS", "find_by_meaning", "meaning_query"]
MIN_SIMILARITY = 0.55
MAX_MEANING = 3
QUERY_CHARS = 600


def meaning_query(texts: Sequence[str], *, customer_names: Iterable[str] = (), staff_names: Iterable[str] = ()) -> str:
    """손님 글 → 보낼 글(가림 · 끝 :data:`QUERY_CHARS` 글자). 검사를 못 지나면 빈 글."""
    names, staff = list(customer_names), list(staff_names)
    body = " ".join(mask(text, customer_names=names, staff_names=staff) for text in texts if text and text.strip())
    body = " ".join(body.split())[-QUERY_CHARS:]
    return body if safe_text(body) else ""


def find_by_meaning(session: Any, texts: Sequence[str], *, brand: str, day: datetime.date, now: datetime.datetime,
                    customer_names: Iterable[str] = (), staff_names: Iterable[str] = ()) -> list[OntoHit]:
    """가린 손님 글 → 뜻이 가까운 물건(못 쓰면 빈 목록 — 던지지 않는다)."""
    cfg = read_chat_settings(session)
    if off_reason(session, cfg) is not None:
        return []
    query = meaning_query(texts, customer_names=customer_names, staff_names=staff_names)
    if not query:
        return []
    vector = query_vector(session, query, cfg=cfg, now=now)
    if vector is None:
        return []
    ranked = nearest_where(session, vector, (BrainObject.item_type.in_(ITEM_TYPES), *visible(BrainObject, brand, day)),
                           limit=MAX_MEANING)
    return hits_for(session, [key for key, score in ranked if score >= MIN_SIMILARITY], brand=brand, day=day,
                    by_meaning=True)
