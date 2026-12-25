"""제안함에 보일 줄과 숫자를 만든다 — DB 를 읽고 쓰는 곳."""

from __future__ import annotations

import datetime
from typing import Any, Iterable

from sqlalchemy import false, func, select

from foms.areas.order_inbox.service.access import runnable_actions, scoped_reader
from foms.persistence.brain.models import BrainObject
from foms.persistence.graft.models import ErpActionProposal
from foms.services.brain.scope import scope_clause, viewer_of
from foms.services.brain.store import is_current
from foms.services.erp_actions.lifecycle import DECIDED_APPROVE, DECIDED_EDIT, DECIDED_REJECT
from models import Order, OrderFreelancerLink

RATE_DAYS = 14
EST_CARD_SECONDS = 30


def _scoped(query: Any, user: Any, statuses: Iterable[str]) -> Any:
    """볼 수 있는 제안만 — 실행할 수 있는 할 일 · 지워지지 않은 주문 · (프리랜서면) 자기 주문."""
    query = query.join(Order, Order.id == ErpActionProposal.order_id).where(
        ErpActionProposal.action.in_(runnable_actions(user)), ErpActionProposal.status.in_(tuple(statuses)),
        Order.not_deleted_filter())
    reader = scoped_reader(user)
    if reader is not None:
        query = query.where(ErpActionProposal.order_id.in_(
            select(OrderFreelancerLink.order_id).where(OrderFreelancerLink.user_id == reader)))
    return query


def _visible_brain_keys(session: Any, user: Any, rows: Iterable[ErpActionProposal]) -> set[str]:
    """근거 칩의 회사 지식 키 가운데 이 사람이 볼 수 있는 것(지금 판 · 보기 범위 — 질의 하나)."""
    keys = sorted({str(item.get("ref")) for row in rows for item in (row.evidence or [])
                   if isinstance(item, dict) and item.get("kind") == "brain"})
    if not keys:
        return set()
    viewer = viewer_of(user)
    clause = scope_clause(viewer, BrainObject.visibility) if viewer.internal else false()
    query = select(BrainObject.item_key).where(BrainObject.item_key.in_(keys), is_current(BrainObject), clause)
    return set(session.execute(query).scalars())


def _card_seconds(session: Any, now: datetime.datetime) -> int:
    """카드 한 장에 드는 시간(초) — 지난 2주 결정의 본 시간 평균, 없으면 :data:`EST_CARD_SECONDS`."""
    average = session.execute(select(func.avg(ErpActionProposal.view_ms)).where(
        ErpActionProposal.decided_at >= now - datetime.timedelta(days=RATE_DAYS),
        ErpActionProposal.view_ms.isnot(None))).scalar()
    return max(1, int(round(float(average) / 1000))) if average else EST_CARD_SECONDS


def approval_rate(session: Any, proposed_by: str, action: str, now: datetime.datetime,
                  days: int = RATE_DAYS) -> dict[str, Any]:
    """(AI 직원, 할 일)의 지난 ``days`` 일 결정 수 · 승인 수 · 비율(결정 0 이면 ``pct`` 는 ``None``)."""
    rows = session.execute(select(ErpActionProposal.decided_action, func.count(ErpActionProposal.id)).where(
        ErpActionProposal.proposed_by == proposed_by, ErpActionProposal.action == action,
        ErpActionProposal.decided_at >= now - datetime.timedelta(days=days),
        ErpActionProposal.decided_action.in_((DECIDED_APPROVE, DECIDED_EDIT, DECIDED_REJECT)),
    ).group_by(ErpActionProposal.decided_action)).all()
    counts = {name: int(n) for name, n in rows}
    approved = counts.get(DECIDED_APPROVE, 0) + counts.get(DECIDED_EDIT, 0)
    decided = approved + counts.get(DECIDED_REJECT, 0)
    return {"days": days, "decided": decided, "approved": approved,
            "pct": round(100 * approved / decided) if decided else None}
