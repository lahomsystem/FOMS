"""문장으로 고치기 분석 — WORKER 줄 일."""

from __future__ import annotations

import datetime
import logging
from typing import Any, Optional

from foms.areas.knowledge.service.change.change_request import analyze_closed
from foms.areas.knowledge.service.change.change_request_store import ANALYZING, ANALYZING_AT, CLAIMED, save_bundle
from foms.core.db import db_session
from foms.persistence.brain.models import BrainChangeRequest
from models import User

logger = logging.getLogger(__name__)
__all__ = ["SKIPPED", "run_change_request", "run_change_request_job"]
SKIPPED = "skipped"


def run_change_request(session: Any, request_id: Any, *, client: Any = None,
                       now: Optional[datetime.datetime] = None) -> str:
    """묶음 하나 분석(한 번만) — 닫은 상태 또는 :data:`SKIPPED`. 세션을 커밋한다."""
    row = session.get(BrainChangeRequest, int(request_id), with_for_update=True, populate_existing=True)
    bundle = (row.bundle or {}) if row is not None else {}
    claimed = bundle.get(CLAIMED)
    if row is None or row.status != ANALYZING or (claimed is not None and claimed == bundle.get(ANALYZING_AT)):
        session.rollback()
        logger.info("[문장으로 고치기 줄 일] 건너뜀 request=%s status=%s", request_id,
                    row.status if row is not None else None)
        return SKIPPED
    save_bundle(row, {**bundle, CLAIMED: bundle.get(ANALYZING_AT)})
    session.commit()  # 잡은 표시 — 같은 분석의 둘째 일은 여기서 멈춘다
    user = session.get(User, row.created_by)
    row = analyze_closed(session, row, user, client=client, now=now)
    session.commit()
    logger.info("[문장으로 고치기 줄 일] 끝 request=%s status=%s code=%s", row.id, row.status, row.error_code)
    return row.status


def run_change_request_job(request_id: int) -> str:
    """RQ 줄 일 본체 — 세션을 열고 :func:`run_change_request` 한 번(WORKER 의 큐 소비자가 꺼낸다)."""
    session = db_session()
    try:
        return run_change_request(session, int(request_id))
    finally:
        session.close()
        db_session.remove()
