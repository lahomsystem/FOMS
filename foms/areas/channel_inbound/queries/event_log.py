"""접수 기록을 찾고 남기고, 처리하다 멈춘 접수를 다시 살린다."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta

from sqlalchemy import func
from sqlalchemy.orm import Session, scoped_session

from foms.persistence.main.models import ChannelInboundEventLog

logger = logging.getLogger("foms.services.channel_inbound")

#: '처리 중'(worker_processing)으로 이 시간 넘게 묵은 접수는 멈춘 것으로 보고, 같은 웹훅이 다시 오면 다시 처리한다.
#: 처리하는 일은 5분이 지나면 끊기므로 그 두 배로 잡아, 느리지만 멀쩡한 처리와 겹치지 않게 한다.
WORKER_PROCESSING_STALE_MINUTES = 10


def find_by_dedupe_key(db: Session | scoped_session, dedupe_key: str) -> ChannelInboundEventLog | None:
    """같은 글을 이미 접수했으면 그 줄을 준다."""
    return db.query(ChannelInboundEventLog).filter_by(dedupe_key=dedupe_key).first()


def add_event_log(db: Session | scoped_session, log: ChannelInboundEventLog) -> ChannelInboundEventLog:
    """접수 한 줄을 저장한다."""
    db.add(log)
    db.commit()
    return log


def reclaim_stale_processing(db: Session | scoped_session, log_id: int) -> bool:
    """오래 멈춘 '처리 중' 접수를 다시 처리할 수 있게 ``received`` 로 되돌린다.

    '처리 중'이 된 시각은 ``processed_at`` 에 있고, 적혀 있지 않으면 받은 시각으로 잰다. 조건을 건 UPDATE 한 번이라
    같은 웹훅이 동시에 두 번 와도 한쪽만 되살린다.

    Returns:
        이번에 되살렸으면 True. 아직 시간이 안 됐거나 다른 쪽이 먼저 되살렸으면 False.
    """
    cutoff = datetime.now() - timedelta(minutes=WORKER_PROCESSING_STALE_MINUTES)
    updated = (
        db.query(ChannelInboundEventLog)
        .filter(
            ChannelInboundEventLog.id == log_id,
            ChannelInboundEventLog.status == "worker_processing",
            func.coalesce(ChannelInboundEventLog.processed_at, ChannelInboundEventLog.received_at) < cutoff,
        )
        .update({"status": "received"}, synchronize_session=False)
    )
    db.commit()
    if updated:
        logger.warning(
            "[Inbound] Log %s 이 처리 중으로 %s분 넘게 멈춰 있어 다시 처리합니다.", log_id, WORKER_PROCESSING_STALE_MINUTES
        )
    return bool(updated)
