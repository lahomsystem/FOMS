"""다시 확인 — 낡음 날이 지났거나 다가오는 항목 묶음, 쓰인 횟수 순, '아직 맞음' 한 번."""

from __future__ import annotations

import datetime
from typing import Any, Optional

from sqlalchemy import and_, case, false, func, select, true

from foms.areas.knowledge.service.inbox.review_rules import clamp_ms
from foms.areas.knowledge.service.items.access import approver_layers
from foms.areas.knowledge.service.items.constants import CHANGE_OPEN, OWNER_ONLY_TYPES, RECHECK_SOON_DAYS, STATUS_ACTIVE
from foms.areas.knowledge.service.items.errors import BrainConflictError, BrainOpenProposalError, BrainPermissionError
from foms.areas.knowledge.service.items.labels import pref_of
from foms.areas.knowledge.service.items.read import visible_clauses
from foms.areas.knowledge.service.items.scope import Viewer, viewer_of
from foms.areas.knowledge.service.items.store import kst_day
from foms.areas.knowledge.service.items.usage import usage_sum, usage_total
from foms.areas.knowledge.service.propose.apply import ApplyResult, apply_change
from foms.areas.knowledge.service.propose.proposals import Proposer, propose_update
from foms.persistence.brain.models import BrainChange, BrainObject
from foms.services.datetime_kst import now_utc_naive

RECHECK_REASON = "다시 확인 — 아직 맞음"
MAX_ROWS = 100


def _decidable(viewer: Viewer) -> Any:
    """이 사람이 고침을 결정할 수 있는 항목(질의 조건 — 제안함과 같은 규칙)."""
    layers = approver_layers(viewer)
    if layers is None:
        return true()
    if not layers:
        return false()
    return and_(BrainObject.layer.in_(layers), BrainObject.item_type.notin_(sorted(OWNER_ONLY_TYPES)))


def _conditions(viewer: Viewer, today: datetime.date) -> list[Any]:
    """다시 볼 항목 조건 — 지금 줄 · 볼 수 있음 · 반영 · 낡음 날이 오늘 + 다가오는 날 수 안 · 결정할 수 있음."""
    horizon = today + datetime.timedelta(days=RECHECK_SOON_DAYS)
    return [*visible_clauses(viewer), BrainObject.status == STATUS_ACTIVE, BrainObject.stale_after.is_not(None),
            BrainObject.stale_after <= horizon, _decidable(viewer)]


def _open_change() -> Any:
    """그 항목에 열린 제안이 있나(상관 부분 질의)."""
    return select(BrainChange.id).where(BrainChange.item_key == BrainObject.item_key,
                                        BrainChange.status == CHANGE_OPEN).exists()


def recheck_counts(session: Any, viewer: Viewer, *, today: datetime.date) -> dict[str, Any]:
    """묶음 알림 재료 — ``{"overdue", "soon", "total", "line"}``(보기 범위 · 결정 가능으로 거른 수)."""
    overdue = func.sum(case((BrainObject.stale_after < today, 1), else_=0))
    row = session.execute(select(func.count(), overdue).where(*_conditions(viewer, today))).one()
    total, late = int(row[0] or 0), int(row[1] or 0)
    counts = {"overdue": late, "soon": total - late, "total": total}
    return {**counts, "line": summary_line(counts)}


def summary_line(counts: dict[str, int]) -> str:
    """묶음 알림 한 줄(폰 알림이 붙으면 이 글 하나만 보낸다)."""
    if not counts.get("total"):
        return "다시 확인할 지식이 없습니다."
    return (f"다시 확인할 지식 {counts['total']}건(확인일 지남 {counts['overdue']}건, "
            f"{RECHECK_SOON_DAYS}일 안에 확인할 지식 {counts['soon']}건)")


def recheck_list(session: Any, viewer: Viewer, *, today: datetime.date, limit: int = MAX_ROWS) -> dict[str, Any]:
    """다시 확인 목록 — 쓰인 횟수 많은 순(같으면 낡음 날 이른 순). 줄마다 열린 제안 여부(같은 질의).

    이름은 카드 제목과 같은 규칙(한글 이름표 먼저 — :func:`.labels.pref_of` · 이미 읽은 줄의 payload 칸에서)."""
    rows = session.execute(select(BrainObject, _open_change().label("open"), usage_sum().label("used"))
                           .where(*_conditions(viewer, today))
                           .order_by(usage_total().desc(), BrainObject.stale_after, BrainObject.item_key)
                           .limit(max(1, min(int(limit), MAX_ROWS)))).all()
    items = [{"key": row.item_key, "name": pref_of(row.name, row.payload), "type": row.item_type, "layer": row.layer,
              "brand": row.brand,
              "version": row.version, "usage_count": int(row.usage_count or 0) + int(used or 0),
              "checked_at": row.checked_at.isoformat() if row.checked_at else None,
              "stale_after": row.stale_after.isoformat(), "overdue": row.stale_after < today,
              "days": (row.stale_after - today).days, "open": bool(is_open), "snippet": (row.text or "")[:120]}
             for row, is_open, used in rows]
    return {"items": items, "counts": recheck_counts(session, viewer, today=today)}


def confirm_still_true(session: Any, key: str, *, actor: Any, version: Any, view_ms: Any = None,
                       now: Optional[datetime.datetime] = None) -> Optional[ApplyResult]:
    """'아직 맞음' — 확인 날만 오늘로 바꾸는 제안을 만들고 반영 동작으로 넣는다. 오늘 이미 확인했으면 ``None``.

    Raises:
        BrainPermissionError: 볼 수 없거나 없는 항목(호출자가 404).
        BrainConflictError: 화면의 판이 지금 판과 다르다.
        BrainOpenProposalError: 열린 제안이 있다(제안함에서 먼저).
    """
    now = now or now_utc_naive()
    viewer = viewer_of(actor)
    current = session.execute(select(BrainObject).where(BrainObject.item_key == key, *visible_clauses(viewer))
                              .with_for_update()).scalar_one_or_none()
    if current is None or viewer.user_id is None:
        raise BrainPermissionError("볼 수 없는 항목이다")
    if version != current.version:
        raise BrainConflictError(current.version)
    if session.execute(select(BrainChange.id).where(BrainChange.item_key == key,
                                                    BrainChange.status == CHANGE_OPEN).limit(1)).first():
        raise BrainOpenProposalError("열린 제안이 있다 — 제안함에서 먼저 결정한다")
    today = kst_day(now)
    if current.checked_at == today:
        return None
    change = propose_update(session, key=key, base_version=current.version, after={"checked_at": today.isoformat()},
                            reason=RECHECK_REASON, proposer=Proposer.user(viewer.user_id), now=now, known="",
                            action="recheck")
    detail = {"recheck": 1, **({"ms": clamp_ms(view_ms)} if clamp_ms(view_ms) is not None else {})}
    return apply_change(session, change.id, actor=actor, now=now, detail=detail, action="recheck")
