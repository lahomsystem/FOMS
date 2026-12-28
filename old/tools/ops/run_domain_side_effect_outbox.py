"""domain side-effect outbox worker (SIDEFX-WORKER-01).

SIDEFX-00 outbox 를 소비하는 delivery/expiry/retention worker 다. 세 loop 를 한
프로세스에서 돌린다:

* delivery: ``--interval`` 초마다 PENDING 을 claim → 도메인 handler dispatch → DONE/재시도/DEAD.
* expiry scan: ``--expiry-scan-interval`` 초마다 만료 lease 회수(죽은 worker 회복).
* retention scan: ``--retention-scan-interval`` 초마다 terminal 행 purge(DONE 30d/DEAD 180d).
* 예약 공지 폰 알림 스캔: 60 초마다 게시가 시작된 미발송 공지를 바로 보낸다(공지 설계서 §7, REDIS 없이).

10 초마다 세 worker_kind heartbeat 를 upsert 하고, SIGTERM/SIGINT 에 graceful shutdown 한다.

**실 provider I/O 는 도메인 handler 몫**(하류 CHANNEL-WRITER-01·URGENT-CALL-01·NOTIFICATION).
이 프로세스는 mechanics 만 수행한다 — handler registry 가 비어 있으면(이 packet 만 배포된
상태) dispatch 가 NoHandler 로 재시도/DEAD 되므로 handler 배포 전에는 delivery 를 켜지 않는다.

현재 등록된 delivery handler(=delivery 를 켜도 DEAD 로 떨어지지 않는 effect_type):

* ``STORAGE_DELETE`` — :func:`foms.services.storage_delete_handler.handle_storage_delete`
  (WIZ-DELETE-01, 공용·source_domain 분기).
* ``GEOCODE`` — :func:`foms.services.geocode_delivery_handler.handle_geocode`
  (DATA-MEASUREMENT-01 소비단. 주소 변경 tx 가 예약한 행을 소비해 Order 좌표를 채운다).
* ``ALIMTALK_SEND`` — :func:`foms.services.alimtalk_delivery_handler.handle_alimtalk_send`
  (실측 예약 알림톡 자동 발송. 수동 발송은 요청 스레드 동기).
* ``REGIONAL_AUTO_SHARE`` — :func:`foms.services.orders.regional_auto_share_worker.handle_regional_auto_share`
  (지방 주문 도면 넘김 뒤 도면+계약서 알림톡 자동 발송. 실패는 재시도 없이 관리자 알림).
* ``MEAS_SAME_DAY_ALERT`` —
  :func:`foms.services.notifications.measure_same_day_delivery.handle_measure_same_day_alert`
  (당일 실측 긴급 추가 → 채널톡 긴급방. 화면·웹푸시는 웹 after_commit 이 보낸다).
* ``NOTIFICATION`` —
  :func:`foms.services.notifications.notification_push_delivery.handle_notification_push`
  (긴급 멘션 OS 웹 푸시. 30분 넘은 알림은 보내지 않는다).

그 밖의 effect_type(CACHE_INVALIDATE 등)은 아직 handler 가 없다 — 그 종류의
행이 쌓이는 도메인을 켜기 전에 handler 를 먼저 배포해야 한다.

배포: 별도 Railway service(설정 정본 ``tools/ops/railway_service_settings.py``), start command
``python tools/ops/run_domain_side_effect_outbox.py --loop --interval 5
--expiry-scan-interval 300 --retention-scan-interval 86400``.

exit code: 0 정상 종료(--once 완료 또는 graceful shutdown), 1 부팅/치명 오류.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import logging
import os
import signal
import socket
import sys
import threading
import time
import uuid
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from foms.services.datetime_kst import now_utc_naive  # noqa: E402
from foms.services.loop_heartbeat import capture_exception, init_sentry_once  # noqa: E402
from foms.services.sidefx_worker import (  # noqa: E402
    DEFAULT_BATCH_SIZE,
    DEFAULT_LEASE_SECONDS,
    DEFAULT_MAX_ATTEMPTS,
    HEARTBEAT_INTERVAL_SECONDS,
    WORKER_KIND_DELIVERY,
    WORKER_KIND_EXPIRY_SCAN,
    WORKER_KIND_RETENTION,
    make_engine_from_env,
    oldest_pending_lag_seconds,
    register_expiry_scan_provider,
    register_handler,
    run_delivery_once,
    run_expiry_scan_once,
    run_retention_once,
    upsert_heartbeat,
)
from foms.services.worker_watchdog import (  # noqa: E402
    is_enabled as watchdog_is_enabled,
    run_watchdog_once,
)
from foms.services.alimtalk_delivery_handler import handle_alimtalk_send  # noqa: E402
from foms.services.geocode_delivery_handler import handle_geocode
from foms.services.orders.regional_auto_share_worker import handle_regional_auto_share  # noqa: E402
from foms.services.orders.share_bundle_send import (  # noqa: E402
    AUTO_EFFECT_TYPE as REGIONAL_AUTO_SHARE_EFFECT_TYPE,
)
from foms.services.notifications.measure_same_day_delivery import (  # noqa: E402
    handle_measure_same_day_alert,
)
from foms.services.notifications.notification_push_delivery import (  # noqa: E402
    handle_notification_push,
)
from foms.services.notices.push import sweep_due_notice_pushes  # noqa: E402
from foms.services.record_only_effects import (
    CHANNEL_PUSH_RECORDED_EFFECT_TYPE,
    HOLD_NOTIFICATION_EFFECT_TYPE,
    LOGISTICS_NOTIFICATION_EFFECT_TYPE,
    STAGE_NOTIFICATION_EFFECT_TYPE,
    handle_record_only,
    handle_unimplemented_consumer,
)  # noqa: E402
from foms.services.storage_delete_handler import handle_storage_delete  # noqa: E402
from foms.services.upload_cleanup import run_upload_expiry_scan_once  # noqa: E402
from foms.services.integrations.kma.seoul_daily_weather import refresh_mid, refresh_short  # noqa: E402
from sqlalchemy.engine import Engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

_LOGGER = logging.getLogger("run_domain_side_effect_outbox")


def _owner_hash() -> str:
    """이 worker 인스턴스의 안정적 식별 해시(hostname:pid:uuid → sha256)."""
    raw = f"{socket.gethostname()}:{os.getpid()}:{uuid.uuid4()}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _parse_args(argv: Optional[list[str]] = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Domain side-effect outbox worker (SIDEFX-WORKER-01)."
    )
    p.add_argument("--loop", action="store_true",
                   help="장기 실행 루프. 미지정 시 delivery+expiry+retention 한 번만 돌고 종료(--once 동치).")
    p.add_argument("--once", action="store_true",
                   help="단발 실행(--loop 없이도 기본이 단발이나, 명시용).")
    p.add_argument("--interval", type=int, default=5,
                   help="delivery poll 간격(초, 기본 5, 최소 1).")
    p.add_argument("--expiry-scan-interval", type=int, default=300,
                   help="만료 lease 회수 scan 간격(초, 기본 300).")
    p.add_argument("--retention-scan-interval", type=int, default=86400,
                   help="retention purge scan 간격(초, 기본 86400).")
    p.add_argument("--lease-seconds", type=int, default=DEFAULT_LEASE_SECONDS,
                   help=f"claim lease 유효기간(초, 기본 {DEFAULT_LEASE_SECONDS}).")
    p.add_argument("--max-attempts", type=int, default=DEFAULT_MAX_ATTEMPTS,
                   help=f"이 횟수만큼 실패하면 DEAD(기본 {DEFAULT_MAX_ATTEMPTS}).")
    p.add_argument("--batch-size", type=int, default=DEFAULT_BATCH_SIZE,
                   help=f"delivery/reclaim 배치 크기(기본 {DEFAULT_BATCH_SIZE}).")
    p.add_argument("--retention-limit", type=int, default=1000,
                   help="retention 배치당 삭제 상한(기본 1000).")
    p.add_argument("--weather-interval", type=int, default=3600,
                   help="모바일 달력 서울 날씨(기상청 예보) 갱신 간격(초, 기본 3600, 0=끔). "
                        "KMA_APIHUB_KEY 가 없으면 호출 없이 건너뛴다.")
    return p.parse_args(argv)


class _Clock:
    """마지막 성공 scan 시각을 기록해 heartbeat lag 를 산출한다."""

    def __init__(self, now: datetime.datetime) -> None:
        self.last_expiry_scan_at = now
        self.last_retention_scan_at = now

    def scan_lag(self, last: datetime.datetime, now: datetime.datetime) -> int:
        return max(0, int((now - last).total_seconds()))


def _emit_heartbeats(engine: Engine, clock: _Clock) -> None:
    """세 worker_kind heartbeat 를 upsert 한다(delivery=pending lag, scan=마지막 scan 이후 lag)."""
    now = now_utc_naive()
    session_local = sessionmaker(bind=engine)
    s = session_local()
    try:
        pending_lag = oldest_pending_lag_seconds(s, now=now)
    finally:
        s.close()
    upsert_heartbeat(engine, WORKER_KIND_DELIVERY, oldest_lag_seconds=pending_lag, now=now)
    upsert_heartbeat(engine, WORKER_KIND_EXPIRY_SCAN,
                     oldest_lag_seconds=clock.scan_lag(clock.last_expiry_scan_at, now), now=now)
    upsert_heartbeat(engine, WORKER_KIND_RETENTION,
                     oldest_lag_seconds=clock.scan_lag(clock.last_retention_scan_at, now), now=now)


#: 워커 정지 감시 주기(초). 판정 임계값이 가장 짧은 kind 가 180초라 그보다 촘촘하면
#: 같은 사실을 반복해서 물을 뿐이다. 알림은 **상태 전이에서만** 나가므로 이 주기가
#: 알림 빈도를 정하지는 않는다.
WATCHDOG_INTERVAL_SECONDS = 60


def _run_watchdog(engine: Engine) -> None:
    """WORKER 컨테이너가 멎었는지 보고, 상태가 바뀌었으면 관리자에게 알린다.

    **여기서 도는 이유**: 감시자가 WORKER 안에 있으면 워커가 죽을 때 같이 죽는다
    (2026-09-08 사고에서 11분 동안 아무도 몰랐다). 이 프로세스는 별도 컨테이너다.
    기본은 켬 — ``FOMS_WORKER_WATCHDOG_ENABLED=0`` 으로만 끈다.
    """
    if not watchdog_is_enabled():
        return
    session_local = sessionmaker(bind=engine)
    s = session_local()
    try:
        result = run_watchdog_once(s)
        s.commit()
        if result["changed"]:
            _LOGGER.warning("[sidefx-worker] 워커 상태 전이 알림: %s", result["health"])
            _push_watchdog_notification(s, result.get("notification_id"))
    except Exception:
        s.rollback()
        raise
    finally:
        s.close()


#: 예약 공지 폰 알림 스캔 주기(초). 게시 시작 뒤 몇 분 늦어도 된다(사용자 결정 2026-11-02, 공지 설계서 §7).
NOTICE_PUSH_SWEEP_INTERVAL_SECONDS = 60


def _run_notice_push_sweep(engine: Engine) -> None:
    """게시가 시작됐는데 아직 안 보낸 공지를 받는 사람 폰으로 보낸다.

    이 컨테이너에는 REDIS 가 없어 RQ 를 거치지 않고 바로 보낸다(``enqueue=False``). 웹이 만들 때 이미 보낸 공지는
    ``push_sent_at`` 선점으로 건너뛴다.
    """
    session_local = sessionmaker(bind=engine)
    s = session_local()
    try:
        result = sweep_due_notice_pushes(s)
        if result["notices"] or result["expired"] or result["failed"]:
            _LOGGER.info("[sidefx-worker] 공지 폰 알림 스캔: %s", result)
    except Exception:
        s.rollback()
        raise
    finally:
        s.close()


def _push_watchdog_notification(session, notification_id) -> None:
    """워커 정지 알림만은 **rq 를 거치지 않고 여기서 바로** 웹푸시로 보낸다.

    다른 알림은 push job 을 큐에 넣는다. 이 알림은 그럴 수 없다 — 알리려는 사실 자체가
    "그 큐를 돌릴 워커가 죽었다" 라서, 큐에 넣으면 워커가 살아난 뒤에야 나간다(그때는
    이미 알릴 필요가 없다).

    push 실패가 감시를 멈추면 안 되므로 여기서 삼키지 않고 로그로 남기고 계속한다 —
    알림 행 자체는 이미 커밋돼 알림 센터에는 남아 있다.
    """
    if not notification_id:
        return
    try:
        from foms.services.notifications.push_sender import send_push_for_notification

        summary = send_push_for_notification(int(notification_id), session)
        session.commit()
        _LOGGER.info("[sidefx-worker] 워커 정지 push: %s", summary)
    except Exception:  # noqa: BLE001 - 알림 행은 이미 남았다. push 실패는 로그로.
        session.rollback()
        _LOGGER.exception("[sidefx-worker] 워커 정지 push 실패(알림 센터에는 남음)")
        capture_exception("worker-watchdog-push")


def _run_cycle(engine: Engine, args: argparse.Namespace, owner: str) -> dict:
    """delivery + expiry + retention 한 번씩 실행하고 결과를 반환(--once 용)."""
    delivery = run_delivery_once(
        engine, owner_hash=owner, lease_token_fn=lambda: str(uuid.uuid4()),
        lease_seconds=args.lease_seconds, max_attempts=args.max_attempts,
        batch_size=args.batch_size,
    )
    reclaim = run_expiry_scan_once(
        engine, max_attempts=args.max_attempts, batch_size=args.batch_size)
    retention = run_retention_once(engine, limit=args.retention_limit)
    _emit_heartbeats(engine, _Clock(now_utc_naive()))
    return {"delivery": delivery, "reclaim": reclaim, "retention": retention}


def _run_loop(engine: Engine, args: argparse.Namespace, owner: str,
              stop: threading.Event) -> int:
    """delivery 를 interval 마다, scan 은 각자 주기로, heartbeat 는 10 초마다 반복한다."""
    interval = max(1, args.interval)
    now = now_utc_naive()
    clock = _Clock(now)
    next_delivery = next_expiry = next_retention = next_heartbeat = time.monotonic()
    next_watchdog = time.monotonic()
    next_notice_push = time.monotonic()
    next_weather = time.monotonic()
    weather_session = sessionmaker(bind=engine)
    _LOGGER.info("[sidefx-worker] started owner=%s interval=%ds expiry=%ds retention=%ds",
                 owner[:12], interval, args.expiry_scan_interval, args.retention_scan_interval)
    while not stop.is_set():
        mono = time.monotonic()
        if mono >= next_delivery:
            _safe(lambda: run_delivery_once(
                engine, owner_hash=owner, lease_token_fn=lambda: str(uuid.uuid4()),
                lease_seconds=args.lease_seconds, max_attempts=args.max_attempts,
                batch_size=args.batch_size), "delivery")
            next_delivery = mono + interval
        if mono >= next_expiry:
            if _safe(lambda: run_expiry_scan_once(
                    engine, max_attempts=args.max_attempts, batch_size=args.batch_size),
                    "expiry-scan"):
                clock.last_expiry_scan_at = now_utc_naive()
            next_expiry = mono + max(1, args.expiry_scan_interval)
        if mono >= next_retention:
            if _safe(lambda: run_retention_once(engine, limit=args.retention_limit),
                     "retention-scan"):
                clock.last_retention_scan_at = now_utc_naive()
            next_retention = mono + max(1, args.retention_scan_interval)
        if mono >= next_heartbeat:
            _safe(lambda: _emit_heartbeats(engine, clock), "heartbeat")
            next_heartbeat = mono + HEARTBEAT_INTERVAL_SECONDS
        if mono >= next_watchdog:
            _safe(lambda: _run_watchdog(engine), "worker-watchdog")
            next_watchdog = mono + WATCHDOG_INTERVAL_SECONDS
        if mono >= next_notice_push:
            _safe(lambda: _run_notice_push_sweep(engine), "notice-push-sweep")
            next_notice_push = mono + NOTICE_PUSH_SWEEP_INTERVAL_SECONDS
        if args.weather_interval > 0 and mono >= next_weather:
            # 단기·중기를 따로 돌린다 — 한쪽이 실패해도 다른 쪽 저장은 남는다.
            _safe(lambda: _refresh_weather(weather_session, refresh_short, "short"), "weather-short")
            _safe(lambda: _refresh_weather(weather_session, refresh_mid, "mid"), "weather-mid")
            next_weather = mono + args.weather_interval
        stop.wait(min(interval, HEARTBEAT_INTERVAL_SECONDS))
    _LOGGER.info("[sidefx-worker] graceful shutdown")
    return 0


#: 기상청 연결 실패가 이만큼 **연달아** 나야 Sentry 로 보낸다(기본 주기 1시간 = 6시간).
#: 한두 번은 기상청 쪽 지연이다 — 10-14~11-02 운영 SIDEFX 에서 회차 30번꼴, 거의 다 5초 연결 초과였고
#: 다음 회차에 저절로 받았다. 달력은 저장된 값을 보이므로 몇 시간 늦어도 화면은 그대로다.
WEATHER_ALERT_STREAK = 6
_weather_net_fails: dict[str, int] = {}


def _refresh_weather(session_factory, refresh, label: str) -> None:
    """날씨 한 갈래(단기/중기)를 받아 저장하고 결과를 한 줄 남긴다(키·URL 은 찍지 않는다).

    연결·시간 초과는 경고 한 줄만 남기고, :data:`WEATHER_ALERT_STREAK` 번째 연속 실패에서만
    예외를 올려 ``_safe`` 가 Sentry 로 보내게 한다(연속 구간마다 한 번). 다른 예외는 그대로 올린다.
    """
    from requests.exceptions import ConnectionError as _NetError, Timeout as _NetTimeout

    try:
        with session_factory() as session:
            result = refresh(session)
    except (_NetError, _NetTimeout) as exc:
        fails = _weather_net_fails.get(label, 0) + 1
        _weather_net_fails[label] = fails
        if fails == WEATHER_ALERT_STREAK:
            raise
        _LOGGER.warning("[sidefx-worker] weather-%s network fail %d in a row: %s",
                        label, fails, type(exc).__name__)
        return
    _weather_net_fails[label] = 0
    _LOGGER.info("[sidefx-worker] weather-%s %s", label, result)


def _safe(fn, label: str) -> bool:
    """loop step 을 실행하고 예외를 삼키지 않고 로그로 남긴 뒤 계속한다(한 step 실패가 worker 를 죽이지 않게)."""
    try:
        fn()
        return True
    except Exception:  # noqa: BLE001 — 로그로 기록(삼키지 않음), 다음 주기에 재시도
        _LOGGER.exception("[sidefx-worker] %s step failed", label)
        # 로그만으로는 아무도 안 본다 — 이 프로세스는 app.py 를 안 거쳐서 지금까지
        # 여기서 터진 예외가 Sentry 에 한 건도 가지 않았다(2026-09-07 F-7).
        capture_exception()
        return False


def main(argv: Optional[list[str]] = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    init_sentry_once(_LOGGER)
    args = _parse_args(argv)
    owner = _owner_hash()
    # WIZ-DELETE-01(task #44): STORAGE_DELETE delivery handler 를 등록한다(공용·source_domain
    # 분기). 이게 없으면 STORAGE_DELETE 행이 NoHandler → 재시도 → DEAD 로 쌓인다. replace=True
    # 로 재시작·재-import 시 중복 등록을 idempotent 하게 처리한다.
    register_handler("STORAGE_DELETE", handle_storage_delete, replace=True)
    # DATA-MEASUREMENT-01: 주소 변경이 예약한 GEOCODE 행을 소비한다. 이게 없으면 운영에 쌓인
    # GEOCODE PENDING 이 NoHandler 로 10회 재시도 후 전부 DEAD 가 된다(readiness fail-closed).
    register_handler("GEOCODE", handle_geocode, replace=True)
    # 실측 알림톡 자동 발송. 이게 없으면 ALIMTALK_SEND 행이 NoHandler → DEAD.
    register_handler("ALIMTALK_SEND", handle_alimtalk_send, replace=True)
    # 지방 주문 도면 넘김 → 도면+계약서 알림톡 자동 발송. 이게 없으면 REGIONAL_AUTO_SHARE 행이 NoHandler → DEAD.
    register_handler(REGIONAL_AUTO_SHARE_EFFECT_TYPE, handle_regional_auto_share, replace=True)
    # 당일 실측 긴급 추가 → 채널톡 긴급방. 화면·웹푸시는 웹 after_commit(emit·RQ)이 보낸다.
    register_handler("MEAS_SAME_DAY_ALERT", handle_measure_same_day_alert, replace=True)
    # 긴급 멘션 OS 푸시(기존 결함 ②): 이 줄이 없으면 NOTIFICATION 행이 NoHandler → DEAD.
    register_handler("NOTIFICATION", handle_notification_push, replace=True)
    # SIDEFX-RECORDONLY-01: 배달할 일이 없는 기록 전용 effect. 등록하지 않으면 NoHandler 로
    # 10회 재시도 후 DEAD 로 쌓여 **진짜 실패를 덮는다**(운영 실측 1,188행, 2026-09-02).
    register_handler(CHANNEL_PUSH_RECORDED_EFFECT_TYPE, handle_record_only, replace=True)
    # 단계 전이 행: 소비자 미구현이라 배달할 곳이 없다. 등록하지 않으면 하루 약 6건이
    # DEAD 로 쌓여 dead_count 판정을 영구히 빨갛게 만들고 진짜 실패를 덮는다.
    # **알림을 구현하면 이 줄을 걷어내고 진짜 handler 를 등록한다.**
    register_handler(STAGE_NOTIFICATION_EFFECT_TYPE, handle_unimplemented_consumer,
                     replace=True)
    # 물류 상태·보류 전이 행도 같은 소비자 미구현이다(2026-10-16 부터 DEAD 로 쌓여 매일 점검 red).
    # **알림을 구현하면 이 줄을 걷어내고 진짜 handler 를 등록한다.**
    register_handler(LOGISTICS_NOTIFICATION_EFFECT_TYPE, handle_unimplemented_consumer,
                     replace=True)
    register_handler(HOLD_NOTIFICATION_EFFECT_TYPE, handle_unimplemented_consumer,
                     replace=True)
    # UPLOAD-02: 만료 ticket/draft cleanup 을 300s expiry scan 에 배선(별도 scheduler 없음).
    # replace=True 로 재시작·재-import 시 중복 등록을 idempotent 하게 처리한다.
    register_expiry_scan_provider("upload_expiry", run_upload_expiry_scan_once, replace=True)
    try:
        engine = make_engine_from_env()
    except Exception:
        _LOGGER.exception("[sidefx-worker] engine init failed")
        return 1
    try:
        if not args.loop:
            result = _run_cycle(engine, args, owner)
            _LOGGER.info("[sidefx-worker] once: %s", result)
            return 0
        stop = threading.Event()
        for sig in (signal.SIGTERM, signal.SIGINT):
            signal.signal(sig, lambda *_: stop.set())
        return _run_loop(engine, args, owner, stop)
    except Exception:
        _LOGGER.exception("[sidefx-worker] fatal")
        return 1
    finally:
        engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
