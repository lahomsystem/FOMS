"""어디까지 모았는지 적어 두고 다음에 모을 구간을 정한다."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any, Optional

from sqlalchemy.orm import Session

from foms.areas.naver.queries.job_state import saved_state
from foms.areas.naver.service.client_base import KST
from foms.core.settings import write_setting

logger = logging.getLogger("foms.services.integrations.naver_commerce.watermark")

SETTING_KEY = "naver_sync_watermark"

#: 어디까지 받았는지 적어 둔 시각이 없을 때(처음 돌릴 때) 되돌아볼 길이. 하루보다 앞선 주문은
#: 이미 손으로 넣었으므로 자동으로 모으지 않는다.
DEFAULT_LOOKBACK = timedelta(hours=24)

#: 조회 끝을 지금보다 이만큼 앞당긴다. 방금 바뀐 주문은 네이버 조회에 늦게 나타나므로,
#: "지금"까지 조회하면 경계에 걸친 주문을 이번에도 다음에도 놓칠 수 있다.
END_SAFETY_MARGIN = timedelta(minutes=1)


def read_state(session: Session) -> dict[str, Any]:
    """저장된 수집 상태를 준다(없으면 빈 dict)."""
    return saved_state(session, SETTING_KEY)


def read_watermark(session: Session) -> Optional[datetime]:
    """마지막으로 성공한 구간의 끝 시각(KST). 없으면 None."""
    raw = read_state(session).get("last_success_to")
    if not raw:
        return None
    try:
        parsed = datetime.fromisoformat(str(raw))
    except ValueError:
        logger.warning("[NAVER] 워터마크 파싱 실패(무시하고 기본 구간 사용): %r", raw)
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=KST)


def resolve_window(
    session: Session, *, now: datetime, lookback: timedelta = DEFAULT_LOOKBACK
) -> tuple[datetime, datetime]:
    """이번에 훑을 ``(시작, 끝)`` 구간을 정한다.

    지난번에 받은 데부터(적어 둔 것이 없으면 ``now - lookback``) ``now - END_SAFETY_MARGIN`` 까지다.
    구간이 24시간을 넘어도 여기서 자르지 않는다. 클라이언트가 하루씩 나눠 조회한다.

    Args:
        session: DB 세션.
        now: 현재 시각. 시간대가 없으면 KST 로 본다.
        lookback: 지난번에 받은 시각이 없을 때 되돌아볼 길이.

    Returns:
        ``(start, end)``. ``start >= end`` 면 이번에는 조회할 것이 없다.
    """
    current = now if now.tzinfo else now.replace(tzinfo=KST)
    end = current - END_SAFETY_MARGIN
    start = read_watermark(session) or (current - lookback)
    return (start, end)


def advance(
    session: Session, *, success_to: datetime, summary: Optional[dict] = None,
    now: Optional[datetime] = None,
) -> None:
    """성공한 구간의 끝을 어디까지 받았는지로 적는다. 이미 적힌 시각보다 앞이면 그대로 둔다.

    Args:
        session: DB 세션. commit 은 부르는 쪽이 한다.
        success_to: 성공한 구간의 끝.
        summary: 마지막 실행 집계. 관리 화면에 보인다.
        now: 실행 시각으로 적을 현재 시각.
    """
    aware = success_to if success_to.tzinfo else success_to.replace(tzinfo=KST)
    previous = read_watermark(session)
    if previous is not None and aware <= previous:
        return
    state = read_state(session)
    state["last_success_to"] = aware.isoformat()
    state["last_run_at"] = (now or datetime.now(KST)).isoformat()
    state["last_error"] = None
    if summary is not None:
        state["last_summary"] = summary
    _write(session, state)


def record_failure(session: Session, *, error: str, now: Optional[datetime] = None) -> None:
    """실패를 적는다. 어디까지 받았는지는 고치지 않으므로 다음 실행이 같은 구간을 다시 받는다."""
    state = read_state(session)
    state["last_error"] = str(error)[:2000]
    state["last_run_at"] = (now or datetime.now(KST)).isoformat()
    _write(session, state)


def _write(session: Session, state: dict[str, Any]) -> None:
    """수집 상태를 적는다. 줄이 없으면 만든다. commit 은 부르는 쪽이 한다."""
    write_setting(session, SETTING_KEY, state, description="네이버 스마트스토어 수집 워터마크 (NAVER-INGEST-01)")
