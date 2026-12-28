"""무감독 백그라운드 루프의 생존 신호 공통 배선 (OPS-HEARTBEAT-01).

워커 컨테이너의 배경 루프는 한때 ``start.sh`` 가 ``&`` 로 띄우고 감독자가 없어 죽어도 아무도
몰랐다 — 2026-02 워커 offline, 2026-08-31 SIDEFX 미배포를 **두 번 다 사용자가 화면에서
먼저 발견**했다. 2026-09-29 부터는 ``tools/ops/worker_supervisor.py`` 가 죽은 루프를 다시
띄운다. 그래도 "다시 뜨는 중"·"매번 즉사" 는 하트비트로만 보이므로 이 배선은 그대로 필요하다.

각 루프는 tick 마다 :func:`emit_heartbeat` 로 ``side_effect_worker_heartbeats`` 에 자기
``worker_kind`` 행을 남기고, 판정은 :mod:`foms.services.sidefx_worker` 의 등록부
(``WORKER_KIND_SPECS``)를 읽는 readiness checker 가 한다.

이 모듈이 지키는 두 가지 규율:

* **하트비트 실패가 본 작업을 막지 않는다** — 관측 배선 때문에 자동 발송·수집이 멈추는 것이
  더 나쁜 실패다.
* **그렇다고 삼키지도 않는다** — 경고 로그 + Sentry 이벤트로 남긴다. 조용히 사라지면
  배선이 없는 것과 같다.
"""
from __future__ import annotations

import logging
import os
from typing import Any, Callable, Optional

from sqlalchemy.engine import Engine

from foms.services.sidefx_worker import upsert_heartbeat

_FALLBACK_LOGGER = logging.getLogger("loop_heartbeat")

#: ``foms.platform.sentry_setup.SENTRY_DSN_ENV`` 와 같은 값을 여기서 다시 적는다.
#: 그 상수를 import 하려면 ``foms.platform`` 패키지를 열어야 하는데, 그 ``__init__`` 이
#: app_factory·blueprints 를 통째로 끌어와 워커 콜드스타트가 크게 는다(실측).
#: 두 값이 갈리면 tests/domains/test_loop_heartbeat_wiring.py 가 빨강이 된다.
SENTRY_DSN_ENV = "SENTRY_DSN"

#: 감독자(``tools/ops/worker_supervisor.py`` 의 ``ALIVE_DIR_ENV``)가 자식에게 넘기는 "살아 있음" 파일 폴더.
#: 감독자는 앱을 import 하지 않으므로 양쪽에 같은 글자를 적고, 같음을
#: tests/contracts/runtime/test_worker_supervisor_contract.py 가 지킨다.
ALIVE_DIR_ENV = "FOMS_WORKER_ALIVE_DIR"
_alive_warned = False


def alive_file_path(directory: str, worker_kind: str, pid: Optional[int] = None) -> str:
    """"살아 있음" 파일 경로 — ``<폴더>/<pid>.<worker_kind>``. 감독자는 pid 로 자기 자식 파일을 찾는다."""
    return os.path.join(directory, f"{os.getpid() if pid is None else pid}.{worker_kind}")


def touch_alive_file(
    worker_kind: str,
    metadata: Optional[dict[str, Any]] = None,
    *,
    logger: Optional[logging.Logger] = None,
) -> bool:
    """감독자가 볼 "살아 있음" 파일을 지금 시각으로 다시 쓴다. 폴더 env 가 없으면 아무것도 안 한다.

    감독자는 DB 를 열지 않고 이 파일의 수정 시각만 보고 매달린 자식을 찾는다. 파일 내용은 루프가
    신고한 tick 간격(``metadata['interval_seconds']``, 없으면 빈 글)이다 — 감독자가 DB 감시와 같은
    예산(``effective_heartbeat_budget``)을 잡게 한다.

    Returns:
        파일을 썼으면 True. env 가 없거나 쓰기에 실패하면 False(실패 경고는 프로세스당 한 번만).
    """
    global _alive_warned
    directory = (os.environ.get(ALIVE_DIR_ENV) or "").strip()
    if not directory:
        return False
    interval = metadata.get("interval_seconds") if isinstance(metadata, dict) else None
    try:
        with open(alive_file_path(directory, worker_kind), "w", encoding="ascii") as handle:
            handle.write("" if interval is None else str(interval))
        return True
    except (OSError, ValueError):
        if not _alive_warned:
            _alive_warned = True
            (logger or _FALLBACK_LOGGER).warning("alive file write failed worker_kind=%s", worker_kind,
                                                 exc_info=True)
        return False


def init_sentry_once(logger: Optional[logging.Logger] = None) -> bool:
    """``app.py`` 를 안 거치는 워커 프로세스에 Sentry 를 붙인다.

    판정 순서가 이 함수의 전부다.

    1. **DSN 부재면 즉시 반환.** ``sentry_sdk`` 도 ``foms.platform`` 도 import 하지 않는다.
       후자가 중요하다 — 그 ``__init__`` 은 app_factory·blueprints 를 통째로 끌어온다.
    2. **이미 붙어 있으면 반환.** ``sentry_sdk.init`` 을 다시 부르면 앞 클라이언트가 교체돼
       그 전송 스레드에 남아 있던 이벤트가 유실된다.
    3. 그 밖에는 초기화한다.

    Args:
        logger: 미설치 경고를 남길 로거. 생략하면 이 모듈 로거.

    Returns:
        이번 호출에서 실제로 초기화했으면 True.
    """
    log = logger or _FALLBACK_LOGGER
    if not (os.environ.get(SENTRY_DSN_ENV) or "").strip():
        return False
    try:
        import sentry_sdk

        if sentry_sdk.get_client().is_active():
            return False
        from foms.platform.sentry_setup import init_sentry

        init_sentry()
        return True
    except ImportError:
        log.warning("sentry_sdk 미설치 — 관측 없이 계속한다")
        return False


def capture_exception(message: Optional[str] = None) -> None:
    """지금 처리 중인 예외를 Sentry 로 올린다(``except`` 블록 안에서만 부른다).

    잡아서 로그로만 찍은 예외는 SDK 가 스스로 보지 못한다 — 그래서 명시로 올린다.

    Args:
        message: 예외 대신 올릴 메시지. 생략하면 현재 예외를 올린다.

    Returns:
        None. ``SENTRY_DSN`` 이 없으면 클라이언트가 없어 no-op 이고, ``sentry-sdk``
        미설치 환경에서는 조용히 지나간다(관측 배선이 본 작업을 막으면 안 된다).
    """
    try:
        import sentry_sdk
    except ImportError:
        return
    if message is None:
        sentry_sdk.capture_exception()
    else:
        sentry_sdk.capture_message(message)


def safe_metadata(
    build: Callable[[], dict[str, Any]],
    fallback: dict[str, Any],
    *,
    logger: Optional[logging.Logger] = None,
    label: str = "",
) -> dict[str, Any]:
    """하트비트 metadata 를 조립한다. 조립이 터지면 **같은 키**의 ``fallback`` 을 돌려준다.

    2026-09-10 사고: 정산 러너의 조립(``int(dict)``)이 루프의 예외 가드 **밖**에서 터져 루프
    프로세스가 매일 죽었다. 조립 결함은 생존 신호를 막으면 안 된다 — 경고 로그 + Sentry 로
    남기고, 감시 표·키 계약이 그대로 읽을 수 있는 최소 metadata 를 싣는다.

    Args:
        build: 실제 조립 함수(인자 없음).
        fallback: 조립 실패 때 쓸 metadata(집계값 0, 키는 ``build`` 결과와 같게).
        logger: 경고를 남길 로거. 생략하면 이 모듈 로거.
        label: 경고에 붙일 루프 이름.

    Returns:
        ``build()`` 결과, 실패하면 ``fallback`` 사본.
    """
    try:
        return build()
    except Exception:  # noqa: BLE001 - 조립 결함이 생존 신호를 막으면 안 된다
        (logger or _FALLBACK_LOGGER).warning("heartbeat metadata failed loop=%s", label, exc_info=True)
        capture_exception()
        return dict(fallback)


def emit_heartbeat(
    engine: Engine,
    worker_kind: str,
    *,
    metadata: Optional[dict[str, Any]] = None,
    oldest_lag_seconds: Optional[int] = None,
    logger: Optional[logging.Logger] = None,
) -> bool:
    """이번 tick 의 생존 신호를 남긴다. 실패해도 예외를 올리지 않는다.

    **일을 안 한 tick 에서도 부른다.** 시각 창 밖이라 건너뛰면 하루 대부분 하트비트가 낡아
    보여 감시가 무의미해진다 — "루프가 죽었다" 와 "지금은 일할 시각이 아니다" 를 가르는 것이
    이 배선의 목적이다.

    Args:
        engine: 하트비트를 쓸 DB 엔진.
        worker_kind: ``side_effect_worker_heartbeats`` PK. 등록부
            (:data:`foms.services.sidefx_worker.WORKER_KIND_SPECS`)에 있어야 누가 읽는다.
        metadata: 이번 tick 요약(집계 수치만). **고객 정보(이름·전화·주소)는 넣지 않는다** —
            이 표는 운영 감시용이다.
        oldest_lag_seconds: scan 계열 kind 의 마지막 스캔 이후 경과(초).
        logger: 경고를 남길 로거. 생략하면 이 모듈 로거.

    Returns:
        기록에 성공했으면 True, 실패했으면 False(경고 로그 + Sentry 이벤트를 남긴 뒤).
    """
    log = logger or _FALLBACK_LOGGER
    # DB 쓰기보다 먼저 — DB 가 멎어도 "프로세스는 돈다" 는 감독자에게 보여야 한다(DB 장애로 루프를 죽이면 안 된다).
    touch_alive_file(worker_kind, metadata, logger=log)
    try:
        upsert_heartbeat(engine, worker_kind, metadata=metadata,
                         oldest_lag_seconds=oldest_lag_seconds)
        return True
    except Exception:
        log.warning("heartbeat upsert failed worker_kind=%s", worker_kind, exc_info=True)
        capture_exception()
        return False
