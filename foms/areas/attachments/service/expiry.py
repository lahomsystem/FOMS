"""다 올리지 않고 버려둔 올리기 표와 임시 첨부를 치운다."""

from __future__ import annotations

import datetime
from typing import Callable

from sqlalchemy import or_, select, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from foms.core.clock import now_utc_naive
from foms.core.jobs import enqueue_side_effect
from models import OrderItemIdentity, UploadDraft, UploadTicket

_UPLOAD_EXPIRY_LOCK_KEY = "foms:upload_expiry_scan"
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


def run_upload_expiry_scan_once(
    engine: Engine,
    *,
    limit: int = DEFAULT_SCAN_LIMIT,
    now_fn: Callable[[], datetime.datetime] = now_utc_naive,
) -> dict:
    """만료·orphan ticket/draft 를 bounded scan 으로 정리한다(SIDEFX worker 300s scan 이 호출).

    advisory lock 으로 replica 간 직렬화(못 잡으면 skip)하고, 티켓/드래프트 각각 최대
    ``limit`` 행을 claim → terminal 전이 + ``STORAGE_DELETE`` outbox enqueue 를 **한
    트랜잭션**으로 commit 한다(재호출 idempotent).

    Args:
        engine: 대상 DB 엔진(worker 소유).
        limit: 티켓/드래프트 각각 이번 scan 에서 처리할 최대 행 수(bounded).
        now_fn: 기준 시각 factory(테스트 주입용).

    Returns:
        ``{"skipped", "tickets_expired", "drafts_expired", "storage_deletes"}``. lock 을
        못 잡으면 ``{"skipped": 1, ...0}``.
    """
    pg = _is_pg(engine)
    session_local = sessionmaker(bind=engine)
    s = session_local()
    try:
        if pg:
            got = s.execute(
                text("SELECT pg_try_advisory_lock(hashtext(:k))"),
                {"k": _UPLOAD_EXPIRY_LOCK_KEY},
            ).scalar()
            if not got:
                return {"skipped": 1, "tickets_expired": 0,
                        "drafts_expired": 0, "storage_deletes": 0}
        try:
            now = now_fn()
            tickets = _claim_expired_tickets(s, now=now, limit=limit, pg=pg)
            drafts, draft_deletes = _claim_expired_drafts(s, now=now, limit=limit, pg=pg)
            s.commit()
            return {
                "skipped": 0,
                "tickets_expired": tickets,
                "drafts_expired": drafts,
                "storage_deletes": tickets + draft_deletes,
            }
        finally:
            if pg:
                s.execute(
                    text("SELECT pg_advisory_unlock(hashtext(:k))"),
                    {"k": _UPLOAD_EXPIRY_LOCK_KEY},
                )
                s.commit()
    finally:
        s.close()
