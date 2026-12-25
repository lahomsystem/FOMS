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
from foms.areas.naver.service.settle_pages import _SyncContext
from foms.areas.naver.service.settle_parts import (
    _sync_settle_case,
    _sync_settle_commission,
    _sync_settle_daily,
    _sync_vat_month,
    iter_days,
    resolve_vat_months,
    split_windows,
)
from foms.services.datetime_kst import now_utc_naive
from models import NAVER_SETTLE_CHANNEL_DEFAULT, NAVER_SETTLE_RUN_TRIGGERS, NaverSettleSyncRun

logger = logging.getLogger(__name__)


def default_sync_window(today: date, backfill_from: Optional[date]) -> tuple[date, date]:
    """이번 실행이 훑을 구간 ``(start, end)`` — ``backfill_from`` 또는 오늘-30, 그리고 오늘+14.

    :func:`run_settle_sync` 와 화면의 동기화 요청 감사 행(``foms/api/cs/settlement_channel.py``)이
    **같은 함수**를 부른다 — 식을 두 곳에 베끼면 한쪽에 클램프·보정이 붙는 날 감사 행이 조용히
    거짓이 된다(CFO 감사 E-02).

    Args:
        today: 오늘(KST 날짜).
        backfill_from: 소급 적재 시작일(없으면 기본 롤링 구간).

    Returns:
        ``(구간 시작, 구간 끝)`` — 끝 포함.
    """
    start = backfill_from or (today - timedelta(days=DEFAULT_ROLLING_DAYS))
    return start, today + timedelta(days=DEFAULT_FUTURE_DAYS)


def run_settle_sync(session: Session, client: Any, *, today: date, trigger: str,
                    actor_user_id: Optional[int] = None,
                    backfill_from: Optional[date] = None, dry_run: bool = False,
                    sleep: Callable[[float], Any] = time.sleep,
                    channel: str = NAVER_SETTLE_CHANNEL_DEFAULT) -> dict[str, Any]:
    """정산 동기화 1회 실행(커밋은 이 함수가 소유한다).

    구간은 기본 ``today-30 .. today+14``, ``backfill_from`` 이 있으면
    ``backfill_from .. today+14`` 를 30일 창으로 쪼개 순차로 돈다.

    Args:
        session: DB 세션.
        client: :class:`NaverCommerceClient` 또는 같은 계약의 객체.
        today: 오늘(KST 날짜).
        trigger: ``SCHEDULE``/``MANUAL``/``BACKFILL``.
        actor_user_id: 화면에서 누른 사람(기록용).
        backfill_from: 소급 적재 시작일(없으면 기본 구간).
        dry_run: True 면 **조회만** 하고 DB 에 아무것도 쓰지 않는다(이력 행도 없다).
        sleep: 호출 간격 대기 함수(테스트 주입용).
        channel: 채널 코드.

    Returns:
        ``{ok, status, run_id, dry_run, scope, stats, error}``.

    Raises:
        ValueError: ``trigger`` 가 허용 집합 밖일 때(호출 0회로 거절).
    """
    if trigger not in NAVER_SETTLE_RUN_TRIGGERS:
        raise ValueError(f"알 수 없는 실행 유형입니다: {trigger!r}")
    start, end = default_sync_window(today, backfill_from)
    scope = {"from": start.isoformat(), "to": end.isoformat(),
             "backfill_from": backfill_from.isoformat() if backfill_from else None,
             "trigger": trigger, "channel": channel}
    ctx = _SyncContext(session=session, client=client, today=today, channel=channel,
                       trigger=trigger, backfill=backfill_from is not None,
                       dry_run=bool(dry_run), sleep=sleep, now=now_utc_naive())
    # 같은 날짜 행을 지우고 다시 넣는 실행이 둘 겹치면 행이 두 벌 들어간다 — 하나만 돌린다.
    # dry_run 은 아무것도 쓰지 않으니 잠그지 않는다.
    with (nullcontext(True) if ctx.dry_run else settle_sync_lock(session)) as acquired:
        if not acquired:
            logger.info("[NAVER][정산] 다른 곳에서 정산 동기화가 돌고 있어 이번 실행은 건너뜁니다 (trigger=%s)", trigger)
            return {"ok": False, "status": SETTLE_SYNC_SKIPPED_LOCKED, "run_id": None, "dry_run": False,
                    "scope": scope, "stats": {}, "error": SETTLE_SYNC_SKIPPED_MESSAGE}
        if hasattr(client, "last_quota_limit_header"):
            # 지난 호출의 관측값이 남아 있으면 첫 호출부터 중단으로 오판한다.
            client.last_quota_limit_header = None
        _open_run(ctx, scope=scope, actor_user_id=actor_user_id)
        return _drive(ctx, start=start, end=end, scope=scope, backfill_from=backfill_from)


def _drive(ctx: _SyncContext, *, start: date, end: date, scope: dict,
           backfill_from: Optional[date]) -> dict[str, Any]:
    """구간을 실제로 훑고 결과를 확정한다(예외를 삼켜 상태로 바꾼다)."""
    # 진행 표시의 분모. 창을 어떻게 쪼개든 훑는 날짜의 총합은 같다.
    ctx.total_days = len(list(iter_days(start, end)))
    ctx.note_progress(phase="settle")
    try:
        for window_start, window_end in split_windows(start, end):
            _sync_window(ctx, window_start, window_end)
        for month_start, month_end in resolve_vat_months(
                read_settle_state(ctx.session), ctx.today,
                backfill_from=backfill_from):
            ctx.note_progress(phase="vat", day=month_start)
            _sync_vat_month(ctx, month_start, month_end)
            ctx.stats["vat_month"] = month_start.strftime("%Y-%m")
    except SettleSyncQuotaAborted as exc:
        return _finish(ctx, status="ABORTED_QUOTA", scope=scope, error=str(exc))
    except Exception as exc:  # noqa: BLE001 - 실패를 이력·상태로 남기고 반환한다
        logger.error("[NAVER][정산] 동기화 실패: %s", exc, exc_info=True)
        return _finish(ctx, status="FAILED", scope=scope, error=str(exc))
    return _finish(ctx, status="OK", scope=scope, error=None)


def _sync_window(ctx: _SyncContext, window_start: date, window_end: date) -> None:
    """창 하나를 훑는다: 일별 정산 1회 + 건별/수수료는 하루씩."""
    _sync_settle_daily(ctx, window_start, window_end)
    for day in iter_days(window_start, window_end):
        if ctx.skip_day(day):
            # 건너뛴 날도 분모에 들어 있다 — 안 세면 진행률이 100% 에 못 닿는다.
            ctx.note_progress(day=day, advance=True)
            continue
        _sync_settle_case(ctx, day)
        _sync_settle_commission(ctx, day)
        ctx.note_progress(day=day, advance=True)
    if not ctx.dry_run:
        # 창마다 커밋한다 — 중간에 멈춰도 여기까지 받은 것은 남는다.
        ctx.session.commit()
        # 여기까지의 소급 변경은 커밋됐다 — 뒤 창이 실패해도 되돌림 대상이 아니다.
        ctx.committed_retro = len(ctx.stats["retro_changes"])


def _open_run(ctx: _SyncContext, *, scope: dict, actor_user_id: Optional[int]) -> None:
    """실행 이력 행을 ``RUNNING`` 으로 연다(dry_run 은 아무것도 쓰지 않는다)."""
    if ctx.dry_run:
        return
    run = NaverSettleSyncRun(
        channel=ctx.channel, started_at=ctx.now, status="RUNNING", trigger=ctx.trigger,
        actor_user_id=actor_user_id, scope=dict(scope), stats=None, dry_run=False)
    ctx.session.add(run)
    ctx.session.commit()
    ctx.run_id = int(run.id)


def _discard_failed_window(ctx: _SyncContext) -> None:
    """실패한 창의 부분 교체를 버린다 — 창 단위 원자성(CFO 감사 F-04).

    일별은 창 전체를 먼저 교체하고 건별·수수료는 하루씩 교체하므로, 창 도중 예외가 나면
    세션에 **반쯤 교체된 파티션**이 남는다. 그것을 커밋하면 다음 OK 까지 일별↔건별이 어긋난
    채로 화면에 실린다(재현: 2일째 예외 → DAILY 는 새 run, CASE 는 하루만 새 run). 앞선 창들은
    :func:`_sync_window` 가 이미 커밋해 그대로 남는다.

    되돌린 소급 변경은 관측으로만 남기고(``retro_changes_rolled_back``) RETRO 예외 재료
    (``retro_changes``)에서는 **미커밋 몫만** 뺀다 — 앞 창에서 커밋된 소급 변경은 DB 가 이미 새 값이라
    다음 OK 실행이 다시 감지하지 못하므로 여기서 빼면 화면 RETRO 가 그 변화를 영구히 놓친다. 그래서
    실패 실행에서는 RETRO 와 ``SYNC_FAILED`` 가 공존한다(기본 05:30 실행도 창 2개다).

    Args:
        ctx: 실행 컨텍스트(세션·집계).
    """
    ctx.session.rollback()
    retro = list(ctx.stats.get("retro_changes") or [])
    ctx.stats["retro_changes_rolled_back"] = retro[ctx.committed_retro:]
    ctx.stats["retro_changes"] = retro[:ctx.committed_retro]


def _finish(ctx: _SyncContext, *, status: str, scope: dict,
            error: Optional[str]) -> dict[str, Any]:
    """이력 행과 워터마크를 마무리하고 반환 dict 을 만든다.

    ``OK`` 일 때만 성공 구간(coverage)과 ``last_ok_at`` 이 전진한다 — 쿼터 중단·실패는
    다음 실행이 같은 구간을 다시 훑도록 제자리에 둔다. 그 두 경우는 실패 창의 부분 교체를
    **먼저 되돌린 뒤**(:func:`_discard_failed_window`) 이력 행만 닫는다 — 이력 행은 별도
    커밋이라 화면이 실패를 본다. 반환 ``stats`` 는 되돌림 뒤의 것이다(run.stats 와 같다).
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
    except Exception as exc:  # noqa: BLE001 - 기록 실패가 이미 받은 적재를 되돌리지 않게
        ctx.session.rollback()
        logger.error("[NAVER][정산] 실행 기록 실패(적재는 유지): %s", exc, exc_info=True)
    return payload


def _close_run(ctx: _SyncContext, *, status: str, error: Optional[str]) -> None:
    """실행 이력 행을 종료 상태로 덮는다."""
    if ctx.run_id is None:
        return
    run = ctx.session.get(NaverSettleSyncRun, ctx.run_id)
    if run is None:
        return
    run.status = status
    run.finished_at = now_utc_naive()
    run.stats = dict(ctx.stats)
    run.error = (str(error)[:2000] if error else None)


def _write_watermark(ctx: _SyncContext, *, status: str, scope: dict,
                     error: Optional[str]) -> None:
    """상태 행을 갱신한다(성공했을 때만 구간을 전진시킨다)."""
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
        # 적재 범위는 실행 창의 **합집합**이다. 롤링 실행(오늘-30)이 앞선 백필(1월~)의 범위를
        # 덮어 "적재 구간 08-04~" 로 과소 표시하던 결함(2026-09-03). 파티션 교체는 창 안에서만
        # 일어나 창 밖 과거 행은 그대로 남으므로 표시도 그 사실을 따른다(ISO 날짜라 문자열 비교 = 날짜 비교).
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
