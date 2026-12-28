"""DB 스키마가 코드의 마지막 마이그레이션(head)까지 올라올 때까지 기다린다.

web 서비스의 사전 배포 단계가 마이그레이션을 끝내기 전에 worker · sidefx · cron 이
새 코드로 먼저 뜨지 않게 하려는 도구다. 마이그레이션은 하지 않고 읽기만 한다.

종료 코드: 0 = 같음 · 앞섬(DB 가 코드보다 새로움) · 기다리지 않기(0초),
1 = 상한 초과(Sentry 로도 알린다) · 상한 env 가 숫자가 아님 · DATABASE_URL 없음.
사용: python tools/ops/wait_for_schema.py [--timeout 초]
상한 기본값은 환경변수 FOMS_SCHEMA_WAIT_SECONDS, 없으면 2400초.

왜 2400초인가: web 의 마이그레이션은 최악으로 잠금 대기 600초 + 다시 시도 사이 쉬는 95초 +
실행 상한 120초 × 6번 = 1415초가 걸리고, 그 앞에 web 빌드가 배경 서비스보다 늦게 끝나는 차이가 붙는다.
그보다 짧으면 web 이 멀쩡히 올라가는 중에 배경 서비스 배포만 실패한다.
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path
from typing import Callable, Optional

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

POLL_SECONDS = 3
DEFAULT_TIMEOUT = 2400
TIMEOUT_ENV = "FOMS_SCHEMA_WAIT_SECONDS"


def get_code_head() -> str:
    """코드(migrations/versions)의 단일 head 번호를 돌려준다. env.py 는 돌리지 않는다."""
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    script = ScriptDirectory.from_config(Config(str(REPO_ROOT / "alembic.ini")))
    heads = script.get_heads()
    if len(heads) != 1:
        raise RuntimeError(f"alembic head 가 {len(heads)}개입니다: {heads}")
    return heads[0]


def known_revisions() -> set[str]:
    """코드가 아는 모든 마이그레이션 번호."""
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    script = ScriptDirectory.from_config(Config(str(REPO_ROOT / "alembic.ini")))
    return {rev.revision for rev in script.walk_revisions()}


def read_db_version() -> Optional[str]:
    """DB 의 alembic_version 한 줄을 읽는다. 표가 없거나 비었으면 None. 접속 오류는 그대로 던진다."""
    from sqlalchemy import create_engine, text
    from foms.services.db_url_resolver import sqlalchemy_url

    url = sqlalchemy_url(os.getenv("DATABASE_URL", ""))
    engine = create_engine(url, connect_args={"connect_timeout": 10})
    try:
        with engine.connect() as conn:
            exists = conn.execute(text("SELECT to_regclass('alembic_version')")).scalar()
            if not exists:
                return None
            return conn.execute(text("SELECT version_num FROM alembic_version LIMIT 1")).scalar()
    finally:
        engine.dispose()


def report_timeout(message: str) -> None:
    """상한 초과를 Sentry 로 알린다. ``SENTRY_DSN`` 이 없으면 아무것도 불러오지 않고 조용히 지나간다.

    Args:
        message: 올릴 글(DB 버전 · 코드 head 를 담는다).
    """
    if not (os.environ.get("SENTRY_DSN") or "").strip():
        return
    try:
        from foms.services.loop_heartbeat import capture_exception, init_sentry_once

        init_sentry_once()
        capture_exception(message)
        import sentry_sdk

        sentry_sdk.flush(timeout=5)
    except Exception as exc:  # noqa: BLE001 — 알림 실패가 exit 1 을 가리면 안 된다
        print(f"[wait_for_schema] Sentry 보고 실패(무시): {exc.__class__.__name__}")


def wait_for_schema(
    timeout: float,
    *,
    poll: float = POLL_SECONDS,
    read_version: Callable[[], Optional[str]] = read_db_version,
    code_head: Optional[str] = None,
    known: Optional[set[str]] = None,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
    report: Callable[[str], None] = report_timeout,
) -> bool:
    """DB 가 코드 head 에 닿으면 True, 상한을 넘기면 False(그때 ``report`` 로 알린다).

    timeout 이 0 이하면 기다리지 않고 True. DB 번호가 코드가 모르는 번호면
    (더 새 코드가 먼저 올렸다는 뜻) 경고만 하고 True.
    """
    if timeout <= 0:
        print("[wait_for_schema] 상한 0 — 기다리지 않고 통과")
        return True
    head = code_head or get_code_head()
    known_set = known if known is not None else known_revisions()
    deadline = clock() + timeout
    db_version: Optional[str] = None
    while True:
        try:
            db_version = read_version()
        except Exception as exc:  # noqa: BLE001 — 접속 오류는 다시 시도(종류만 찍고 값은 안 찍는다)
            print(f"[wait_for_schema] DB 읽기 실패({type(exc).__name__}) — 다시 시도")
        else:
            if db_version == head:
                print(f"[wait_for_schema] 스키마 일치: {head}")
                return True
            if db_version and db_version not in known_set:
                print(
                    f"[wait_for_schema] 경고: DB 버전 {db_version} 은 이 코드가 모르는 번호 "
                    f"(코드 head {head}) — 더 새 코드가 먼저 올린 것으로 보고 통과"
                )
                return True
            print(f"[wait_for_schema] 대기 중: DB {db_version} → 코드 head {head}")
        if clock() + poll > deadline:
            message = (
                f"[wait_for_schema] 시간 초과({timeout:g}초): DB 버전 {db_version}, 코드 head {head}"
                f" — 서비스 {os.environ.get('RAILWAY_SERVICE_NAME') or '-'} 는 새 코드로 뜨지 않는다"
            )
            print(message)
            report(message)
            return False
        sleep(poll)


def resolve_timeout(arg: Optional[float]) -> Optional[float]:
    """``--timeout`` 이 없으면 env, 그것도 없으면 기본값. env 가 숫자가 아니면 None.

    Args:
        arg: 명령줄 ``--timeout`` 값(없으면 None).

    Returns:
        기다릴 초, 또는 env 값이 잘못돼 None.
    """
    if arg is not None:
        return arg
    raw = (os.environ.get(TIMEOUT_ENV) or "").strip()
    if not raw:
        return float(DEFAULT_TIMEOUT)
    try:
        return float(raw)
    except ValueError:
        print(f"[wait_for_schema] {TIMEOUT_ENV}={raw!r} 는 숫자가 아니다 — 고쳐서 다시 배포하라")
        return None


def main(argv: Optional[list[str]] = None) -> int:
    """명령줄 진입점.

    Args:
        argv: 명령줄 인자(시험에서 넘긴다).

    Returns:
        종료 코드.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timeout", type=float, default=None, help="기다릴 최대 초(0 이면 바로 통과)")
    args = parser.parse_args(argv)
    timeout = resolve_timeout(args.timeout)
    if timeout is None:
        return 1
    if timeout > 0 and not (os.environ.get("DATABASE_URL") or "").strip():
        print("[wait_for_schema] DATABASE_URL 이 없다 — 기다려도 읽을 수 없어 바로 실패한다")
        return 1
    return 0 if wait_for_schema(timeout) else 1


if __name__ == "__main__":
    sys.exit(main())
