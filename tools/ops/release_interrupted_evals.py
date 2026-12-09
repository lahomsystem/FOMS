"""WORKER 컨테이너가 켜질 때 한 번 — 끊긴 상담 AI 시험 줄을 곧바로 '멈춤'으로 바꾼다.

상담 AI 시험은 RQ ``default`` 줄의 일로 WORKER 에서 돈다. 배포로 WORKER 가 다시 켜지면 도는 중이던 시험은
끊기는데 결과 줄은 '줄 섬' · '도는 중' 으로 남아, 화면은 15분 넘게 지나야 '응답 없이 중단됨' 이라 하고 DB 는 다음 시험을
시작할 때에야 풀렸다(2026-12-09 운영 54번 시험). 감독자(``tools/ops/worker_supervisor.py``)가 큐 소비자를 켜기 **전에**
이 스크립트를 한 번 부른다 — 소비자 하나가 혼자 다시 켜질 때는 부르지 않는다.

실패해도 종료 코드는 늘 0 이다(워커는 떠야 한다). 로그에는 예외 종류와 푼 줄 수만 남긴다(접속 주소 · 비밀 없음).

사용::

    python tools/ops/release_interrupted_evals.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from db import db_session  # noqa: E402
from foms.services.ai_staff import evals_restart  # noqa: E402
from foms.services.datetime_kst import now_utc_naive  # noqa: E402


def release(session=None) -> int:
    """끊긴 시험 줄을 풀고 커밋한다. 실패하면 되돌리고 0 (예외를 밖으로 내지 않는다).

    Args:
        session: DB 세션(시험 주입). 없으면 ``db_session``.

    Returns:
        푼 줄 수.
    """
    session = session if session is not None else db_session()
    try:
        count = evals_restart.release_for_restart(session, now_utc_naive())
        session.commit()
        return count
    except Exception as exc:  # noqa: BLE001 - 이 단계가 실패해도 워커는 떠야 한다
        session.rollback()
        print(f"[release-evals] failed: {type(exc).__name__}", flush=True)
        return 0
    finally:
        session.close()
        db_session.remove()


def main() -> int:
    """들머리 — 푼 줄 수를 한 줄로 알리고 0 을 돌려준다."""
    print(f"[release-evals] released={release()}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
