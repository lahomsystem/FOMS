"""관리자가 질문 카드에 답해 정한 지식을, 밤 배우기가 사람 확인 없이 다시 바꾸지 못하게 막는다.

정한 지식인지는 표를 따로 두지 않고, 관리자의 답으로 닫힌 질문 카드가 있는지로 가린다(owner_decided).
- 그런 지식을 고치는 안은 넣기만 하고 바로 반영하지 않는다. 승인 대기에 남아 사람이 정한다(auto_unless_owner).
- 직원 답이 그 지식과 달라도 바로 고치지 않고, 놓을 자리 판정으로 넘긴다.
- 새 지식을 만드는 안은 막지 않는다.

`handoff_learning.route` 가 부르고, 이렇게 멈춘 안의 수를 OWNER_REDO 칸에 센다.
"""

from __future__ import annotations

from typing import Any, Optional

from sqlalchemy import select

from foms.persistence.brain.models import BrainChange
from foms.services.brain.answers import answered_about
from foms.services.brain.constants import OP_UPDATE

__all__ = ["OWNER_REDO", "auto_unless_owner", "owner_decided"]

#: 넣기 결과(:func:`handoff_learning.route.file_proposals`)의 칸 — 관리자가 정한 지식이라 사람 없는 길을 멈춘 수.
OWNER_REDO = "owner_redo"


def owner_decided(session: Any, key: Any) -> bool:
    """관리자가 ③ 답으로 정한 지식인가(모듈 설명) — 빈 키는 거짓."""
    wanted = key.strip() if isinstance(key, str) else ""
    if not wanted:
        return False
    return session.execute(select(BrainChange.id).where(answered_about([wanted])).limit(1)).first() is not None


def auto_unless_owner(session: Any, change: Any, auto: Any) -> tuple[Optional[Any], bool]:
    """넣은 안의 바로 반영을 넘길지 — 관리자가 정한 지식을 고치는 안이면 ``(None, True)``(승인 대기에 둔다), 그 밖은
    ``(auto, False)``. 바로 반영이 꺼져 있으면 보지 않는다."""
    if auto is None or change is None or getattr(change, "op", None) != OP_UPDATE:
        return auto, False
    if owner_decided(session, getattr(change, "item_key", None)):
        return None, True
    return auto, False
