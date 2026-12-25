"""넘긴 상담에서 배운 상황 · 제작 조건 · 비슷한 말 · 연결을 검사한 뒤 회사 지식 제안으로 넣는다.

같은 답에 든 사실 · 정책은 `handoff_learning.route` 가 맡는다. 여기 것은 사진 학습(`photo.learning`)의 넣는 길을 함께 쓴다.
아래 검사를 하나라도 통과하지 못하면 넣지 않고 까닭별로 수만 센다.
1. 까닭이 한 줄로 적혀 있어야 한다.
2. 개인정보로 보이는 글자나 가림 표시가 없어야 하고, 숫자는 이미 있는 지식 글에 나온 것만 쓸 수 있다.
3. 이번에 읽은 사례를 근거로 들어야 한다. 손님 한 명의 사례만으로도 낼 수 있다.
4. 고치는 안이면 대상이 우리 브랜드 지식이어야 한다. 공통 지식은 다른 브랜드도 함께 쓰므로 고치지 않는다.

'배운 것 바로 반영'이 켜져 있으면 넣자마자 반영한다. 안마다 따로 커밋하고, 결과에는 수와 코드만 담는다.
"""

from __future__ import annotations

import datetime
from typing import Any, Callable, Optional, Sequence

from foms.areas.assistant.service.handoff_learning.gates import (
    AGENT,
    _sent_turns,
    _sources,
    _store_code,
    apply_now,
)
from foms.areas.assistant.service.send.reply import SEND_BRAND
from foms.areas.assistant.service.state import KST
from foms.services.brain.apply import AutoLearn
from foms.services.brain.errors import BrainError as BrainStoreError
from foms.services.brain.store import current_object
from foms.areas.assistant.service.photo import learning as photo_learning

__all__ = ["MAX_ONTOLOGY", "file_ontology"]
MAX_ONTOLOGY = 20


def _check(session: Any, item: dict[str, Any], by_id: dict[int, dict[str, Any]], *, known: str, full: bool,
           ) -> tuple[Optional[str], Optional[str], list[int]]:
    """꼴 · 가림 · 근거 · 수 상한(``full``) · 대상 관문 → (막힌 까닭, 두뇌가 적은 까닭, 근거 차례)."""
    why = photo_learning._line(item.get("why"), photo_learning.MAX_WHY)
    texts = [str(item.get(n) or "") for n in ("name", "text", "why")] + [str(a) for a in item.get("aliases") or []]
    if why is None:
        return "form", None, []
    if not photo_learning._clean(texts, known):
        return "mask", None, []
    ids = _sent_turns(item, by_id)
    if not ids:
        return "evidence", None, []
    if full:
        return "cap", None, []
    if item.get("kind") == "update" and not _on_own_brand(session, item):
        return "target", None, []
    return None, why, ids


def _on_own_brand(session: Any, item: dict[str, Any]) -> bool:
    """고칠 대상이 우리 브랜드 항목인가 — 공통 글(하우드도 같이 쓴다)은 고치지 않는다."""
    target = current_object(session, str(item.get("key") or "")) if item.get("key") else None
    return target is not None and target.brand == SEND_BRAND


def _store(session: Any, make: Callable[[], Any], auto: Optional[AutoLearn], now: datetime.datetime,
           ) -> tuple[Optional[str], Optional[str]]:
    """안을 넣고(커밋) 바로 반영까지(커밋) → (막힌 까닭, ``applied`` · ``auto_blocked`` 또는 바로 반영이 꺼져 있으면 ``None``)."""
    try:
        change = make()
        session.commit()
        extra = apply_now(session, change, auto, now) or ("applied" if auto is not None else None)
        session.commit()
    except BrainStoreError as exc:  # 글 관문 · 부딪침 · 근거 · 거절 · 대상 — 넣지 않고 센다
        session.rollback()
        return _store_code(exc), None
    return None, extra


def file_ontology(session: Any, raw: Sequence[dict[str, Any]], cases: Sequence[dict[str, Any]], *,
                  now: datetime.datetime, known: str, auto: Optional[AutoLearn] = None) -> dict[str, int]:
    """온톨로지 안 → 관문 → 제안 길(모듈 설명). 넣은 수(``filed``) · 바로 반영한 수(``applied``)와 막힌 까닭별 수."""
    by_id = {case["turn_id"]: case for case in cases}
    day = f"{now.astimezone(KST):%Y%m%d-h%Hm%M}"
    counts: dict[str, int] = {"filed": 0}
    for number, item in enumerate(raw[:MAX_ONTOLOGY * 2], start=1):
        code, why, ids = _check(session, item, by_id, known=known, full=counts["filed"] >= MAX_ONTOLOGY)
        make, extra = None, None
        if code is None:
            chats = len({by_id[i]["chat_id"] for i in ids})
            reason = f"넘긴 상담 배우기 · 근거 상담 {chats}곳 — {why}"[:500]
            code, make = photo_learning._filer(session, item, key=f"lahom/handoff-onto-{day}-{number}", reason=reason,  # noqa: FOMS1 — 저장되는 지식 열쇠다
                                               evidence=_sources(ids, by_id), now=now, known=known, agent_name=AGENT)
        if make is not None:
            code, extra = _store(session, make, auto, now)
        if extra:
            counts[extra] = counts.get(extra, 0) + 1
        counts[code or "filed"] = counts.get(code or "filed", 0) + 1
    return counts
