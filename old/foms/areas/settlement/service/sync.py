"""네이버 정산 동기화를 대기열에 넣고, 어디까지 왔는지 알려 준다."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from sqlalchemy.orm import Session, scoped_session

from foms.areas.settlement.queries.sync import latest_run
from foms.areas.settlement.schemas import NAVER_CHANNEL
from foms.core.auth import log_access
from foms.core.clock import now_utc_naive
from foms.core.jobs import NAVER_SETTLE_JOB_ID, SETTLE_ENQUEUE_QUEUED, enqueue_naver_settle_sync
from foms.services.integrations.naver_commerce.settle_sync import default_sync_window

__all__ = [
    "STATE_DUPLICATE",
    "STATE_QUEUED",
    "STATE_UNAVAILABLE",
    "backfill_start",
    "latest_progress",
    "request_sync",
]

#: 대기열에 넣은 결과 세 가지.
STATE_QUEUED = SETTLE_ENQUEUE_QUEUED
STATE_DUPLICATE = "duplicate"
STATE_UNAVAILABLE = "unavailable"

#: 결과마다 기록 글 뒤에 붙이는 말.
_AUDIT_SUFFIX = {STATE_QUEUED: "", STATE_DUPLICATE: "(이미 대기 중)", STATE_UNAVAILABLE: "(연결 안 됨)"}

#: 지난 기간을 다시 받을 때 거슬러 갈 수 있는 날수. 화면에서 고를 수 있는 구간과 폭이 같다.
#: 그보다 옛날은 잘못 고른 것이기 쉬워, 하루 호출 한도를 쓰기 전에 막는다.
_BACKFILL_MAX_DAYS_BACK = 400


def backfill_start(raw: Any, today: date) -> str | None:
    """요청에 적힌 다시 받기 시작일을 ``YYYY-MM-DD`` 로 돌려준다. 비어 있으면 None 이다.

    Raises:
        ValueError: 날짜 꼴이 아니거나 오늘부터 400일 안이 아니다. 글은 직원이 그대로 읽는다.
    """
    text = str(raw or "").strip()
    if not text:
        return None
    try:
        day = date.fromisoformat(text[:10])
    except ValueError:
        raise ValueError(f"backfill_from 는 2026-09-02 형식의 날짜여야 합니다: {text!r}") from None
    floor = today - timedelta(days=_BACKFILL_MAX_DAYS_BACK)
    if day < floor:
        raise ValueError(
            f"backfill_from 은 {floor.isoformat()} 이후여야 합니다(최대 {_BACKFILL_MAX_DAYS_BACK}일 소급).")
    if day > today:
        raise ValueError("backfill_from 은 오늘 이전이어야 합니다.")
    return day.isoformat()


def request_sync(actor_user_id: int, backfill_from: str | None, today: date) -> tuple[str, str | None]:
    """동기화를 대기열에 넣고 누가 눌렀는지 적는다. (결과, 작업 이름)을 돌려준다.

    넣지 못했어도 적는다. 눌렀는데 왜 돌지 않았는지 기록으로 되짚어야 해서다.
    작업 이름은 이번에 새로 넣었을 때만 있다.
    """
    state, job_id = _enqueue(actor_user_id, backfill_from)
    window_from, window_to = _sync_window(today, backfill_from)
    log_access(
        "네이버 정산 동기화 요청" + _AUDIT_SUFFIX[state],
        actor_user_id,
        action="NAVER_SETTLE_SYNC_REQUEST",
        target_type="settlement_channel",
        detail={"queued": state == STATE_QUEUED, "reason": state,
                "backfill_from": backfill_from, "channel": NAVER_CHANNEL,
                "job_id": job_id, "from": window_from, "to": window_to},
    )
    return state, job_id


def _enqueue(actor_user_id: int, backfill_from: str | None) -> tuple[str, str | None]:
    """대기열에 넣는다. 실제 호출은 뒤에서 도는 일꾼 서버만 할 수 있다."""
    state = enqueue_naver_settle_sync(actor_user_id=actor_user_id, backfill_from=backfill_from)
    return state, (NAVER_SETTLE_JOB_ID if state == STATE_QUEUED else None)


def _sync_window(today: date, backfill_from: str | None) -> tuple[str, str]:
    """이번에 받아 올 구간. 일꾼 서버와 같은 함수로 셈해야 기록이 실제와 어긋나지 않는다."""
    start, end = default_sync_window(today, date.fromisoformat(backfill_from) if backfill_from else None)
    return start.isoformat(), end.isoformat()


def latest_progress(db: Session | scoped_session) -> dict[str, Any] | None:
    """가장 최근 실행을 화면이 쓰는 모양으로 돌려준다. 한 번도 돌지 않았으면 None 이다.

    시각은 UTC 다. 아직 끝나지 않은 실행의 걸린 시간은 지금까지로 센다.
    """
    run = latest_run(db, NAVER_CHANNEL)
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
