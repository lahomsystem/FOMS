"""지난 기간의 네이버 주문을 다시 훑어 빠진 것을 채운다."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from functools import partial
from typing import Any, Callable, Optional

from sqlalchemy.orm import Session

from foms.areas.naver.queries.job_state import saved_state
from foms.areas.naver.service.client import NaverCommerceClient
from foms.areas.naver.service.client_base import KST, MAX_WINDOW, iter_time_windows
from foms.areas.naver.service.failure_reason import stopped_because
from foms.areas.naver.service.ingest import sync_naver_orders
from foms.areas.naver.service.ingest_feed import SyncResult
from foms.core.settings import write_setting

logger = logging.getLogger("foms.services.integrations.naver_commerce.backfill")

#: 소급 수집이 어디까지 됐는지 적는 ``SystemSetting`` 키. 평소 수집이 어디까지 받았는지
#: (``naver_sync_watermark``)를 건드리지 않도록 따로 둔다.
SETTING_KEY = "naver_backfill_state"

#: 소급 수집 한 번에 훑을 수 있는 가장 긴 기간. 넘으면 돌리지 않고 거절한다.
#: 말없이 잘라서 돌리면 사람은 전부 받은 줄 안다.
MAX_RANGE = timedelta(days=90)

#: 네이버를 부르는 사이에 쉬는 시간(초). 우리 앱은 모든 API 를 합쳐 1초에 두 번까지만 부를 수 있고,
#: 넘긴 호출은 429 로 실패한다.
CALL_INTERVAL_SECONDS = 0.5


@dataclass
class BackfillResult:
    """소급 수집을 한 번 돌린 집계. 로그와 화면에 쓴다."""

    windows: int = 0            # 훑은 구간 수
    changed: int = 0            # 바뀌었다고 알려 온 건수
    candidates: int = 0         # 그중 결제가 끝난(PAYED) 건수
    fetched: int = 0            # 상세를 실제로 받아온 건수
    collected: int = 0          # 새로 저장한 연결 줄 수
    skipped: int = 0            # 이미 있어서 건너뛴 건수
    pending_review: int = 0     # 우리 주문 칸으로 옮기지 못해 보류한 건수
    claims_refreshed: int = 0   # 지난 취소 · 반품을 반영한 건수
    claims_flagged: int = 0     # 그중 지금 취소 · 반품 상태인 건수
    errors: list[str] = field(default_factory=list)
    done_through: Optional[str] = None  # 마지막으로 끝낸 구간의 끝(ISO)

    def as_dict(self) -> dict[str, Any]:
        """JSON 으로 내보낼 dict."""
        return {
            "windows": self.windows,
            "changed": self.changed,
            "candidates": self.candidates,
            "fetched": self.fetched,
            "collected": self.collected,
            "skipped": self.skipped,
            "pending_review": self.pending_review,
            "claims_refreshed": self.claims_refreshed,
            "claims_flagged": self.claims_flagged,
            "errors": list(self.errors),
            "done_through": self.done_through,
        }


class BackfillRangeError(ValueError):
    """요청한 기간이 비었거나, 미래이거나, 너무 길다."""


def read_window_start(session: Session) -> str:
    """마지막 소급 수집이 어디서부터 훑었는지(ISO 문자열, 없으면 빈 문자열).

    발송할 주문을 고르는 코드는 화면 요청을 읽지 못하게 막혀 있어 ``request`` 라는 글자도
    담을 수 없다. 그래서 칸 이름은 상태를 가진 이 모듈만 안다.

    Args:
        session: DB 세션.

    Returns:
        구간 시작 ISO 문자열 또는 빈 문자열.
    """
    return str((read_state(session) or {}).get("requested_from") or "")


def read_state(session: Session) -> dict[str, Any]:
    """저장된 소급 수집 상태를 준다(없으면 빈 dict).

    Args:
        session: DB 세션.

    Returns:
        상태 dict.
    """
    return saved_state(session, SETTING_KEY)


def _write_state(session: Session, state: dict[str, Any]) -> None:
    """소급 수집 상태를 적는다. 줄이 없으면 만든다. commit 은 부르는 쪽이 한다."""
    write_setting(session, SETTING_KEY, state,
                  description="네이버 과거 주문 소급 수집(백필) 상태 (NAVER-INGEST-BACKFILL)")


def _aware(value: datetime) -> datetime:
    """시간대가 없으면 KST 를 붙인다."""
    return value if value.tzinfo else value.replace(tzinfo=KST)


def validate_range(start: datetime, end: datetime, *, now: datetime) -> tuple[datetime, datetime]:
    """요청한 기간을 검사해 ``(시작, 끝)`` 을 돌려준다.

    Args:
        start: 구간 시작.
        end: 구간 끝.
        now: 현재 시각. 끝이 미래인지 볼 때 쓴다.

    Returns:
        시간대를 붙인 ``(start, end)``.

    Raises:
        BackfillRangeError: 시작이 끝과 같거나 뒤일 때, 끝이 미래일 때, :data:`MAX_RANGE` 보다 길 때.
    """
    begin, finish, current = _aware(start), _aware(end), _aware(now)
    if begin >= finish:
        raise BackfillRangeError("시작이 끝보다 뒤입니다. 날짜를 다시 확인해 주세요.")
    if finish > current:
        raise BackfillRangeError("끝이 미래입니다. 아직 오지 않은 구간은 긁을 수 없습니다.")
    if finish - begin > MAX_RANGE:
        raise BackfillRangeError(
            f"한 번에 훑을 수 있는 최대 기간은 {MAX_RANGE.days}일입니다. "
            "구간을 나눠 실행해 주세요."
        )
    return begin, finish


def run_backfill(
    session: Session, *, start: datetime, end: datetime, client: Any = None,
    dry_run: bool = False, now: Optional[datetime] = None,
    sleep: Callable[[float], Any] = time.sleep,
) -> dict[str, Any]:
    """``[start, end]`` 를 하루씩 나눠 지난 주문을 모은다. commit 도 이 함수가 한다.

    하루치가 끝날 때마다 commit 하고 어디까지 했는지 적으므로, 중간에 죽어도 이미 받은 원본은 남는다.
    평소 수집이 어디까지 받았는지는 건드리지 않는다. 같은 주문이 두 번 들어가는 것은 평소 수집과 똑같이 막는다.

    Args:
        session: DB 세션.
        start: 구간 시작(보통 90일 전).
        end: 구간 끝.
        client: 넘기지 않으면 환경변수로 만든다. 그 환경변수는 WORKER 에만 있다.
        dry_run: True 면 조회까지만 하고 아무것도 만들지 않는다.
        now: 현재 시각. 시험할 때 바꿔 넣는다.
        sleep: 호출 사이에 쉬는 함수. 시험할 때 바꿔 넣는다.

    Returns:
        기간과 집계를 담은 dict. 하루라도 실패하면 거기서 멈추고 ``failed`` 에 까닭을 담는다.

    Raises:
        BackfillRangeError: 기간이 규칙에 맞지 않을 때. 네이버를 부르기 전에 거절한다.
    """
    current = _aware(now or datetime.now(KST))
    begin, finish = validate_range(start, end, now=current)
    api = client if client is not None else NaverCommerceClient()

    result = BackfillResult()
    payload: dict[str, Any] = {
        "window": {"from": begin.isoformat(), "to": finish.isoformat()},
        "dry_run": bool(dry_run),
    }
    _mark_running(session, begin=begin, finish=finish, now=current, dry_run=dry_run)
    session.commit()

    record = partial(_record, session, result, begin=begin, finish=finish, now=current, dry_run=dry_run)
    failed = _sweep_windows(session, result, record, api=api, begin=begin, finish=finish,
                            now=current, dry_run=dry_run, sleep=sleep)
    record(finished=True, failed=failed)
    session.commit()
    payload.update(result.as_dict())
    if failed is not None:
        payload["failed"] = failed
    return payload


def _sweep_windows(
    session: Session, result: BackfillResult, record: Callable[..., None], *, api: Any,
    begin: datetime, finish: datetime, now: datetime, dry_run: bool, sleep: Callable[[float], Any],
) -> Optional[str]:
    """하루씩 나눈 구간을 차례로 훑으며 하나 끝날 때마다 commit 한다.

    Returns:
        끝까지 갔으면 ``None``. 실패하면 그 구간을 되돌리고 까닭을 돌려주며, 뒤 구간은 훑지 않는다.
    """
    for index, (window_start, window_end) in enumerate(
        iter_time_windows(begin, finish, MAX_WINDOW), start=1
    ):
        if index > 1:
            # 구간 사이에도 쉰다. 쉬지 않으면 1초에 두 번이라는 호출 한도를 넘길 수 있다.
            sleep(CALL_INTERVAL_SECONDS)
        try:
            window_result = sync_naver_orders(
                session, client=api, start=window_start, end=window_end,
                dry_run=dry_run, now=now, notify_claims=False,
                collect_all=True, mark_reviewed=True,
            )
        except Exception as exc:  # noqa: BLE001 — 한 창의 실패가 앞 창의 성과를 지우지 않게
            session.rollback()
            reason = stopped_because(exc)
            result.errors.append(f"{window_start.isoformat()}~{window_end.isoformat()}: {reason}")
            logger.error("[NAVER][백필] 창 실패 %s ~ %s: %s",
                         window_start.isoformat(), window_end.isoformat(), exc, exc_info=True)
            return reason
        _add_window(result, window_result, window_end)
        record(finished=False)
        session.commit()
        logger.info("[NAVER][백필] 창 %d 완료 %s ~ %s — 신규 %d건(누적 %d)",
                    index, window_start.isoformat(), window_end.isoformat(),
                    window_result.collected, result.collected)
    return None


def _add_window(result: BackfillResult, window: SyncResult, window_end: datetime) -> None:
    """구간 하나의 집계를 전체 집계에 더하고 어디까지 끝냈는지 적는다."""
    result.windows += 1
    result.changed += window.changed
    result.candidates += window.candidates
    result.fetched += window.fetched
    result.collected += window.collected
    result.skipped += window.skipped
    result.pending_review += window.pending_review
    result.claims_refreshed += window.claims_refreshed
    result.claims_flagged += window.claims_flagged
    result.errors.extend(window.errors)
    result.done_through = window_end.isoformat()


def _mark_running(session: Session, *, begin: datetime, finish: datetime,
                  now: datetime, dry_run: bool) -> None:
    """시작했다고 먼저 적는다. 그래야 화면에서 요청한 사람이 돌고 있는 줄 안다."""
    state = read_state(session)
    state.update({
        "running": True,
        "started_at": now.isoformat(),
        "requested_from": begin.isoformat(),
        "requested_to": finish.isoformat(),
        "dry_run": bool(dry_run),
        "done_through": None,
        "last_error": None,
        "last_summary": None,
    })
    state["rev"] = int(state.get("rev") or 0) + 1
    _write_state(session, state)


def _record(session: Session, result: BackfillResult, *, begin: datetime, finish: datetime,
            now: datetime, dry_run: bool, finished: bool, failed: Optional[str] = None) -> None:
    """어디까지 했는지, 끝났는지를 적는다. 구간이 끝날 때마다 한 번 부른다."""
    state = read_state(session)
    state.update({
        "running": not finished,
        "requested_from": begin.isoformat(),
        "requested_to": finish.isoformat(),
        "dry_run": bool(dry_run),
        "done_through": result.done_through,
        "last_summary": result.as_dict(),
        "updated_at": now.isoformat(),
    })
    if finished:
        state["finished_at"] = now.isoformat()
    if failed is not None:
        state["last_error"] = str(failed)[:2000]
    state["rev"] = int(state.get("rev") or 0) + 1
    _write_state(session, state)
