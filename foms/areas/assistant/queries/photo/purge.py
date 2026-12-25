"""[수정하기] 자세한 이유 사진 원본 지우기."""

from __future__ import annotations

import datetime
import logging
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

from sqlalchemy import select, update

from foms.persistence.main.models import CsAgentTurnPhoto

logger = logging.getLogger("foms.services.cs_agent.photo_purge")
__all__ = ["KEEP", "NOT_CLOUD", "PurgeResult", "due_filter", "purge_old_photos"]
KEEP = datetime.timedelta(days=90)
BATCH = 200
NOT_CLOUD = "storage_not_cloud"
_CLOUD = ("r2", "s3")


@dataclass
class PurgeResult:
    """밤 단계 한 번 — 지울 줄 · 지움 · 못 지움 수 · 멈춤 코드."""

    due: int = 0
    purged: int = 0
    failed: int = 0
    halted: Optional[str] = None
    extra: dict[str, Any] = field(default_factory=dict)

    def summary(self) -> dict[str, Any]:
        """로그 · 시험 재료(수 · 코드만)."""
        return {"due": self.due, "purged": self.purged, "failed": self.failed, "halted": self.halted}


def due_filter(now_utc: datetime.datetime) -> tuple[Any, ...]:
    """지울 줄 — 살아 있는 원본(key 있음 · 아직 안 지움)이고 올린 지 :data:`KEEP` 넘은 것."""
    return (CsAgentTurnPhoto.purged_at.is_(None), CsAgentTurnPhoto.storage_key.isnot(None),
            CsAgentTurnPhoto.created_at < now_utc - KEEP)


def purge_old_photos(session: Any, *, now_utc: datetime.datetime, apply: bool,
                     storage_factory: Callable[[], Any]) -> PurgeResult:
    """90일 지난 원본을 지운다(``apply`` 가 거짓이면 세기만). 커밋한다.

    Args:
        session: DB 세션.
        now_utc: 지금(UTC, 시간대 없음 — 표 칸과 같은 꼴).
        apply: 참이면 저장소에서 지우고 줄을 적는다.
        storage_factory: 저장소 어댑터를 만드는 함수(지울 줄이 있을 때만 부른다 — 시험은 가짜).

    Returns:
        :class:`PurgeResult`.
    """
    result = PurgeResult()
    rows = session.execute(select(CsAgentTurnPhoto.id, CsAgentTurnPhoto.storage_key)
                           .where(*due_filter(now_utc)).order_by(CsAgentTurnPhoto.id)).all()
    session.rollback()
    result.due = len(rows)
    if not rows or not apply:
        return result
    storage = storage_factory()
    if getattr(storage, "storage_type", "") not in _CLOUD:
        logger.error("[CS 사진 지우기] 저장소가 클라우드가 아니라 멈춘다 code=%s due=%d", NOT_CLOUD, result.due)
        result.halted = NOT_CLOUD
        return result
    photos = CsAgentTurnPhoto.__table__
    for start in range(0, len(rows), BATCH):
        for row in rows[start:start + BATCH]:
            if storage.delete_file(row.storage_key) is False:
                result.failed += 1
                continue
            session.execute(update(photos).where(photos.c.id == row.id, photos.c.purged_at.is_(None))
                            .values(storage_key=None, purged_at=now_utc))
            result.purged += 1
        session.commit()
    logger.info("[CS 사진 지우기] %s", result.summary())
    return result
