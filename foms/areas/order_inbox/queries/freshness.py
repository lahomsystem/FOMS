"""제안이 아직 쓸 만한지 가린다 — DB 를 읽고 쓰는 곳."""

from __future__ import annotations

import datetime
from typing import Any

from foms.areas.order_inbox.service.registry import dedupe_key
from foms.persistence.graft.models import ErpActionProposal
from foms.services.erp_actions import preview as fns
from foms.services.erp_actions.registry import STATUS_EXPIRED, STATUS_FAILED, STATUS_OPEN, STATUS_SUPERSEDED
from models import Order

_DECIDABLE = (STATUS_OPEN, STATUS_FAILED)


def is_stale(row: Any, order: Any) -> bool:
    """겹침 열쇠 상황이 있는 할 일인데 지금 주문의 상황으로 만든 열쇠가 제안의 열쇠와 다르면 참(실측 일정 · 시공일이 바뀜)."""
    current = fns.scope(row.action, order)
    if current is None or row.order_id is None:
        return False
    return dedupe_key(row.action, int(row.order_id), dict(row.params or {}), current) != row.dedupe_key


def close(session: Any, now: datetime.datetime) -> int:
    """기간이 지난 열린 · 실패한 제안 → ``expired``, 낡은 것 → ``superseded``. 바꾼 줄 수(커밋은 부르는 쪽).

    다른 쪽이 잠근 줄(승인 첫 걸음 중)은 건너뛴다. 낡음 판정은 상황 함수가 있는 할 일의 열린 · 실패한 제안만 읽는다(주문 줄은
    잠그지 않는다).
    """
    due = (session.query(ErpActionProposal)
           .filter(ErpActionProposal.status.in_(_DECIDABLE), ErpActionProposal.expires_at.isnot(None),
                   ErpActionProposal.expires_at <= now)
           .with_for_update(skip_locked=True).all())
    for row in due:
        row.status = STATUS_EXPIRED
    session.flush()
    scoped = [name for name, item in fns.FUNCTIONS.items() if item.scope is not None]
    rows = (session.query(ErpActionProposal, Order).join(Order, Order.id == ErpActionProposal.order_id)
            .filter(ErpActionProposal.status.in_(_DECIDABLE), ErpActionProposal.action.in_(scoped))
            .with_for_update(skip_locked=True, of=ErpActionProposal).all())
    stale = [row for row, order in rows if is_stale(row, order)]
    for row in stale:
        row.status = STATUS_SUPERSEDED
    session.flush()
    return len(due) + len(stale)
