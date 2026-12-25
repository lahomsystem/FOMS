"""네이버 정산 동기화의 실행 이력을 읽는다."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session, scoped_session

from models import NaverSettleSyncRun

__all__ = ["latest_run"]


def latest_run(db: Session | scoped_session, channel: str) -> NaverSettleSyncRun | None:
    """그 채널에서 번호가 가장 큰, 곧 마지막에 적힌 실행. 한 번도 돌지 않았으면 None 이다."""
    runs = select(NaverSettleSyncRun).where(NaverSettleSyncRun.channel == channel)
    return db.scalars(runs.order_by(NaverSettleSyncRun.id.desc()).limit(1)).first()
