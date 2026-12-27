"""처리하다 멈춘 접수를 다시 살린다."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import func

from foms.persistence.main.models import ChannelInboundEventLog

logger = logging.getLogger("foms.services.channel_inbound")

#: '처리 중'(worker_processing)으로 이 시간 넘게 묵은 접수는 멈춘 것으로 보고, 같은 웹훅이 다시 오면 다시 처리한다.
#: 근거: 처리 작업의 제한 시간이 5분(``enqueue_channeltalk_inbound`` 의 ``job_timeout``)이라 5분이 지나면 원래
#: 작업은 이미 죽어 있다 — 그 두 배를 잡아 느린 정상 처리와 겹치지 않게 한다. 배포로 작업이 잘리면 '처리 중'
#: 으로 영영 남았고, 재수신은 끝난 것으로 보고 무시됐다.
WORKER_PROCESSING_STALE_MINUTES = 10


def _reclaim_stale_processing(db: Any, log_id: int) -> bool:
    """오래 멈춘 '처리 중' 접수를 다시 처리할 수 있게 ``received`` 로 되돌린다.

    '처리 중' 이 된 시각은 ``processed_at`` 에 적어 둔다(:func:`process_inbound_job` — 끝나면 끝난 시각으로 덮는다).
    적어 둔 시각이 없는 옛 행은 ``received_at`` 으로 잰다. 상태와 시각을 조건으로 건 한 번의 UPDATE 라 같은
    웹훅이 동시에 두 번 와도 한쪽만 되살린다.

    Args:
        db: DB 세션.
        log_id: 접수 행 id.

    Returns:
        이번 호출이 되살렸으면 True(제한 시간 안이거나 다른 호출이 먼저 되살렸으면 False).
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
