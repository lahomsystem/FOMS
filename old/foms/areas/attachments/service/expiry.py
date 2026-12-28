"""다 올리지 않고 버려둔 올리기 표와 임시 첨부를 치운다."""

from __future__ import annotations

import datetime
from typing import Callable

from sqlalchemy import or_, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from foms.core.clock import now_utc_naive
from foms.core.db import hold_lock
from foms.core.jobs import enqueue_side_effect
from models import OrderItemIdentity, UploadDraft, UploadTicket

_SCAN_LOCK = "upload_expiry_scan"
_STORAGE_DELETE = "STORAGE_DELETE"
DEFAULT_SCAN_LIMIT = 100


def _is_pg(engine: Engine) -> bool:
    """엔진 dialect 가 PostgreSQL 인지(advisory lock/SKIP LOCKED 적용 여부)."""
    return engine.dialect.name == "postgresql"


def _claim_expired_tickets(session: Session, *, now: datetime.datetime, limit: int,
                           pg: bool) -> int:
    """만료·item-은퇴 ISSUED 티켓을 EXPIRED 로 claim 하고 STORAGE_DELETE 를 enqueue.

    Returns:
        전이·enqueue 한 티켓 수.
    """
    retired_ids = select(OrderItemIdentity.id).where(
        OrderItemIdentity.is_active.is_(False))
    query = session.query(UploadTicket).filter(
        UploadTicket.state == "ISSUED",
        or_(
            UploadTicket.expires_at < now,
            UploadTicket.item_id.in_(retired_ids),
        ),
    ).order_by(UploadTicket.expires_at.asc()).limit(limit)
    if pg:
        query = query.with_for_update(skip_locked=True)

    tickets = query.all()
    for ticket in tickets:
        ticket.state = "EXPIRED"
        ticket.row_version = (ticket.row_version or 0) + 1
        enqueue_side_effect(
            session,
            source_domain="UPLOAD_TICKET",
            source_id=ticket.id,
            effect_type=_STORAGE_DELETE,
            payload={"object_key": ticket.object_key, "order_id": ticket.order_id},
            dedupe_key=f"upload_ticket:{ticket.id}",
            provider_idempotency_key=f"upload_ticket:{ticket.id}",
            now=now,
        )
    return len(tickets)


def _claim_expired_drafts(session: Session, *, now: datetime.datetime, limit: int,
                          pg: bool) -> tuple[int, int]:
    """만료 DRAFT 를 CANCELLED 로 claim 하고 object_key 별 STORAGE_DELETE 를 enqueue.

    Returns:
        ``(전이한 draft 수, enqueue 한 STORAGE_DELETE 수)``.
    """
    query = session.query(UploadDraft).filter(
        UploadDraft.state == "DRAFT",
        UploadDraft.expires_at < now,
    ).order_by(UploadDraft.expires_at.asc()).limit(limit)
    if pg:
        query = query.with_for_update(skip_locked=True)

    drafts = query.all()
    deletes = 0
    for draft in drafts:
        for object_key in (draft.object_keys or []):
            enqueue_side_effect(
                session,
                source_domain="UPLOAD_DRAFT",
                source_id=draft.id,
                effect_type=_STORAGE_DELETE,
                payload={"object_key": object_key, "order_id": draft.order_id},
                dedupe_key=f"upload_draft:{draft.id}:{object_key}",
                provider_idempotency_key=f"upload_draft:{draft.id}:{object_key}",
                now=now,
            )
            deletes += 1
        # terminal 전이로 재-scan 을 막는다(만료 DRAFT 는 finalize 불가라 정리 안전).
        draft.state = "CANCELLED"
        draft.row_version = (draft.row_version or 0) + 1
    return len(drafts), deletes


def _expire_all(session: Session, *, now: datetime.datetime, limit: int, pg: bool) -> dict:
    """표와 임시 첨부를 한 번에 저장한다. 하나라도 틀어지면 둘 다 남지 않는다."""
    tickets = _claim_expired_tickets(session, now=now, limit=limit, pg=pg)
    drafts, draft_deletes = _claim_expired_drafts(session, now=now, limit=limit, pg=pg)
    session.commit()
    return {
        "skipped": 0,
        "tickets_expired": tickets,
        "drafts_expired": drafts,
        "storage_deletes": tickets + draft_deletes,
    }


def run_upload_expiry_scan_once(
    engine: Engine,
    *,
    limit: int = DEFAULT_SCAN_LIMIT,
    now_fn: Callable[[], datetime.datetime] = now_utc_naive,
) -> dict:
    """기한이 지난 올리기 표와 임시 첨부를 치우고, 올라간 파일은 지우도록 줄 세운다.

    뒤에서 도는 일꾼이 5분마다 부른다. 여러 대가 함께 불러도 한 대만 하고, 다시 불러도 같은 것을 두 번 줄 세우지 않는다.

    Args:
        engine: 일꾼이 쓰는 DB.
        limit: 이번에 치울 표와 임시 첨부의 수. 저마다 이만큼까지 한다.
        now_fn: 지금 시각을 주는 함수. 시험에서 바꾼다.

    Returns:
        ``{"skipped", "tickets_expired", "drafts_expired", "storage_deletes"}``. 다른 대가 하고 있으면 ``skipped`` 만 1 이다.
    """
    with Session(engine) as session, hold_lock(session, _SCAN_LOCK) as held:
        if not held:
            return {"skipped": 1, "tickets_expired": 0, "drafts_expired": 0, "storage_deletes": 0}
        return _expire_all(session, now=now_fn(), limit=limit, pg=_is_pg(engine))
