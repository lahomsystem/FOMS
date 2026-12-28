"""[모르겠음] — 카드를 닫지 않고 '맨 뒤로 미뤄 두기'(설계 글 ``docs/specs/2026-12-08-brain-inbox-ask-redesign_SPEC.md`` D363).

- 제안은 **열린 채** 둔다. 남기는 곳은 ``gates.decision = {"pick": "unsure"}``(:mod:`.reject_notes` — 새 DB 칸 없음)와 감사 한 줄
  ``BRAIN_UNSURE`` 뿐이다. 창을 닫아도 서버에 남아 제안함 목록이 이 카드를 맨 뒤로 보낸다(:func:`.card_ask.push_unsure_last`).
- 권한 · 보기 범위는 거절과 같다(:func:`.decide._locked_open` — 결정할 수 없거나 볼 수 없으면 권한 오류, 닫힌 카드는 대상 오류).
- 나중에 넣거나 거절하면 이 표시는 지운다(:func:`.reject_notes.drop_unsure` — 닫힌 카드에 '모르겠음'이 남지 않게). 같은 카드에 또
  눌러도 감사 줄은 한 번만 쌓는다.
커밋은 호출자 몫이다.
"""

from __future__ import annotations

import datetime
from typing import Any, Optional

from foms.services.brain.decide import _locked_open, _timing
from foms.services.brain.reject_notes import UNSURE, is_unsure, keep_decision
from foms.services.brain.scope import viewer_of
from foms.services.datetime_kst import now_utc_naive
from models import SecurityLog

__all__ = ["mark_unsure"]


def mark_unsure(session: Any, change_id: Any, *, actor: Any, view_ms: Any = None,
                now: Optional[datetime.datetime] = None) -> dict[str, Any]:
    """카드를 '모르겠음'으로 표시한다(열린 채) — ``{"change_id", "unsure": True}``.

    Raises:
        BrainPermissionError(결정할 수 없음 · 볼 수 없음) · BrainTargetError(열린 제안이 아님).
    """
    now = now or now_utc_naive()
    change = _locked_open(session, change_id, actor)
    if not is_unsure(change.gates):
        keep_decision(change, pick=UNSURE)
        detail = _timing(change, view_ms, now, UNSURE)
        actor_id = int(viewer_of(actor).user_id or 0)
        session.add(SecurityLog(user_id=actor_id, action="BRAIN_UNSURE", target_type="brain_change", target_id=change.id,
                                timestamp=now, message=f"BRAIN_UNSURE change={change.id} op={change.op} key={change.item_key} "
                                                       + " ".join(f"{k}={v}" for k, v in detail.items()), detail=detail))
        session.flush()
    return {"change_id": int(change.id), "unsure": True}

