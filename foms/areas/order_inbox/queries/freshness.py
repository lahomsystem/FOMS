"""기간이 지났거나 낡았을 수 있는 제안 줄을 잠그고 읽는다."""

from __future__ import annotations

import datetime
from typing import Any

from foms.persistence.graft.models import ErpActionProposal
from foms.services.erp_actions.registry import STATUS_FAILED, STATUS_OPEN
from models import Order

_DECIDABLE = (STATUS_OPEN, STATUS_FAILED)


def locked_expired(session: Any, now: datetime.datetime) -> list[Any]:
    """기간이 지난 열린 · 실패한 제안. 다른 쪽이 잠근 줄(승인 첫 걸음 중)은 건너뛴다."""
    return (session.query(ErpActionProposal)
            .filter(ErpActionProposal.status.in_(_DECIDABLE), ErpActionProposal.expires_at.isnot(None),
                    ErpActionProposal.expires_at <= now)
            .with_for_update(skip_locked=True).all())


def locked_with_order(session: Any, actions: list[str]) -> list[Any]:
    """그 할 일들의 열린 · 실패한 제안과 주문 ``(제안, 주문)``. 제안 줄만 잠그고 주문 줄은 잠그지 않는다."""
    return (session.query(ErpActionProposal, Order).join(Order, Order.id == ErpActionProposal.order_id)
            .filter(ErpActionProposal.status.in_(_DECIDABLE), ErpActionProposal.action.in_(actions))
            .with_for_update(skip_locked=True, of=ErpActionProposal).all())
