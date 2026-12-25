"""넘긴 상담 배우기의 온톨로지 안 넣기."""

from __future__ import annotations

import datetime
from typing import Any, Optional, Sequence

from foms.areas.assistant.service.handoff_learning.gates import AGENT, _sources, _store_code, apply_now
from foms.areas.assistant.service.send.reply import SEND_BRAND
from foms.areas.assistant.service.state import KST
from foms.services.brain.apply import AutoLearn
from foms.services.brain.errors import BrainError as BrainStoreError
from foms.services.brain.store import current_object
from foms.areas.assistant.service.photo import learning as photo_learning

__all__ = ["MAX_ONTOLOGY", "file_ontology"]
MAX_ONTOLOGY = 20


def _ids(raw: dict[str, Any], by_id: dict[int, dict[str, Any]]) -> list[int]:
    """근거 관문 — 통과면 근거 차례 id(정렬), 아니면 빈 목록."""
    ids = raw.get("evidence_turn_ids")
    if not isinstance(ids, list) or not ids or any(isinstance(i, bool) or not isinstance(i, int) for i in ids):
        return []
    return sorted(set(ids)) if set(ids) <= set(by_id) else []


def file_ontology(session: Any, raw: Sequence[dict[str, Any]], cases: Sequence[dict[str, Any]], *,
                  now: datetime.datetime, known: str, auto: Optional[AutoLearn] = None) -> dict[str, int]:
    """온톨로지 안 → 관문 → 제안 길(모듈 설명). 넣은 수(``filed``) · 바로 반영한 수(``applied``)와 막힌 까닭별 수."""
    by_id = {case["turn_id"]: case for case in cases}
    day = f"{now.astimezone(KST):%Y%m%d-h%Hm%M}"
    counts: dict[str, int] = {"filed": 0}
    for number, item in enumerate(raw[:MAX_ONTOLOGY * 2], start=1):
        why = photo_learning._line(item.get("why"), photo_learning.MAX_WHY)
        texts = [str(item.get(n) or "") for n in ("name", "text", "why")] + [str(a) for a in item.get("aliases") or []]
        code: Optional[str] = None
        if why is None:
            code = "form"
        elif not photo_learning._clean(texts, known):
            code = "mask"
        elif not (ids := _ids(item, by_id)):
            code = "evidence"
        elif counts["filed"] >= MAX_ONTOLOGY:
            code = "cap"
        if code is None and item.get("kind") == "update":
            target = current_object(session, str(item.get("key") or "")) if item.get("key") else None
            if target is None or target.brand != SEND_BRAND:  # 공통 글(하우드도 같이 쓴다)은 고치지 않는다
                code = "target"
        if code is None:
            chats = len({by_id[i]["chat_id"] for i in ids})
            reason = f"넘긴 상담 배우기 · 근거 상담 {chats}곳 — {why}"[:500]
            code, make = photo_learning._filer(session, item, key=f"lahom/handoff-onto-{day}-{number}", reason=reason,  # noqa: FOMS1 — 저장되는 지식 열쇠다
                                               evidence=_sources(ids, by_id), now=now, known=known, agent_name=AGENT)
            if make is not None:
                try:
                    change = make()
                    session.commit()
                    extra = apply_now(session, change, auto, now) or ("applied" if auto is not None else None)
                    session.commit()
                    if extra:
                        counts[extra] = counts.get(extra, 0) + 1
                except BrainStoreError as exc:  # 글 관문 · 부딪침 · 근거 · 거절 · 대상 — 넣지 않고 센다
                    session.rollback()
                    code = _store_code(exc)
        counts[code or "filed"] = counts.get(code or "filed", 0) + 1
    return counts
