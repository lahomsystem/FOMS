"""넘긴 상담 배우기."""

from __future__ import annotations

from typing import Any, Optional

from sqlalchemy import select

from foms.persistence.brain.models import BrainChange
from foms.services.brain.answers import answered_about
from foms.services.brain.constants import OP_UPDATE

__all__ = ["OWNER_REDO", "auto_unless_owner", "owner_decided"]

#: 넣기 결과(:func:`.handoff_learning_route.file_proposals`)의 칸 — 사장님이 정한 지식이라 사람 없는 길을 멈춘 수.
OWNER_REDO = "owner_redo"


def owner_decided(session: Any, key: Any) -> bool:
    """사장님이 ③ 답으로 정한 지식인가(모듈 설명) — 빈 키는 거짓."""
    wanted = key.strip() if isinstance(key, str) else ""
    if not wanted:
        return False
    return session.execute(select(BrainChange.id).where(answered_about([wanted])).limit(1)).first() is not None


def auto_unless_owner(session: Any, change: Any, auto: Any) -> tuple[Optional[Any], bool]:
    """넣은 안의 바로 반영을 넘길지 — 사장님이 정한 지식을 고치는 안이면 ``(None, True)``(승인 대기에 둔다), 그 밖은
    ``(auto, False)``. 바로 반영이 꺼져 있으면 보지 않는다."""
    if auto is None or change is None or getattr(change, "op", None) != OP_UPDATE:
        return auto, False
    if owner_decided(session, getattr(change, "item_key", None)):
        return None, True
    return auto, False
