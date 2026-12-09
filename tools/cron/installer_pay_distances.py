"""설치 시공비 거리 재기(FOMS-cron 밤 단계 — 설계서 docs/specs/2026-12-09-installer-pay_SPEC.md §5.2.5).

지난달 · 이번 달 · 다음 달에 시공일이 든 주문의 현장 주소 가운데, 본사에서 잰 거리가 아직 없거나(``RETRY`` 로 잠깐 실패했거나
``REFRESH`` 로 다시 재기를 눌렀거나) 한 것만 카카오 길 찾기로 잰다. 같은 주소는 한 번만 잰다.

* 기본은 시험 돌리기(잴 수만 세고 카카오를 부르지 않는다). ``--apply`` 일 때만 잰다.
* 본사 좌표가 시공비 설정에 없으면 아무것도 안 하고 그렇게 한 줄 남긴 뒤 exit 0.
* 밤 한 번에 잴 수 ``--max`` 와 쓸 시간 ``--time-budget`` 에 상한이 있다. 못 잰 것은 다음 밤에 잰다.
* Flask 앱은 불러오지 않는다(앱 초기화가 Railway Heartbeat 시간 초과를 부른다 — expire_brain_proposals.py 와 같은 길).

로그에는 주문 번호 · 숫자만 찍는다(고객 이름 · 전화 · 주소 없음).
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from foms.services.db_url_resolver import sqlalchemy_url  # noqa: E402

logger = logging.getLogger("installer_pay_distances")


def _make_session():
    """DATABASE_URL 로 맨 세션을 만든다(Flask 앱 없이)."""
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    url = os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is not set")
    url = sqlalchemy_url(url)
    engine_kwargs: dict = {"pool_pre_ping": True}
    if "sqlite" not in url:
        engine_kwargs["connect_args"] = {"connect_timeout": 10}
    engine = create_engine(url, **engine_kwargs)
    return sessionmaker(bind=engine)(), engine


def run(*, apply: bool = False, session=None, converter=None, max_per_night: int | None = None,
        time_budget_seconds: float | None = None, today=None, now=None) -> dict:
    """거리 재기 한 번. 돌려주는 값은 :func:`foms.services.installer_pay.distance.run_nightly` 의 요약."""
    from foms.services.installer_pay import distance
    from foms.services.installer_pay.settings import load_settings

    own = session is None
    engine = None
    if own:
        session, engine = _make_session()
    try:
        _version, settings = load_settings(session)
        session.rollback()  # 설정을 읽은 트랜잭션을 닫는다(읽기만 했다)
        return distance.run_nightly(
            session,
            settings=settings,
            converter=converter,
            today=today,
            now=now,
            apply=apply,
            max_per_night=distance.DEFAULT_MAX_PER_NIGHT if max_per_night is None else max_per_night,
            time_budget_seconds=(distance.DEFAULT_TIME_BUDGET_SECONDS if time_budget_seconds is None
                                 else time_budget_seconds),
        )
    except Exception:
        session.rollback()
        raise
    finally:
        if own:
            session.close()
            if engine is not None:
                engine.dispose()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="설치 시공비 거리 재기(기본: 시험 돌리기 — 세기만)")
    parser.add_argument("--apply", action="store_true", help="카카오로 실제로 재서 표에 쓴다")
    parser.add_argument("--max", type=int, default=None, dest="max_per_night", help="밤 한 번에 잴 수 상한")
    parser.add_argument("--time-budget", type=float, default=None, help="밤 한 번에 쓸 시간(초)")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    summary = run(apply=args.apply, max_per_night=args.max_per_night, time_budget_seconds=args.time_budget)
    if summary.get("status") == "no_origin":
        logger.info("installer_pay_distances 본사 좌표가 설정에 없어 아무것도 하지 않았어요 %s", summary)
    else:
        logger.info("installer_pay_distances %s", summary)
    return 0


if __name__ == "__main__":
    sys.exit(main())
