"""배포 전 검사(predeploy)에서 ``alembic upgrade head`` 를 돌리고, 잠금 실패일 때만 다시 한다.

설계서 ``docs/specs/2026-12-21-railway-risk-three-bundles_SPEC.md`` 2.3.

- 표 잠금을 ``lock_timeout``(기본 5초) 안에 못 잡아 SQLSTATE ``55P03`` 으로 끝나면 5 · 10 · 20 · 30 · 30초
  쉬고 다시 한다(모두 6번). 앞서 끝난 마이그레이션은 마이그레이션마다 커밋돼 있어 멈춘 데서 이어 간다.
- 실행 상한 초과(``57014``) · advisory lock 상한 초과 · 그 밖의 오류는 다시 하지 않는다.
- 실패할 때 사람이 할 일을 찍는다: 55P03 이면 막고 있는 쪽(pid · 앱 이름 · 쿼리 나이 · 쿼리 앞 100자),
  57014 면 상한을 푸는 두 길, 코드에 없는 리비전이 DB 에 있으면 되돌림 배포 안내.
- 끝내 실패하면 Sentry 에 올리고(안 되면 무시) exit 1 — Railway 가 새 배포를 라이브시키지 않는다.

사용: ``python tools/ops/run_migrations.py``
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path
from typing import Callable, Optional, Sequence

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

LOCK_NOT_AVAILABLE = "55P03"
QUERY_CANCELED = "57014"
MISSING_REVISION_TEXT = "Can't locate revision identified by"

STATEMENT_TIMEOUT_HINT = (
    "[migrate] 실행 상한(statement_timeout)에 걸려 끊겼다. 빠져나갈 길 둘:\n"
    "  1) web 서비스 env FOMS_MIGRATION_STATEMENT_TIMEOUT_MS 를 올린다(0=끔) — 다시 배포하면 적용된다.\n"
    "  2) 그 리비전 upgrade() 맨 앞에 op.execute('SET LOCAL statement_timeout = 0') 을 넣는다"
    " — 그 리비전 하나만 상한이 풀린다."
)
MISSING_REVISION_HINT = (
    "[migrate] DB 에는 이미 그 리비전까지 올라갔다. 올라간 리비전 파일은 남긴 채"
    " 실패한 것만 고쳐 다시 배포하라."
)
RETRY_DELAYS_SECONDS: tuple[int, ...] = (5, 10, 20, 30, 30)


def error_code_of(exc: BaseException) -> Optional[str]:
    """예외 사슬에서 PostgreSQL SQLSTATE 를 찾는다.

    코드 읽기는 드라이버 정본 ``pg_error_code`` 에 맡기고, 여기서는 ``__cause__`` · ``__context__`` 를
    따라가며 감싼 예외 안쪽까지 본다.

    Args:
        exc: 잡은 예외.

    Returns:
        다섯 글자 SQLSTATE, 없으면 None.
    """
    from foms.services.db_url_resolver import pg_error_code

    seen: set[int] = set()
    stack: list[BaseException] = [exc]
    while stack:
        current = stack.pop()
        if id(current) in seen:
            continue
        seen.add(id(current))
        code = pg_error_code(current)
        if isinstance(code, str) and code:
            return code
        for nxt in (current.__cause__, current.__context__):
            if isinstance(nxt, BaseException):
                stack.append(nxt)
    return None


def upgrade_head() -> None:
    """저장소 ``alembic.ini`` 로 ``alembic upgrade head`` 를 이 프로세스 안에서 돌린다."""
    from alembic import command
    from alembic.config import Config

    command.upgrade(Config(str(REPO_ROOT / "alembic.ini")), "head")


def _report_failure(exc: BaseException) -> None:
    """끝내 실패한 것을 Sentry 에 올린다. Sentry 가 없거나 실패해도 배포 판정에는 손대지 않는다.

    Args:
        exc: 마지막 예외.
    """
    try:
        from foms.services.loop_heartbeat import capture_exception, init_sentry_once

        init_sentry_once()
        try:
            raise exc
        except BaseException:  # noqa: BLE001 — 지금 예외로 만들어 capture 에 넘기려는 것
            capture_exception()
        import sentry_sdk

        sentry_sdk.flush(timeout=5)
    except Exception as report_exc:  # noqa: BLE001 — 알림 실패가 exit 1 을 가리면 안 된다
        print(f"[migrate] Sentry 보고 실패(무시): {report_exc.__class__.__name__}: {report_exc}")


def _chain(exc: BaseException) -> list[BaseException]:
    """예외와 그 ``__cause__`` · ``__context__`` 사슬 전부."""
    seen: list[BaseException] = []
    stack = [exc]
    while stack:
        current = stack.pop()
        if any(current is s for s in seen):
            continue
        seen.append(current)
        stack.extend(n for n in (current.__cause__, current.__context__) if isinstance(n, BaseException))
    return seen


def is_missing_revision(exc: BaseException) -> bool:
    """alembic 이 DB 의 리비전을 코드에서 못 찾은 오류인지(되돌림 배포에서 파일을 지웠을 때).

    Args:
        exc: 잡은 예외.

    Returns:
        사슬 어딘가의 메시지에 ``Can't locate revision identified by`` 가 있으면 True.
    """
    return any(MISSING_REVISION_TEXT in str(e) for e in _chain(exc))


def describe_blockers_now() -> str:
    """새 연결로 이 DB 의 표 잠금을 쥔 열린 트랜잭션을 읽어 글로 돌려준다(실패해도 던지지 않는다).

    Returns:
        ``migrations.ddl_helpers.describe_blockers`` 글, 못 읽으면 그 까닭.
    """
    raw = (os.environ.get("DATABASE_URL") or "").strip()
    if not raw:
        return "  (DATABASE_URL 이 없어 막은 쪽을 못 읽음)"
    try:
        from sqlalchemy import create_engine
        from sqlalchemy.pool import NullPool

        from foms.services.db_url_resolver import sqlalchemy_url
        from migrations.ddl_helpers import describe_blockers, merge_options

        url = sqlalchemy_url(raw)
        args = {"connect_timeout": 10, **merge_options(url, "-c statement_timeout=10000")}
        engine = create_engine(url, poolclass=NullPool, connect_args=args)
        try:
            with engine.connect() as conn:
                return describe_blockers(conn, terminate_hint=True)
        finally:
            engine.dispose()
    except Exception as exc:  # noqa: BLE001 — 진단이 실패해도 본래 실패 보고를 가리면 안 된다
        return f"  (막은 쪽을 읽지 못함: {exc.__class__.__name__})"


def explain_failure(exc: BaseException, code: Optional[str], describe: Callable[[], str]) -> None:
    """실패 종류에 맞춰 사람이 할 일을 찍는다.

    Args:
        exc: 잡은 예외.
        code: SQLSTATE(없으면 None).
        describe: 막은 쪽을 읽어 글로 돌려주는 함수(시험에서 바꿔 낀다).
    """
    if code == LOCK_NOT_AVAILABLE:
        print("[migrate] 표 잠금을 쥐고 있는 쪽(이 DB 에서 트랜잭션을 연 채 오래된 순):\n" + describe())
    elif code == QUERY_CANCELED:
        print(STATEMENT_TIMEOUT_HINT)
    elif is_missing_revision(exc):
        print(MISSING_REVISION_HINT)


def run(
    *,
    upgrade: Callable[[], None] = upgrade_head,
    sleep: Callable[[float], None] = time.sleep,
    delays: Sequence[int] = RETRY_DELAYS_SECONDS,
    describe: Callable[[], str] = describe_blockers_now,
) -> int:
    """마이그레이션을 돌리고 잠금 실패(55P03)일 때만 쉬었다가 다시 한다.

    Args:
        upgrade: 한 번 올리는 함수(시험에서 바꿔 낀다).
        sleep: 쉬는 함수(시험에서 바꿔 낀다).
        delays: 다시 하기 전 쉴 초. 길이 + 1 이 모두 시도할 횟수다.
        describe: 55P03 때 막은 쪽을 읽는 함수(시험에서 바꿔 낀다).

    Returns:
        성공 0, 실패 1.
    """
    attempts = len(delays) + 1
    for attempt in range(1, attempts + 1):
        try:
            upgrade()
            print(f"[migrate] 마이그레이션 끝 ({attempt}번째 시도)")
            return 0
        except Exception as exc:  # noqa: BLE001 — SQLSTATE 로 갈라 다시 할지 정한다
            code = error_code_of(exc)
            print(f"[migrate] {attempt}/{attempts}번째 시도 실패 — SQLSTATE={code or '-'} {exc.__class__.__name__}: {exc}")
            explain_failure(exc, code, describe)
            if code != LOCK_NOT_AVAILABLE or attempt == attempts:
                _report_failure(exc)
                return 1
            delay = delays[attempt - 1]
            print(f"[migrate] 표 잠금을 못 잡았다 — {delay}초 쉬고 다시 한다")
            sleep(delay)
    return 1


def main() -> int:
    """명령줄 진입점.

    Returns:
        프로세스 종료 코드.
    """
    return run()


if __name__ == "__main__":
    sys.exit(main())
