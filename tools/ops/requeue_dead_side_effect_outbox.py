"""DEAD 로 굳은 ``domain_side_effect_outbox`` 줄을 다시 돌게 되돌리는 ops CLI.

원인을 고친 뒤(예: 카카오 열쇠를 넣은 뒤) 재시도 횟수를 다 써서 DEAD 가 된 줄을
사람이 골라 PENDING 으로 돌려놓을 때 쓴다.

지키는 것:

* 반드시 고르는 조건이 있어야 한다. ``--ids`` 또는 ``--effect-type`` 중 하나는 필수이고,
  둘 다 주면 둘 다 맞는 줄만 고른다. 아무 조건이 없으면 거부한다(exit 2, 바꾼 것 0).
* 한 번에 ``--limit`` 줄까지만 다룬다(기본 100, 최대 100).
* 기본은 dry-run 이다. 줄마다 id · effect_type · attempts · dead_at · last_error 앞 120자를
  찍고 건수만 알려 준다. ``--apply`` 를 줘야 실제로 바꾼다.
* UPDATE 는 ``id IN (고른 id) AND status = 'DEAD'`` 로만 한다. PENDING · PROCESSING · DONE
  은 어떤 경우에도 건드리지 않는다.
* 바꾸는 칸: status=PENDING, attempts=0, available_at=지금(UTC naive), dead_at 과
  lease 세 칸은 NULL. ``last_error`` 는 원인 추적을 위해 그대로 둔다.
* Flask app 을 import 하지 않는다. ``DATABASE_URL`` 로 엔진을 직접 만든다
  (``purge_domain_side_effect_outbox.py`` 와 같은 규율).
* 시작할 때 붙은 DB 서버 이름(host 만)을 찍는다. 비밀번호 · 사용자명 · 전체 주소는 찍지 않는다.

exit code: 0 성공, 1 오류, 2 인자 오류.
"""
from __future__ import annotations

import argparse
import logging
import os
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from sqlalchemy import bindparam, text
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.engine.url import make_url

# 저장소 루트를 import 경로에 넣는다 — `python tools/ops/...` 로 직접 부르면 tools/ops 만 들어간다.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from foms.services.db_url_resolver import sqlalchemy_url  # noqa: E402

_LOGGER = logging.getLogger("requeue_dead_side_effect_outbox")

MAX_LIMIT = 100
DEFAULT_LIMIT = 100
_ERROR_PREVIEW_CHARS = 120


@dataclass(frozen=True)
class RequeueResult:
    """되돌리기 실행 결과.

    Attributes:
        selected: 조건에 맞는 DEAD 줄 수.
        requeued: 실제로 PENDING 으로 바꾼 줄 수(dry-run 은 0).
        applied: ``--apply`` 로 실제 변경을 했으면 True.
        rows: 고른 줄의 요약(id, effect_type, attempts, dead_at, last_error 앞 120자).
    """

    selected: int
    requeued: int
    applied: bool
    rows: tuple


def _now_utc_naive() -> datetime:
    """naive(UTC) 현재 시각. outbox 시각 칸이 naive-UTC 로 저장되므로 같은 규약."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def parse_ids(raw: Optional[str]) -> Optional[list[int]]:
    """``"12,13"`` 같은 쉼표 목록을 id 리스트로 바꾼다. 비었으면 None.

    Raises:
        ValueError: 숫자가 아닌 값이 섞였을 때.
    """
    if raw is None:
        return None
    parts = [p.strip() for p in raw.split(",") if p.strip()]
    if not parts:
        raise ValueError("--ids 에 id 가 하나도 없습니다")
    try:
        return [int(p) for p in parts]
    except ValueError as exc:
        raise ValueError(f"--ids 는 숫자 쉼표 목록이어야 합니다: {raw!r}") from exc


def run(
    connection: Connection,
    *,
    ids: Optional[list[int]] = None,
    effect_type: Optional[str] = None,
    limit: int = DEFAULT_LIMIT,
    apply: bool = False,
    now: Optional[datetime] = None,
    logger: Optional[logging.Logger] = None,
) -> RequeueResult:
    """조건에 맞는 DEAD 줄을 고르고, ``apply`` 면 PENDING 으로 되돌린다.

    Args:
        connection: SQLAlchemy Connection. apply 일 때 한 트랜잭션으로 commit 한다.
        ids: 고를 id 목록(없으면 None).
        effect_type: 고를 effect_type(없으면 None). ids 와 같이 주면 둘 다 맞아야 한다.
        limit: 한 번에 다룰 최대 줄 수(1 이상 100 이하).
        apply: True 면 실제로 바꾸고, False(기본)면 dry-run.
        now: 시험용 시각 주입.
        logger: 로그 출력용.

    Raises:
        ValueError: 조건이 없거나, limit 이 범위를 벗어났을 때.
    """
    if not ids and not effect_type:
        raise ValueError("--ids 또는 --effect-type 중 하나는 꼭 줘야 합니다")
    if limit < 1 or limit > MAX_LIMIT:
        raise ValueError(f"--limit 은 1 이상 {MAX_LIMIT} 이하여야 합니다")
    log = logger or _LOGGER

    where = ["status = 'DEAD'"]
    params: dict = {"lim": limit}
    if ids:
        where.append("id IN :ids")
        params["ids"] = list(ids)
    if effect_type:
        where.append("effect_type = :et")
        params["et"] = effect_type
    select_sql = text(
        "SELECT id, effect_type, attempts, dead_at, last_error "
        "FROM domain_side_effect_outbox WHERE " + " AND ".join(where) +
        " ORDER BY id LIMIT :lim"
    )
    if ids:
        select_sql = select_sql.bindparams(bindparam("ids", expanding=True))

    found = connection.execute(select_sql, params).fetchall()
    rows = []
    for r in found:
        preview = (r[4] or "")[:_ERROR_PREVIEW_CHARS]
        rows.append((r[0], r[1], r[2], r[3], preview))
        log.info(
            "[requeue_dead_side_effect_outbox] id=%s effect_type=%s attempts=%s "
            "dead_at=%s last_error=%s", r[0], r[1], r[2], r[3], preview,
        )
    selected_ids = [r[0] for r in rows]

    requeued = 0
    if apply and selected_ids:
        update_sql = text(
            "UPDATE domain_side_effect_outbox SET "
            "status = 'PENDING', attempts = 0, available_at = :now, dead_at = NULL, "
            "lease_owner_hash = NULL, lease_token = NULL, lease_expires_at = NULL "
            "WHERE id IN :sel AND status = 'DEAD'"
        ).bindparams(bindparam("sel", expanding=True))
        requeued = connection.execute(
            update_sql, {"sel": selected_ids, "now": now or _now_utc_naive()}
        ).rowcount or 0
        connection.commit()
    else:
        # 읽기만 했어도 열린 트랜잭션을 정리한다.
        connection.rollback()

    return RequeueResult(
        selected=len(rows), requeued=requeued, applied=apply, rows=tuple(rows),
    )


def _resolve_url() -> str:
    """``DATABASE_URL``(없으면 ``FOMS_TEST_DATABASE_URL``)을 정본 드라이버 URL 로 바꾼다."""
    url = os.environ.get("DATABASE_URL") or os.environ.get("FOMS_TEST_DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL (or FOMS_TEST_DATABASE_URL) is not set")
    return sqlalchemy_url(url)


def _make_engine(url: str) -> Engine:
    """bare 엔진을 만든다(Flask app 은 import 하지 않는다)."""
    from sqlalchemy import create_engine

    engine_kwargs: dict = {"pool_pre_ping": True}
    if "sqlite" not in url:
        engine_kwargs["connect_args"] = {"connect_timeout": 10}
    return create_engine(url, **engine_kwargs)


def _parse_args(argv: Optional[list[str]] = None) -> argparse.Namespace:
    """CLI 인자를 읽는다."""
    parser = argparse.ArgumentParser(
        description=(
            "DEAD 상태의 domain_side_effect_outbox 줄을 PENDING 으로 되돌립니다. "
            "기본은 dry-run 이고 --apply 를 줘야 바꿉니다. "
            "--ids 또는 --effect-type 중 하나는 꼭 필요합니다."
        )
    )
    parser.add_argument("--ids", help="되돌릴 id 쉼표 목록 (예: 12,13)")
    parser.add_argument("--effect-type", help="되돌릴 effect_type (예: GEOCODE)")
    parser.add_argument(
        "--limit", type=int, default=DEFAULT_LIMIT,
        help=f"한 번에 다룰 최대 줄 수 (기본 {DEFAULT_LIMIT}, 최대 {MAX_LIMIT})",
    )
    parser.add_argument(
        "--apply", action="store_true", help="실제로 바꿉니다. 없으면 dry-run.",
    )
    return parser.parse_args(argv)


def main(argv: Optional[list[str]] = None) -> int:
    """CLI 진입점. exit 0 성공, 1 오류, 2 인자 오류."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    args = _parse_args(argv)  # argparse 자체 오류도 exit 2
    try:
        ids = parse_ids(args.ids)
        if not ids and not args.effect_type:
            raise ValueError("--ids 또는 --effect-type 중 하나는 꼭 줘야 합니다")
        if args.limit < 1 or args.limit > MAX_LIMIT:
            raise ValueError(f"--limit 은 1 이상 {MAX_LIMIT} 이하여야 합니다")
    except ValueError as exc:
        _LOGGER.error("[requeue_dead_side_effect_outbox] 인자 오류: %s (바꾼 것 0)", exc)
        return 2

    mode = "apply" if args.apply else "dry-run"
    try:
        url = _resolve_url()
        # 서버 이름(host)만 찍는다. 사용자명 · 비밀번호 · 전체 주소는 찍지 않는다.
        _LOGGER.info(
            "[requeue_dead_side_effect_outbox] DB 서버=%s mode=%s",
            make_url(url).host or "(host 없음)", mode,
        )
        engine = _make_engine(url)
        try:
            with engine.connect() as conn:
                result = run(
                    conn, ids=ids, effect_type=args.effect_type,
                    limit=args.limit, apply=args.apply,
                )
        finally:
            engine.dispose()
        _LOGGER.info(
            "[requeue_dead_side_effect_outbox] mode=%s 대상=%d건 되돌림=%d건",
            mode, result.selected, result.requeued,
        )
        if not args.apply:
            _LOGGER.info("실제로 바꾸려면 --apply 를 붙여 다시 실행하세요.")
        return 0
    except Exception:
        _LOGGER.exception("[requeue_dead_side_effect_outbox] failed")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
