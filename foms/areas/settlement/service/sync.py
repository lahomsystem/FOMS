"""네이버 정산 동기화가 어디까지 왔는지 알려 준다."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session, scoped_session

from foms.areas.settlement.queries.sync import latest_run
from foms.core.clock import now_utc_naive

__all__ = ["CHANNEL", "latest_progress"]

#: 정산을 받아 오는 채널. 지금은 네이버 하나뿐이다.
CHANNEL = "NAVER"


def latest_progress(db: Session | scoped_session) -> dict[str, Any] | None:
    """가장 최근 실행을 화면이 쓰는 모양으로 돌려준다. 한 번도 돌지 않았으면 None 이다.

    시각은 UTC 다. 아직 끝나지 않은 실행의 걸린 시간은 지금까지로 센다.
    """
    run = latest_run(db, CHANNEL)
    if run is None:
        return None
    seconds = ((run.finished_at or now_utc_naive()) - run.started_at).total_seconds()
    return {
        "run_id": run.id,
        "status": run.status,
        "trigger": run.trigger,
        "started_at": run.started_at.isoformat(),
        "finished_at": run.finished_at.isoformat() if run.finished_at else None,
        "elapsed_seconds": int(max(0, seconds)),
        "error": run.error,
        "progress": _progress(run.stats),
    }


def _progress(stats: Any) -> dict[str, Any] | None:
    """실행 기록에서 진행 상황만 꺼낸다. 아직 적히지 않았거나 꼴이 다르면 None 이다."""
    progress = stats.get("progress") if isinstance(stats, dict) else None
    return progress if isinstance(progress, dict) else None
