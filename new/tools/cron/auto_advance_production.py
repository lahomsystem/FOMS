"""매일 밤 — 시공일이 다가온 생산 주문을 시공 대기로 넘긴다(설계서 docs/specs/2026-12-09-construction-team-flow-without-production_SPEC.md).

공장이 ERP 를 안 쓰는 동안 시공팀 화면(단계 = 시공만 보임)에 주문이 뜨게 하려는 단계다. 본문은
:mod:`foms.services.production.auto_advance` 한 곳.

* 스위치 env ``FOMS_AUTO_ADVANCE_PRODUCTION=1`` 이 없으면 대상만 세고 exit 0(공장이 ERP 를 쓰기 시작하면 이 env 만 지운다).
* ``--apply`` 가 없어도 대상만 센다(다른 밤 단계와 같은 계약).
* 며칠 앞까지 넘길지 env ``FOMS_AUTO_ADVANCE_DAYS``(처음 값 0 = 새벽 2시에 그날 시공분만, 0~14 — 2026-12-10 사장님). 시공일이 지난 생산 주문도 넘긴다.
* 대상이 ``--max-rows``(200)를 넘으면 하나도 안 바꾸고 exit 3. 행위자 env ``FOMS_AUTO_COMPLETE_ACTOR_ID`` 가 없어도 exit 3.
* 날짜 나눔 주문(설계서 2026-12-17-split-date-production §6)은 묶음마다 본다 — 시공일이 다가온 묶음에 날짜 완료 표시를 쓰고, 남은 묶음이
  없어질 때만 주문을 넘긴다. 요약 ``dates`` 에 주문 id 별로 ``advanced_date:<날>`` · ``skip_date:<날>:<까닭>`` 이 남는다(나눔 주문이 없으면 이 칸도 없다).
* 시공일이 됐는데 아직 도면 · 컨펌 단계인 주문도 시공으로 옮긴다(2026-12-22 사장님 — 기사님 폰에 안 보여 완료를 못 함).
  관리자 [단계 강제 변경]과 같은 길이고 본문은 :mod:`foms.services.production.auto_advance_early`. 요약 ``early_moved`` · ``early_skipped``.
* 주문마다 따로 커밋한다 — 한 건이 실패해도 나머지는 넘어간다(실패 수가 있으면 exit 1).
* Flask 앱은 불러오지 않는다(앱 초기화가 Railway Heartbeat 시간 초과를 부른다 — expire_brain_proposals.py 와 같은 길).

로그에는 주문 id 만 찍는다(고객 이름 · 전화 없음).
"""

from __future__ import annotations

import argparse
import datetime
import json
import logging
import os
import sys
from collections import Counter
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from foms.services.datetime_kst import get_today_kst  # noqa: E402
from tools.cron.expire_brain_proposals import _make_session  # noqa: E402

logger = logging.getLogger(__name__)

SWITCH_ENV = "FOMS_AUTO_ADVANCE_PRODUCTION"
DAYS_ENV = "FOMS_AUTO_ADVANCE_DAYS"
ACTOR_ENV = "FOMS_AUTO_COMPLETE_ACTOR_ID"
DEFAULT_DAYS = 0
MAX_DAYS = 14
DEFAULT_MAX_ROWS = 200
GUARD_EXIT = 3


def switch_on(environ: dict[str, str] | None = None) -> bool:
    """스위치 env 가 1 · true · on 이면 True."""
    raw = str((environ if environ is not None else os.environ).get(SWITCH_ENV) or "").strip().lower()
    return raw in ("1", "true", "on", "yes")


def days_ahead(environ: dict[str, str] | None = None) -> int:
    """며칠 앞까지 넘길지(이상한 값이면 처음 값 0)."""
    raw = str((environ if environ is not None else os.environ).get(DAYS_ENV) or "").strip()
    return int(raw) if raw.isdigit() and int(raw) <= MAX_DAYS else DEFAULT_DAYS


def actor_id(environ: dict[str, str] | None = None) -> int | None:
    """행위자 user id(없거나 숫자가 아니면 None) — 자동 완료와 같은 env."""
    raw = str((environ if environ is not None else os.environ).get(ACTOR_ENV) or "").strip()
    return int(raw) if raw.isdigit() and int(raw) > 0 else None


def load_service_modules() -> None:
    """앱 없이 도는 새 프로세스에서 넘기기에 필요한 모듈을 바른 순서로 읽는다(앱은 만들지 않는다).

    12-09 운영에서 확인한 함정 둘:
    - auto_advance 를 먼저 읽으면 … → foms.web.auth → context_processors → foms.web.auth 순환
      import 로 죽는다. foms.platform 을 먼저 읽으면 풀린다.
    - 전이 명령 ``PRODUCTION_COMPLETE`` 는 ``foms.api.production.orders`` 를 읽을 때 등록된다.
      앱이 없으면 아무도 안 읽어서 ``UnknownTransitionCommandError`` 가 난다.
    """
    import foms.platform  # noqa: F401
    import foms.api.production.orders  # noqa: F401  (PRODUCTION_COMPLETE 명령 등록)


def run(session: Any, *, apply: bool, environ: dict[str, str] | None = None,
        max_rows: int = DEFAULT_MAX_ROWS, today=None) -> tuple[int, dict[str, Any]]:
    """대상 세기 → (스위치 · 상한 · 행위자 검사) → 주문마다 넘기기. ``(exit code, 요약)``."""
    load_service_modules()
    from foms.services.production.auto_advance import ADVANCED, DATES_MARKED, advance_one, batch_name, candidate_ids
    from models import User

    today = today or get_today_kst()
    days = days_ahead(environ)
    from foms.services.production.auto_advance_early import early_candidate_ids

    ids = candidate_ids(session, today=today, days_ahead=days)
    early = early_candidate_ids(session, today=today, days_ahead=days)
    session.rollback()  # 읽기 트랜잭션을 닫는다
    on = switch_on(environ)
    out: dict[str, Any] = {"today": today.isoformat(), "days_ahead": days, "switch": on,
                           "candidates": len(ids), "advanced": [], "skipped": {}, "failed": [],
                           "early_candidates": len(early), "early_moved": [], "early_skipped": {}}
    if not apply or not on or not (ids or early):
        return 0, out
    if len(ids) + len(early) > max_rows:
        out["error"] = f"대상 {len(ids) + len(early)}건 > 상한 {max_rows} — 아무것도 안 바꿈"
        return GUARD_EXIT, out
    uid = actor_id(environ)
    user = session.get(User, uid) if uid is not None else None
    if user is None:
        out["error"] = f"{ACTOR_ENV} 없음 또는 사용자 없음"
        return GUARD_EXIT, out
    batch = batch_name(today)
    limit = (today + datetime.timedelta(days=days)).isoformat()
    skipped: Counter[str] = Counter()
    dates: dict[int, list[str]] = {}
    for oid in ids:
        notes: list[str] = []
        try:
            result = advance_one(session, oid, user, batch=batch, limit=limit, notes=notes)
            if result in (ADVANCED, DATES_MARKED):
                session.commit()
                if result == ADVANCED:
                    out["advanced"].append(oid)
            else:
                session.rollback()
                skipped[result] += 1
            if notes:
                dates[oid] = notes
        except Exception as exc:  # noqa: BLE001 - 한 건 실패가 나머지를 막지 않게(까닭은 로그에)
            session.rollback()
            logger.exception("auto_advance_production 주문 %s 실패", oid)
            out["failed"].append({"id": oid, "error": type(exc).__name__})
    out["skipped"] = dict(skipped)
    if dates:
        out["dates"] = dates
    out["batch"] = batch
    _move_early(session, early, user, batch, out)
    return (1 if out["failed"] else 0), out


def _move_early(session: Any, ids: list[int], user: Any, batch: str, out: dict[str, Any]) -> None:
    """시공일이 됐는데 도면 · 컨펌 단계인 주문을 시공으로 옮긴다(2026-12-22 사장님). 주문마다 따로 커밋한다."""
    from foms.services.production.auto_advance_early import MOVED, move_early_one

    skipped: Counter[str] = Counter()
    for oid in ids:
        try:
            result = move_early_one(session, oid, user, batch=batch)
            if result == MOVED:
                session.commit()
                out["early_moved"].append(oid)
            else:
                session.rollback()
                skipped[result] += 1
        except Exception as exc:  # noqa: BLE001 - 한 건 실패가 나머지를 막지 않게(까닭은 로그에)
            session.rollback()
            logger.exception("auto_advance_production 앞 단계 주문 %s 실패", oid)
            out["failed"].append({"id": oid, "error": type(exc).__name__, "early": True})
    out["early_skipped"] = dict(skipped)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="시공일이 다가온 생산 주문을 시공 대기로(기본: 세기만)")
    parser.add_argument("--apply", action="store_true", help="스위치 env 가 켜져 있으면 실제로 넘긴다")
    parser.add_argument("--max-rows", type=int, default=DEFAULT_MAX_ROWS)
    args = parser.parse_args(argv)
    session, engine = _make_session()
    try:
        code, out = run(session, apply=args.apply, max_rows=args.max_rows)
    finally:
        session.close()
        engine.dispose()
    print("[auto_advance_production] " + json.dumps(out, ensure_ascii=False, default=str))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
