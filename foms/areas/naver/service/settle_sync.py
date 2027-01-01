"""정산 동기화를 처음부터 끝까지 돌린다."""

from __future__ import annotations

import logging

import time
from contextlib import nullcontext
from datetime import date, timedelta
from typing import Any, Callable, Optional

from sqlalchemy.orm import Session

from foms.areas.naver.queries.settle import read_settle_state, write_settle_state
from foms.areas.naver.queries.settle_lock import settle_sync_lock
from foms.areas.naver.schemas.settle_fields import (
    DEFAULT_FUTURE_DAYS,
    DEFAULT_ROLLING_DAYS,
    SETTLE_SYNC_SKIPPED_LOCKED,
    SETTLE_SYNC_SKIPPED_MESSAGE,
    SettleSyncQuotaAborted,
)
from foms.areas.naver.service.failure_reason import stopped_because
from foms.areas.naver.service.settle_pages import SyncContext
from foms.areas.naver.service.settle_parts import (
    sync_settle_case,
    sync_settle_commission,
    sync_settle_daily,
    sync_vat_month,
    iter_days,
    resolve_vat_months,
    split_windows,
)
from foms.services.datetime_kst import now_utc_naive
from models import NAVER_SETTLE_CHANNEL_DEFAULT, NAVER_SETTLE_RUN_TRIGGERS, NaverSettleSyncRun

logger = logging.getLogger("foms.services.integrations.naver_commerce.settle_sync")


def default_sync_window(today: date, backfill_from: Optional[date]) -> tuple[date, date]:
    """이번에 훑을 기간을 정한다. ``backfill_from`` (없으면 30일 전)부터 14일 뒤까지다.

    화면에서 동기화를 요청하면 ``foms/api/cs/settlement_channel.py`` 가 요청한 기간을 접속 기록에 남긴다.
    그 기간도 이 함수로 구한다. 계산을 두 곳에 따로 두면 한쪽만 고쳤을 때 기록이 실제와 달라진다.

    Args:
        today: 오늘(KST 날짜).
        backfill_from: 지난 기간을 다시 받을 때의 시작일(없으면 기본 기간).

    Returns:
        ``(시작일, 끝일)``. 끝일도 포함한다.
    """
    start = backfill_from or (today - timedelta(days=DEFAULT_ROLLING_DAYS))
    return start, today + timedelta(days=DEFAULT_FUTURE_DAYS)


def run_settle_sync(session: Session, client: Any, *, today: date, trigger: str,
                    actor_user_id: Optional[int] = None,
                    backfill_from: Optional[date] = None, dry_run: bool = False,
                    sleep: Callable[[float], Any] = time.sleep,
                    channel: str = NAVER_SETTLE_CHANNEL_DEFAULT) -> dict[str, Any]:
    """정산 동기화를 한 번 돌린다. commit 도 이 함수가 한다.

    기간은 :func:`default_sync_window` 가 정한다. 그 기간을 30일씩 나눠 차례로 받는다.

    Args:
        session: DB 세션.
        client: :class:`NaverCommerceClient` 또는 같은 메서드를 가진 객체.
        today: 오늘(KST 날짜).
        trigger: ``SCHEDULE``/``MANUAL``/``BACKFILL``.
        actor_user_id: 화면에서 누른 사람(기록용).
        backfill_from: 지난 기간을 다시 받을 때의 시작일(없으면 기본 기간).
        dry_run: True 면 조회만 하고 DB 에 아무것도 쓰지 않는다. 실행 기록도 남기지 않는다.
        sleep: 호출 사이에 쉬는 함수. 시험할 때 바꿔 넣는다.
        channel: 채널 코드.

    Returns:
        ``{ok, status, run_id, dry_run, scope, stats, error}``.

    Raises:
        ValueError: ``trigger`` 가 정해 둔 값이 아닐 때. 네이버를 부르기 전에 거절한다.
    """
    if trigger not in NAVER_SETTLE_RUN_TRIGGERS:
        raise ValueError(f"알 수 없는 실행 유형입니다: {trigger!r}")
    start, end = default_sync_window(today, backfill_from)
    scope = {"from": start.isoformat(), "to": end.isoformat(),
             "backfill_from": backfill_from.isoformat() if backfill_from else None,
             "trigger": trigger, "channel": channel}
    ctx = SyncContext(session=session, client=client, today=today, channel=channel,
                       trigger=trigger, backfill=backfill_from is not None,
                       dry_run=bool(dry_run), sleep=sleep, now=now_utc_naive())
    # 같은 날짜의 줄을 지우고 다시 넣는 일이 둘 겹치면 줄이 두 벌 들어가므로 하나만 돌린다.
    # dry_run 은 아무것도 쓰지 않으니 잠그지 않는다.
    with (nullcontext(True) if ctx.dry_run else settle_sync_lock(session)) as acquired:
        if not acquired:
            logger.info("[NAVER][정산] 다른 곳에서 정산 동기화가 돌고 있어 이번 실행은 건너뜁니다 (trigger=%s)", trigger)
            return {"ok": False, "status": SETTLE_SYNC_SKIPPED_LOCKED, "run_id": None, "dry_run": False,
                    "scope": scope, "stats": {}, "error": SETTLE_SYNC_SKIPPED_MESSAGE}
        if hasattr(client, "last_quota_limit_header"):
            # 지난번에 받은 값이 남아 있으면 첫 호출부터 한도에 걸린 줄 알고 멈춘다.
            client.last_quota_limit_header = None
        _open_run(ctx, scope=scope, actor_user_id=actor_user_id)
        return _drive(ctx, start=start, end=end, scope=scope, backfill_from=backfill_from)


def _drive(ctx: SyncContext, *, start: date, end: date, scope: dict,
           backfill_from: Optional[date]) -> dict[str, Any]:
    """기간을 훑고 결과를 적는다. 예외가 나면 밖으로 던지지 않고 실패 상태로 바꿔 돌려준다."""
    # 진행률을 셈할 때 쓰는 전체 날짜 수. 기간을 어떻게 나누든 같다.
    ctx.total_days = len(list(iter_days(start, end)))
    ctx.note_progress(phase="settle")
    try:
        for window_start, window_end in split_windows(start, end):
            _sync_window(ctx, window_start, window_end)
        for month_start, month_end in resolve_vat_months(
                read_settle_state(ctx.session), ctx.today,
                backfill_from=backfill_from):
            ctx.note_progress(phase="vat", day=month_start)
            sync_vat_month(ctx, month_start, month_end)
            ctx.stats["vat_month"] = month_start.strftime("%Y-%m")
    except SettleSyncQuotaAborted as exc:
        return _finish(ctx, status="ABORTED_QUOTA", scope=scope, error=str(exc))
    except Exception as exc:  # noqa: BLE001 — 실패를 이력·상태로 남기고 반환한다
        logger.error("[NAVER][정산] 동기화 실패: %s", exc, exc_info=True)
        return _finish(ctx, status="FAILED", scope=scope, error=stopped_because(exc))
    return _finish(ctx, status="OK", scope=scope, error=None)


def _sync_window(ctx: SyncContext, window_start: date, window_end: date) -> None:
    """나눈 구간 하나를 훑는다. 일별 정산은 한 번에, 건별 정산과 수수료는 하루씩 받는다."""
    sync_settle_daily(ctx, window_start, window_end)
    for day in iter_days(window_start, window_end):
        if ctx.skip_day(day):
            # 건너뛴 날도 전체 날짜 수에 들어 있어, 세지 않으면 진행률이 100% 가 되지 않는다.
            ctx.note_progress(day=day, advance=True)
            continue
        sync_settle_case(ctx, day)
        sync_settle_commission(ctx, day)
        ctx.note_progress(day=day, advance=True)
    if not ctx.dry_run:
        # 구간마다 commit 해서 중간에 멈춰도 여기까지 받은 것은 남긴다.
        ctx.session.commit()
        # 여기까지의 소급 변경은 저장됐으므로 뒤 구간이 실패해도 되돌리지 않는다.
        ctx.committed_retro = len(ctx.stats["retro_changes"])


def _open_run(ctx: SyncContext, *, scope: dict, actor_user_id: Optional[int]) -> None:
    """실행 기록 줄을 ``RUNNING`` 으로 만든다. dry_run 이면 아무것도 쓰지 않는다."""
    if ctx.dry_run:
        return
    run = NaverSettleSyncRun(
        channel=ctx.channel, started_at=ctx.now, status="RUNNING", trigger=ctx.trigger,
        actor_user_id=actor_user_id, scope=dict(scope), stats=None, dry_run=False)
    ctx.session.add(run)
    ctx.session.commit()
    ctx.run_id = int(run.id)


def _discard_failed_window(ctx: SyncContext) -> None:
    """실패한 구간에서 바꾸다 만 줄을 되돌린다.

    일별 정산은 구간 전체를 먼저 바꾸고 건별 정산과 수수료는 하루씩 바꾼다. 그래서 중간에 예외가 나면
    일별은 새 값인데 건별은 일부만 새 값인 상태가 된다. 이대로 commit 하면 다음에 성공할 때까지 화면의
    일별 금액과 건별 금액이 맞지 않는다. 앞 구간은 :func:`_sync_window` 가 이미 commit 해서 그대로 남는다.

    되돌린 소급 변경은 ``retro_changes`` 에서 빼고 ``retro_changes_rolled_back`` 에 적어 둔다. 앞 구간에서
    저장된 소급 변경은 빼지 않는다. DB 가 이미 새 값이라 다음 실행이 다시 찾아내지 못하므로, 여기서 빼면
    화면에 영영 나오지 않는다. 그래서 실패한 실행이라도 화면에 소급 변경과 ``SYNC_FAILED`` 가 함께 나올 수 있다.

    Args:
        ctx: 이번 실행의 값(세션 · 집계).
    """
    ctx.session.rollback()
    retro = list(ctx.stats.get("retro_changes") or [])
    ctx.stats["retro_changes_rolled_back"] = retro[ctx.committed_retro:]
    ctx.stats["retro_changes"] = retro[:ctx.committed_retro]


def _finish(ctx: SyncContext, *, status: str, scope: dict,
            error: Optional[str]) -> dict[str, Any]:
    """실행 기록과 어디까지 받았는지를 마저 적고 돌려줄 dict 를 만든다.

    받아 둔 기간과 ``last_ok_at`` 은 ``OK`` 일 때만 고친다. 호출 한도에 걸렸거나 실패했으면 바꾸다 만 줄을
    먼저 되돌리고(:func:`_discard_failed_window`), 실행 기록에 실패를 적어 따로 commit 한다. 그래야 화면에
    실패가 보인다. 돌려주는 ``stats`` 는 되돌린 뒤의 값이라 실행 기록의 ``stats`` 와 같다.
    """
    if not ctx.dry_run and status != "OK":
        _discard_failed_window(ctx)
    payload = {"ok": status == "OK", "status": status, "run_id": ctx.run_id,
               "dry_run": ctx.dry_run, "scope": dict(scope), "stats": dict(ctx.stats),
               "error": error}
    if ctx.dry_run:
        return payload
    try:
        _close_run(ctx, status=status, error=error)
        _write_watermark(ctx, status=status, scope=scope, error=error)
        ctx.session.commit()
    except Exception as exc:  # noqa: BLE001 — 기록 실패가 이미 받은 적재를 되돌리지 않게
        ctx.session.rollback()
        logger.error("[NAVER][정산] 실행 기록 실패(적재는 유지): %s", exc, exc_info=True)
    return payload


def _close_run(ctx: SyncContext, *, status: str, error: Optional[str]) -> None:
    """실행 기록 줄에 끝난 상태를 적는다."""
    if ctx.run_id is None:
        return
    run = ctx.session.get(NaverSettleSyncRun, ctx.run_id)
    if run is None:
        return
    run.status = status
    run.finished_at = now_utc_naive()
    run.stats = dict(ctx.stats)
    run.error = (str(error)[:2000] if error else None)


def _write_watermark(ctx: SyncContext, *, status: str, scope: dict,
                     error: Optional[str]) -> None:
    """동기화 상태를 고친다. 받아 둔 기간은 성공했을 때만 늘린다."""
    state = read_settle_state(ctx.session)
    state["rev"] = int(state.get("rev") or 0) + 1
    state["last_run_at"] = ctx.now.isoformat()
    state["last_status"] = status
    state["last_error"] = (str(error)[:2000] if error else None)
    state.setdefault("rolling_days", DEFAULT_ROLLING_DAYS)
    state.setdefault("future_days", DEFAULT_FUTURE_DAYS)
    state.setdefault("vat_final_month", None)
    if status == "OK":
        state["last_ok_at"] = ctx.now.isoformat()
        # 받아 둔 구간은 이제까지 돈 구간을 모두 합친 것이다. 구간 밖의 옛 줄은 지워지지 않고 남는다.
        # ISO 날짜라 글자로 견줘도 날짜로 견준 것과 같다.
        froms = [value for value in (state.get("coverage_from"), scope["from"]) if value]
        tos = [value for value in (state.get("coverage_to"), scope["to"]) if value]
        state["coverage_from"] = min(froms)
        state["coverage_to"] = max(tos)
        covered = ctx.stats.get("last_dates") or {}
        state["per_endpoint"] = {
            name: {"last_ok_date": covered.get(name) or scope["to"], "calls": int(count)}
            for name, count in (ctx.stats.get("calls") or {}).items()
        }
        if ctx.stats.get("vat_month"):
            state["vat_final_month"] = ctx.stats["vat_month"]
    write_settle_state(ctx.session, state)
