"""네이버 정산 동기화 실행 러너 (SETTLE-CHANNEL-01 §4).

**WORKER 서비스에서만 돈다.** 커머스API센터 애플리케이션의 호출 IP 한도는 3개고 Railway
static outbound IP 도 서비스당 3개다. 정확히 3=3이라 여유가 없어, 네이버로 나가는 HTTP 는
WORKER 한 곳에서만 나가야 한다. web 에서 실행하면 등록되지 않은 IP 라 차단된다.

주기 배선은 자동 발송처리 러너(``run_naver_auto_dispatch.py``)와 **같은 구조**다 — FOMS 에는
인앱 스케줄러가 없고 새 인프라 의존성(rq-scheduler·외부 cron)은 만들지 않는다. ``--loop`` 는
앱을 1회만 부팅하고 짧은 간격으로 깨어나, **하루 한 번 정해진 시각 창에 들어왔을 때만**
실행한다.

새벽에 도는 이유: 정산 조회는 하루당 2회(건별·수수료) x 45일이라 호출이 100회 안팎이고,
사람이 화면을 쓰는 시간대와 겹치면 "지금 동기화" 를 눌러도 쿼터를 나눠 쓰게 된다.

시각 창을 쓰는 이유: 워커가 재시작하거나 루프가 밀리면 정확히 그 분에 못 깨어날 수 있다.
창(기본 10분) 안이면 실행하되 **하루 1회만**(:func:`should_run`) — 창 안 매 tick 실행은 run 을
5행 쌓아 예외 큐의 소급 변경을 지웠다(감사 F-07). 파티션 통째 교체라 재시작 뒤 창 안에서 한 번
더 돌아도 결과가 같다(멱등).

매월 1일 자동 백필(감사 B-01): 확정 구간(예정일+30일) 밖 날짜는 SCHEDULE 실행이 다시 읽지
않아 네이버 측 정정이 백필 없이는 영원히 안 들어온다. 그래서 ``--loop`` 는 KST 매월 1일 첫
실행을 **전월 1일부터** 백필(``trigger=BACKFILL``, ``scope.backfill_from``)로 돈다
(:func:`monthly_backfill_from`). 스위치 ``FOMS_NAVER_SETTLE_MONTHLY_BACKFILL``(기본 ``1``,
``0`` 이면 끔). 명시 ``--backfill-from`` 이 있으면 그 값이 우선한다.

사용 예 (PowerShell 5.x)::

    python scripts/maintenance/run_naver_settle_sync.py --once --dry-run --json
    python scripts/maintenance/run_naver_settle_sync.py --once --json
    python scripts/maintenance/run_naver_settle_sync.py --once --backfill-from 2026-06-04 --json
    python scripts/maintenance/run_naver_settle_sync.py --loop --at 05:30 --json
"""
import argparse
import json
import logging
import os
import sys
import time
import traceback
from datetime import date, datetime, timedelta
from typing import Any, Optional

sys.path.append(
    os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
)

from app import app  # noqa: E402
from db import engine, get_db  # noqa: E402
from foms.services.datetime_kst import get_today_kst, now_kst  # noqa: E402
from foms.services.feature_flags import env_bool  # noqa: E402
from foms.services.integrations.naver_commerce.client import (  # noqa: E402
    NaverCommerceClient,
)
from foms.services.integrations.naver_commerce.settle_sync import (  # noqa: E402
    SETTLE_SYNC_SKIPPED_LOCKED,
    run_settle_sync,
)
from foms.services.loop_heartbeat import (  # noqa: E402
    capture_exception,
    emit_heartbeat,
    init_sentry_once,
)
from foms.services.sidefx_worker import WORKER_KIND_NAVER_SETTLE_SYNC  # noqa: E402

_LOGGER = logging.getLogger("naver_settle_sync")

#: 이 루프의 heartbeat PK 값. 정본은 sidefx_worker 의 WORKER_KIND_SPECS 등록부다.
HEARTBEAT_WORKER_KIND = WORKER_KIND_NAVER_SETTLE_SYNC

#: --loop 이 깨어나는 간격(초). 시각 창 판정만 하므로 짧아도 비용이 없다.
DEFAULT_TICK_SECONDS = 60

#: 시각 창 길이(분). 워커 재시작·루프 밀림으로 정각을 놓쳐도 이 안이면 실행한다.
DEFAULT_WINDOW_MINUTES = 10

#: 기본 실행 시각(KST) — 사람이 화면을 안 쓰는 시간대.
DEFAULT_AT = "05:30"


def _parse_args() -> argparse.Namespace:
    """CLI 인자를 읽는다(수동 점검 3종 + 배선 4종).

    Returns:
        파싱된 네임스페이스.
    """
    parser = argparse.ArgumentParser(
        description="Sync Naver settlement ledgers into FOMS on a daily schedule.")
    parser.add_argument("--once", action="store_true",
                        help="1회만 동기화(기본 동작 — 명시용 플래그).")
    parser.add_argument("--dry-run", action="store_true",
                        help="조회까지만 하고 DB 에 아무것도 쓰지 않는다(이력 행도 없다).")
    parser.add_argument("--json", action="store_true", help="기계 판독용 JSON 요약 출력.")
    parser.add_argument("--loop", action="store_true",
                        help="장기 실행 루프: 앱 1회 부팅 후 시각 창을 지킨다(start.sh 배선용).")
    parser.add_argument("--at", default=os.environ.get("FOMS_NAVER_SETTLE_SYNC_AT", DEFAULT_AT),
                        help=f"--loop 실행 시각 HH:MM (KST, 기본 {DEFAULT_AT}).")
    parser.add_argument("--window", type=int, default=DEFAULT_WINDOW_MINUTES,
                        help=f"시각 창 길이(분, 기본 {DEFAULT_WINDOW_MINUTES}).")
    parser.add_argument("--tick", type=int, default=DEFAULT_TICK_SECONDS,
                        help=f"--loop 이 깨어나는 간격(초, 기본 {DEFAULT_TICK_SECONDS}).")
    parser.add_argument("--backfill-from", default=None,
                        help="소급 적재 시작일 YYYY-MM-DD (지정하면 확정 구간도 다시 읽는다).")
    return parser.parse_args()


def parse_at(value: str) -> tuple[int, int]:
    """``HH:MM`` 을 ``(시, 분)`` 으로 — 형식이 틀리면 :class:`ValueError`.

    Args:
        value: ``"05:30"`` 형태.

    Returns:
        ``(hour, minute)``.

    Raises:
        ValueError: 형식·범위 오류(조용히 기본값으로 떨어지지 않는다 — 그러면 사람이
            적어 둔 시각과 실제 실행 시각이 말없이 갈린다).
    """
    hour_text, _, minute_text = str(value or "").partition(":")
    hour, minute = int(hour_text), int(minute_text)
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise ValueError(f"시각 범위를 벗어났다: {value!r}")
    return (hour, minute)


def in_window(now: datetime, at: tuple[int, int], window_minutes: int) -> bool:
    """지금이 실행 창 안인가.

    Args:
        now: 현재 시각(KST).
        at: ``(시, 분)``.
        window_minutes: 창 길이(분).

    Returns:
        창 안이면 True.
    """
    target = now.replace(hour=at[0], minute=at[1], second=0, microsecond=0)
    return target <= now < target + timedelta(minutes=max(1, window_minutes))


def should_run(now: datetime, at: tuple[int, int], window_minutes: int,
               last_run_day: Optional[date]) -> bool:
    """이번 tick 에 동기화를 돌릴지 — 창 안이고 **오늘 아직 안 돌았을 때**만.

    창(10분) 안에서 매 tick(60초) 실행하면 같은 동기화가 5번 돌아 run 이 5행 쌓이고, 예외 큐는
    최신 run 만 읽어 첫 run 의 소급 변경이 화면에서 사라진다(감사 F-07, 운영 run 19~23 실측).
    하루 1회 계약을 DB 가 아니라 프로세스 메모리로 지키는 이유: 러너는 워커 1대에서 하나만 돌고,
    재시작하면 창 안에서 한 번 더 도는 것이 멱등이라 무해하기 때문이다.

    Args:
        now: 현재 시각(KST).
        at: ``(시, 분)``.
        window_minutes: 창 길이(분).
        last_run_day: 마지막으로 동기화가 **반환된** KST 날짜(아직 없으면 None).

    Returns:
        창 안이고 ``last_run_day`` 가 오늘이 아니면 True.
    """
    return in_window(now, at, window_minutes) and last_run_day != now.date()


def records_day(result: dict) -> bool:
    """이번 반환 결과로 "오늘 돌았다" 를 기록할지.

    ``run_settle_sync`` 는 실패를 예외가 아니라 ``{"status": "FAILED"}`` 로 **반환**하므로
    반환됐다는 사실만으로 오늘 몫을 닫으면 05:31 일시 장애 한 번이 그날 동기화를 통째로 지운다
    (브리프 T3: 성공 시 기록, 실패 시 다음 tick 재시도). ``ABORTED_QUOTA`` 는 쿼터가 바닥난 것이라
    창 안 재시도가 헛돌고 쿼터만 더 깎으니 기록한다. FAILED 는 coverage 를 안 밀어 F-07(OK 뒤 OK)을
    되살리지 않고, 재시도 상한은 창 길이(창/tick 회)다. 다른 곳(화면의 [지금 동기화])이 돌고 있어
    건너뛴(``SKIPPED_LOCKED``) 것도 기록하지 않는다 — 그쪽이 실패로 끝나면 오늘 몫이 통째로 비기 때문이다.
    건너뛰기는 호출 0회라 다음 tick 재시도가 쿼터를 깎지 않는다.

    Args:
        result: ``run_settle_sync`` 반환 dict.

    Returns:
        ``status`` 가 ``FAILED`` · ``SKIPPED_LOCKED`` 가 아니면 True.
    """
    return result.get("status") not in ("FAILED", SETTLE_SYNC_SKIPPED_LOCKED)


def parse_backfill_from(value: Optional[str]) -> Optional[date]:
    """``--backfill-from`` 문자열을 날짜로(빈 값이면 None).

    Args:
        value: ``YYYY-MM-DD`` 또는 None.

    Returns:
        날짜 또는 None.

    Raises:
        ValueError: 형식 오류(조용히 무시하면 "백필했다"고 믿게 된다).
    """
    text = str(value or "").strip()
    if not text:
        return None
    return date.fromisoformat(text)


#: 매월 1일 첫 실행을 전월 1일부터 백필로 돌리는 스위치(감사 B-01). 기본 켜짐, ``0`` 이면 끔.
MONTHLY_BACKFILL_ENV = "FOMS_NAVER_SETTLE_MONTHLY_BACKFILL"


def monthly_backfill_enabled() -> bool:
    """월초 자동 백필 스위치 — ``env_bool(MONTHLY_BACKFILL_ENV, default=True)`` (feature_flags 관례).

    Returns:
        환경변수가 없거나 truthy(1/true/yes/on) 면 True, ``0``/``false`` 류면 False.
    """
    return env_bool(MONTHLY_BACKFILL_ENV, default=True)


def monthly_backfill_from(today: date, *, enabled: bool = True) -> Optional[date]:
    """KST 오늘이 1일이면 **전월 1일**, 아니면(또는 스위치가 꺼졌으면) None.

    확정 구간(예정일+30일) 밖 정정은 백필 없이는 영원히 안 들어온다(감사 B-01) — 월 마감 전
    전월 전체를 한 번 다시 읽는 운영 절차를 사람 기억에서 코드로 옮긴 것이다. 하루 1회 계약
    (:func:`should_run`·:func:`records_day`)은 그대로라 월초 백필도 그날 한 번만 돈다.

    Args:
        today: KST 오늘.
        enabled: 스위치 값(:func:`monthly_backfill_enabled`).

    Returns:
        전월 1일 또는 None.
    """
    if not enabled or today.day != 1:
        return None
    return (today.replace(day=1) - timedelta(days=1)).replace(day=1)


def _sync_once(dry_run: bool, backfill_from: Optional[date]) -> dict:
    """단일 실행(호출측이 app_context 보유). 커밋은 서비스가 소유한다."""
    db = get_db()
    try:
        return run_settle_sync(
            db, NaverCommerceClient(), today=get_today_kst(),
            trigger="BACKFILL" if backfill_from else "SCHEDULE",
            backfill_from=backfill_from, dry_run=dry_run)
    except Exception:
        db.rollback()
        raise


def _print_result(result: dict, as_json: bool) -> None:
    """결과를 사람/기계 판독 형식으로 출력."""
    if as_json:
        print(json.dumps(result, ensure_ascii=False, default=str), flush=True)
        return
    stamp = datetime.now().strftime("%H:%M:%S")
    stats = result.get("stats") or {}
    scope = result.get("scope") or {}
    print(f"[{stamp}] naver settle sync: status={result.get('status')} "
          f"range={scope.get('from')}~{scope.get('to')} "
          f"calls={stats.get('calls')} rows={stats.get('rows')} "
          f"retro={len(stats.get('retro_changes') or [])} "
          f"dry_run={result.get('dry_run')} error={result.get('error')}", flush=True)


def _count(value: Any) -> int:
    """집계값을 정수 하나로 접는다 — dict 면 값의 합, 숫자면 그대로, 그 외는 0.

    ``run_settle_sync`` 가 돌려주는 ``stats["calls"]``·``stats["rows"]`` 는 endpoint 별·table 별
    **dict** 다(``_SyncContext.stats`` 초기값 ``{"calls": {}, "rows": {}}``). 2026-09-10 까지는
    여기서 ``int(dict)`` 를 해 매일 05:30 정기 실행이 **성공한 직후** TypeError 로 루프가 죽었다
    (``docs/incidents/2026-09-10-settle-loop-dies-after-success-tick.md``).

    Args:
        value: 카운터 원본(dict·숫자·None).

    Returns:
        음수 아닌 정수 합계.
    """
    if isinstance(value, dict):
        return sum(_count(item) for item in value.values())
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (int, float)):
        return int(value)
    return 0


def _heartbeat_metadata(*, ran_now: bool, result, tick: int = 0) -> dict:
    """하트비트에 실을 집계값. 정산 금액·주문 식별자는 싣지 않는다(운영 감시용).

    Args:
        ran_now: 이번 tick 이 실제로 동기화를 돌렸는가(창 안 + 오늘 첫 실행).
        result: 돌렸으면 :func:`_sync_once` 결과, 아니면 ``None``.
        tick: 루프가 자는 간격(초) — 판정 예산의 근거로 신고한다.

    Returns:
        키 계약(``tests/domains/test_loop_heartbeat_wiring.py``)에 맞는 metadata.
    """
    payload = result or {}
    stats = payload.get("stats") or {}
    return {
        "interval_seconds": int(tick or 0),
        "ran": bool(ran_now),
        "status": payload.get("status") or None,
        "calls": _count(stats.get("calls")),
        "rows": _count(stats.get("rows")),
    }


def _safe_heartbeat_metadata(*, ran_now: bool, result, tick: int) -> dict:
    """metadata 조립이 터져도 하트비트는 나간다 — 조립 결함이 루프를 죽이면 안 된다.

    2026-09-10 사고: 조립의 TypeError 가 :func:`_run_loop` 의 예외 가드 **밖**에서 터져 루프
    프로세스가 죽었고, ``start.sh`` 백그라운드 루프에는 감독자가 없어 다음 WORKER 재배포까지
    하트비트가 STALE 이었다. 실패는 경고 로그 + Sentry 로 남기고, 집계값 0 인 **같은 키**의
    최소 metadata 를 싣는다(감시 표·키 계약이 그대로 읽는다).

    Args:
        ran_now: 이번 tick 이 동기화를 돌렸는가.
        result: :func:`_sync_once` 결과 또는 ``None``.
        tick: 루프 간격(초).

    Returns:
        조립 결과, 실패하면 최소 metadata.
    """
    try:
        return _heartbeat_metadata(ran_now=ran_now, result=result, tick=tick)
    except Exception as exc:  # noqa: BLE001 - 조립 결함이 생존 신호를 막으면 안 된다
        _LOGGER.warning("[naver-settle-sync] heartbeat metadata failed: %s", exc, exc_info=True)
        capture_exception()
        return {"interval_seconds": int(tick or 0), "ran": bool(ran_now), "status": None,
                "calls": 0, "rows": 0}


def _run_loop(args: argparse.Namespace) -> int:
    """앱 1회 부팅 후 tick 간격으로 깨어나 시각 창에서만, 하루 1회만 실행한다.

    실행 1회 실패가 루프를 죽이면 정산 동기화가 통째로 조용히 꺼진다 — 그래서 예외를
    삼키고 계속 돈다(사고는 로그로 남는다). 창 안에서는 하루 1회만 돈다(:func:`should_run`) —
    매 tick 돌면 run 이 5행 쌓이고, 최신 run 만 읽는 예외 큐에서 첫 run 의 소급 변경이
    사라진다(감사 F-07). 실패(FAILED) 로 돌아온 tick 은 오늘로 세지 않는다(:func:`records_day`).
    매월 1일 첫 실행은 전월 1일부터 백필로 돈다(:func:`monthly_backfill_from`, 감사 B-01) —
    명시 ``--backfill-from`` 이 있으면 그 값이 우선한다.
    """
    at = parse_at(args.at)
    backfill_from = parse_backfill_from(args.backfill_from)
    tick = max(5, int(args.tick))
    last_run_day: Optional[date] = None
    print(f"[naver-settle-sync] started (at={args.at} window={args.window}m tick={tick}s "
          f"monthly_backfill={'on' if monthly_backfill_enabled() else 'off'})",
          flush=True)
    while True:
        result = None
        ran_now = False
        try:
            now = now_kst()
            if should_run(now, at, args.window, last_run_day):
                ran_now = True
                # 매월 1일 첫 실행은 전월 1일부터 백필(감사 B-01). 명시 --backfill-from 이 우선.
                monthly = monthly_backfill_from(now.date(), enabled=monthly_backfill_enabled())
                with app.app_context():
                    result = _sync_once(args.dry_run, backfill_from or monthly)
                # OK·ABORTED_QUOTA 로 반환되면 오늘 몫은 끝(같은 창에서 되풀이하면 쿼터·run 행이
                # 배로 는다). FAILED 로 반환되면 기록하지 않아 다음 tick 이 다시 시도한다(:func:`records_day`).
                if records_day(result):
                    last_run_day = now.date()
                _print_result(result, args.json)
        except Exception:
            print("[naver-settle-sync] run failed:", flush=True)
            traceback.print_exc()
            capture_exception()
        # 창 밖이라 아무것도 안 한 tick 도 하트비트를 남긴다 — 안 그러면 하루 23시간 넘게
        # 낡아 보여 "죽었다" 와 구분되지 않는다.
        # 조립은 :func:`_safe_heartbeat_metadata` — 여기는 try 밖이라 조립이 터지면 루프가
        # 죽는다(2026-09-10 사고). emit_heartbeat 자체는 실패를 삼키고 경고만 남긴다.
        emit_heartbeat(engine, HEARTBEAT_WORKER_KIND,
                       metadata=_safe_heartbeat_metadata(ran_now=ran_now, result=result, tick=tick),
                       logger=_LOGGER)
        time.sleep(tick)


def run() -> int:
    """CLI 진입점.

    Returns:
        종료 코드. 0=성공, 1=실행은 됐으나 실패·중단(쿼터), 2=인자 오류.
    """
    # 이 프로세스의 Sentry 를 명시로 붙인다. 지금은 상단 ``from app import app`` 이
    # build_app -> init_sentry 를 태워 우연히 붙어 있지만(실측 is_active=True), 그 우연이
    # 사라지는 순간 capture_exception() 이 전부 no-op 이 된다 — 콜드스타트를 줄이려고
    # app import 를 걷어내는 것이 바로 이 러너류의 다음 개선 방향이다. 게이트는 이미 붙어
    # 있으면 다시 init 하지 않는다(loop_heartbeat.init_sentry_once). --loop 이 아니라
    # 여기 두는 이유: 손으로 1회 돌리는 운영 실행도 같은 관측을 받아야 한다.
    init_sentry_once(_LOGGER)
    args = _parse_args()
    try:
        backfill_from = parse_backfill_from(args.backfill_from)
    except ValueError as exc:
        print(f"[naver-settle-sync] --backfill-from 형식 오류: {exc}", flush=True)
        return 2
    if args.loop:
        return _run_loop(args)

    with app.app_context():
        result = _sync_once(args.dry_run, backfill_from)
    _print_result(result, args.json)
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    sys.exit(run())
