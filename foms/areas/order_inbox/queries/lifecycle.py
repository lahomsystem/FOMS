"""제안을 올리고 받아들이고 물리고 미룬다 — DB 를 읽고 쓰는 곳."""

from __future__ import annotations

from typing import Any, Optional

from foms.persistence.graft.models import ErpActionProposal
from foms.services.erp_actions.registry import STATUS_EXECUTING, STATUS_FAILED, STATUS_OPEN, STATUS_REJECTED

_TAKEN = (STATUS_OPEN, STATUS_EXECUTING, STATUS_FAILED, STATUS_REJECTED)


def lock_proposal(session: Any, proposal_id: Any) -> Optional[ErpActionProposal]:
    """제안 줄을 ``FOR UPDATE`` 로 잠근 최신 값(없으면 ``None``)."""
    if isinstance(proposal_id, bool) or not isinstance(proposal_id, int):
        return None
    return (session.query(ErpActionProposal).filter(ErpActionProposal.id == proposal_id)
            .populate_existing().with_for_update().first())


def is_taken(session: Any, row: ErpActionProposal) -> bool:
    """새 줄과 같은 열쇠의 제안이 열림 · 실행 중 · 실패 · 거절로 있나.

    열쇠에는 주문 번호가 들어 있다(:func:`.registry.dedupe_key`). 주문 번호 조건을 같이 걸어 ``(order_id, status)`` 색인
    (``ix_erp_action_proposals_order_status``)을 탄다 — 부분 유일 색인은 ``open`` 만 덮어 실행 중 · 실패 · 거절은 못 찾는다.
    """
    return session.query(ErpActionProposal.id).filter(
        ErpActionProposal.order_id == row.order_id, ErpActionProposal.dedupe_key == row.dedupe_key,
        ErpActionProposal.status.in_(_TAKEN)).first() is not None
