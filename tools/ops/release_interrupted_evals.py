"""WORKER 컨테이너가 켜질 때 한 번 — 끊긴 상담 AI 시험 줄을 가려, 이어 풀 시험은 줄 일을 다시 넣고 나머지는 '멈춤'으로 바꾼다.

상담 AI 시험은 RQ ``default`` 줄의 일로 WORKER 에서 돈다. 배포로 WORKER 가 다시 켜지면 도는 중이던 시험은
끊기는데 결과 줄은 '줄 섬' · '도는 중' 으로 남아, 화면은 15분 넘게 지나야 '응답 없이 중단됨' 이라 하고 DB 는 다음 시험을
시작할 때에야 풀렸다(2026-12-09 운영 54번 시험). 감독자(``tools/ops/worker_supervisor.py``)가 큐 소비자를 켜기 **전에**
이 스크립트를 한 번 부른다 — 소비자 하나가 혼자 다시 켜질 때는 부르지 않는다.

풀 차례 목록이 있는 시험은 끊긴 곳부터 이어 푼다(설계서 2026-12-15-ai-eval-resume): 결과 줄을 '줄 섬'으로 되돌려 **커밋한 뒤**
줄마다 줄 일을 다시 넣는다. 넣기에 실패한 줄만 '멈춘 채 끝남'으로 푼다. 감독자가 기다리는 시간은 30초라 넣기는 줄마다 한 번뿐이다.

실패해도 종료 코드는 늘 0 이다(워커는 떠야 한다). 로그에는 예외 종류와 줄 수만 남긴다(접속 주소 · 비밀 없음).

사용::

    python tools/ops/release_interrupted_evals.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from db import db_session  # noqa: E402
from foms.services.ai_staff import evals, evals_restart  # noqa: E402
from foms.services.datetime_kst import now_utc_naive  # noqa: E402


def _enqueue(run_id: int, attempt: int) -> bool:
    """줄 일 하나를 다시 넣는다. 예외는 '못 넣음'으로 본다(워커는 떠야 한다)."""
    try:
        return bool(evals.enqueue_run(run_id, attempt))
    except Exception as exc:  # noqa: BLE001 - 큐 연결 오류 등
        print(f"[release-evals] enqueue failed: {type(exc).__name__}", flush=True)
        return False


def release(session=None) -> tuple[int, int]:
    """끊긴 시험 줄을 가려 커밋하고 이어 풀 줄의 줄 일을 다시 넣는다. 실패하면 되돌리고 ``(0, 0)`` (예외를 밖으로 내지 않는다).

    Args:
        session: DB 세션(시험 주입). 없으면 ``db_session``.

    Returns:
        ``(푼 줄 수, 이어 풀려고 다시 넣은 줄 수)``.
    """
    session = session if session is not None else db_session()
    try:
        swept = evals_restart.sweep_for_restart(session, now_utc_naive())
        session.commit()
        released, failed = swept.released, [pair for pair in swept if not _enqueue(*pair)]
        if failed:  # 넣지 못한 줄만 푼다(여기서 또 실패해도 앞의 셈은 이미 커밋됐으니 실제 수를 알린다 — 남은 줄은 15분 뒤 풀린다)
            try:
                released += evals_restart.give_up(session, now_utc_naive(), failed)
                session.commit()
            except Exception as exc:  # noqa: BLE001
                session.rollback()
                print(f"[release-evals] give_up failed: {type(exc).__name__}", flush=True)
        return released, len(swept) - len(failed)
    except Exception as exc:  # noqa: BLE001 - 이 단계가 실패해도 워커는 떠야 한다
        session.rollback()
        print(f"[release-evals] failed: {type(exc).__name__}", flush=True)
        return 0, 0
    finally:
        session.close()
        db_session.remove()


def main() -> int:
    """들머리 — 푼 줄 수 · 이어 풀려고 다시 넣은 줄 수를 한 줄로 알리고 0 을 돌려준다."""
    released, resumed = release()
    print(f"[release-evals] released={released} resumed={resumed}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
