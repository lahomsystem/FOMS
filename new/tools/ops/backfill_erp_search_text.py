"""짧은 낱말 검색용 칸(``orders.erp_search_text`` · ``erp_search_text_contact``) 나눠 채우기.

설계 정본: ``docs/specs/2026-12-19-short-term-search_SPEC.md`` (나). 마이그레이션 ``searchtext_00`` 은 빈 칸과
저장할 때 채우는 트리거만 만든다(표를 잠그지 않게). 이 도구가 옛 주문을 짧은 묶음으로 채운다 — 묶음마다
따로 커밋하므로 한 번에 잠기는 주문 줄은 묶음 크기만큼, 잠깐뿐이다. 지금 누가 고치고 있는 주문은 건너뛴다
(``SKIP LOCKED`` — 그 저장도 트리거가 채운다).

부르는 곳: ``predeploy.sh``(마이그레이션 바로 뒤 한 번) · 밤 cron(``tools/cron/nightly.py`` — 남은 것 마저).
칸이 없으면(SQLite · 마이그레이션 전) 아무것도 안 하고 끝난다. 한 번에 한 곳만 돌도록 advisory lock 을 잡는다.
앱은 빈 줄이 하나도 없을 때만 칸으로 찾으므로, 이 도구가 중간에 멈춰도 결과가 빠지지 않는다(옛 길로 찾는다).

    python tools/ops/backfill_erp_search_text.py            # 남은 줄만 센다
    python tools/ops/backfill_erp_search_text.py --apply    # 채운다

exit: 늘 0(배포 · 밤 cron 을 막지 않는다). 실패는 로그로 남기고 다음 실행이 이어서 채운다.
"""

from __future__ import annotations

import argparse
import importlib.util
import logging
import os
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from foms.services.db_url_resolver import sqlalchemy_url  # noqa: E402

logger = logging.getLogger("backfill_erp_search_text")

MIGRATION_PATH = REPO_ROOT / "migrations" / "versions" / "searchtext_00_orders_erp_search_text.py"
ADVISORY_LOCK_KEY = 7_412_190_019  # 이 도구만 쓰는 열쇠(아무 값이나 겹치지 않게)
DEFAULT_BATCH = 200  # 묶음 하나가 주문 줄을 쥐는 시간 ≈ 0.8초(4,000건 실측 500건 2초) — 사람 저장이 1초 넘게 기다리지 않게
DEFAULT_MAX_SECONDS = 600.0
PAUSE_SECONDS = 0.05


def _migration():
    spec = importlib.util.spec_from_file_location("searchtext_00_backfill", MIGRATION_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _make_engine():
    from sqlalchemy import create_engine

    url = os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is not set")
    return create_engine(sqlalchemy_url(url), pool_pre_ping=True)


def _columns_exist(conn) -> bool:
    from sqlalchemy import text

    count = conn.execute(
        text(
            "SELECT count(*) FROM pg_attribute WHERE attrelid = to_regclass('orders') AND attnum > 0 "
            "AND NOT attisdropped AND attname IN ('erp_search_text', 'erp_search_text_contact')"
        )
    ).scalar()
    return int(count or 0) == 2


def _remaining(conn) -> int:
    from sqlalchemy import text

    return int(
        conn.execute(
            text("SELECT count(*) FROM orders WHERE erp_search_text IS NULL OR erp_search_text_contact IS NULL")
        ).scalar()
        or 0
    )


def run(
    engine=None,
    *,
    apply: bool = False,
    batch: int = DEFAULT_BATCH,
    max_seconds: float = DEFAULT_MAX_SECONDS,
    pause: float = PAUSE_SECONDS,
) -> dict:
    """남은 빈 줄을 묶음으로 채운다. 돌려주는 값: {skipped, filled, remaining, batches, applied}."""
    from sqlalchemy import text

    engine = engine or _make_engine()
    summary = {"skipped": None, "filled": 0, "remaining": None, "batches": 0, "applied": bool(apply)}
    if engine.dialect.name != "postgresql":
        summary["skipped"] = "not_postgresql"
        return summary
    update_sql = text(_migration().backfill_batch_sql())
    with engine.connect() as lock_conn:
        if not _columns_exist(lock_conn):
            summary["skipped"] = "columns_missing"
            lock_conn.rollback()
            return summary
        if not lock_conn.execute(text("SELECT pg_try_advisory_lock(:k)"), {"k": ADVISORY_LOCK_KEY}).scalar():
            summary["skipped"] = "another_run_holds_lock"
            lock_conn.rollback()
            return summary
        lock_conn.commit()
        try:
            if apply:
                deadline = time.monotonic() + max_seconds
                empty_rounds = 0
                while time.monotonic() < deadline:
                    with engine.begin() as conn:
                        conn.execute(text("SET LOCAL lock_timeout = '2s'"))
                        conn.execute(text("SET LOCAL statement_timeout = '30s'"))
                        filled = len(conn.execute(update_sql, {"batch": batch}).fetchall())
                    summary["batches"] += 1
                    summary["filled"] += filled
                    if filled == 0:
                        # 남은 줄이 있으면 지금 누가 쥐고 있는 것 — 잠깐 기다려 두 번 더 본다.
                        with engine.connect() as conn:
                            if _remaining(conn) == 0 or empty_rounds >= 2:
                                break
                        empty_rounds += 1
                        time.sleep(1.0)
                        continue
                    if pause:
                        time.sleep(pause)
            with engine.connect() as conn:
                summary["remaining"] = _remaining(conn)
        finally:
            lock_conn.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": ADVISORY_LOCK_KEY})
            lock_conn.commit()
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--apply", action="store_true", help="채운다(없으면 남은 줄만 센다)")
    parser.add_argument("--batch", type=int, default=DEFAULT_BATCH)
    parser.add_argument("--max-seconds", type=float, default=DEFAULT_MAX_SECONDS)
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    try:
        summary = run(apply=args.apply, batch=max(1, args.batch), max_seconds=args.max_seconds)
    except Exception:  # noqa: BLE001 — 배포 · 밤 cron 을 막지 않는다. 다음 실행이 이어서 채운다.
        logger.exception("[backfill_erp_search_text] 실패 — 앱은 옛 검색 조건으로 계속 찾는다")
        return 0
    print(f"[backfill_erp_search_text] {summary}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
