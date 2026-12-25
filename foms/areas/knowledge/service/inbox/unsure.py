"""[모르겠음] — 카드를 닫지 않고 '맨 뒤로 미뤄 두기'."""

from __future__ import annotations

import datetime
from typing import Any, Optional

from foms.areas.knowledge.service.inbox.decide import _locked_open, _timing
from foms.areas.knowledge.service.inbox.reject_notes import UNSURE, is_unsure, keep_decision
from foms.areas.knowledge.service.items.scope import viewer_of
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
