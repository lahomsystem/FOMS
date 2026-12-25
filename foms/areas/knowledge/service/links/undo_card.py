"""반영된 카드 되돌리기의 첫걸음 — 합치기 · 묶음 · 결정 기록 카드가 함께 쓴다."""

from __future__ import annotations

from typing import Any, Mapping

from sqlalchemy import select

from foms.areas.knowledge.service.items.constants import CHANGE_APPLIED
from foms.areas.knowledge.service.items.errors import BrainPermissionError, BrainTargetError
from foms.areas.knowledge.service.items.scope import Viewer, viewer_of
from foms.persistence.brain.models import BrainChange


def card_to_undo(session: Any, change_id: Any, actor: Any, undone: Mapping[str, str], kind: str) -> tuple[Viewer, BrainChange]:
    """관리자인지 보고 되돌릴 카드를 잠가 돌려준다.

    Args:
        undone: 되돌릴 수 있는 카드 액션 → 이미 되돌린 카드에 남는 표시.
        kind: 오류 글에 쓰는 카드 이름.

    Raises:
        BrainPermissionError: 관리자가 아니다.
        BrainTargetError: 번호가 아니거나, 반영된 그 카드가 아니거나, 이미 되돌렸다.
    """
    viewer = viewer_of(actor)
    if not viewer.internal or viewer.user_id is None or not viewer.is_admin:
        raise BrainPermissionError(f"{kind} 되돌리기는 사장님(ADMIN)만 한다")
    try:
        number = int(change_id)
    except (TypeError, ValueError):
        raise BrainTargetError("제안 번호가 아니다") from None
    card = session.execute(select(BrainChange).where(BrainChange.id == number).with_for_update()).scalar_one_or_none()
    if (card is None or card.status != CHANGE_APPLIED or card.action not in undone
            or card.decided_action == undone[card.action]):
        raise BrainTargetError(f"되돌릴 {kind} 카드가 아니다")
    return viewer, card
