"""상담 AI 평가."""

from __future__ import annotations

import datetime
from typing import Any, Iterable, Mapping

from foms.areas.ai_staff.service.evals import base as store, resume
from models import SystemSetting  # noqa: FOMS1 — 결과 줄이 아예 없는지를 봐야 하는데 설정 문은 없는 줄과 빈 줄을 가르지 않는다

__all__ = ["Swept", "give_up", "sweep_for_restart"]


class Swept(list):
    """다시 넣을 ``(시험 번호, 이어 푼 횟수)`` 목록. ``released`` 는 '멈춘 채 끝남'으로 푼 줄 수."""

    released: int = 0


def _stop(run: dict[str, Any], now: datetime.datetime) -> None:
    run.update(status=store.STALE, code=store.RESTART_CODE, finished_at=store._iso(now))  # noqa: SLF001 — 결과 줄과 같은 꼴로 때를 적는다


def sweep_for_restart(session: Any, now: datetime.datetime) -> Swept:
    """줄 섬 · 도는 중 줄을 이어 풀 것과 풀 것으로 가른다(커밋은 부르는 쪽).

    큐 소비자를 켜기 전에만 부른다(이전 프로세스의 평가는 이미 끊겼다). 결과 줄이 없으면 만들지 않고 지나가고, 바꿀 줄이 없으면
    아무것도 쓰지 않는다.

    Args:
        session: DB 세션.
        now: 마지막 소식 · 끝난 때로 적을 지금(시간대 없으면 UTC 로 본다).

    Returns:
        다시 넣을 ``(시험 번호, 이어 푼 횟수)`` 목록(``released`` 에 푼 줄 수).
    """
    swept = Swept()
    if session.get(SystemSetting, store.RESULTS_KEY) is None:
        return swept
    row = store._locked(session, store.RESULTS_KEY)  # noqa: SLF001 — 평가 쓰기 길과 같은 잠금
    runs = store._runs_of(row)  # noqa: SLF001 — 평가 쓰기 길과 같은 읽기
    cut = [run for run in runs if run.get("status") in store.ACTIVE]
    for run in cut:
        attempt = resume.attempt_of(run)
        if isinstance(run.get("plan"), Mapping) and attempt < resume.MAX_RESUMES:
            run.update(status=store.QUEUED, resumes=attempt + 1, heartbeat_at=store._iso(now))  # noqa: SLF001 — 결과 줄과 같은 꼴로 때를 적는다
            swept.append((int(run["id"]), attempt + 1))
        else:
            _stop(run, now)
            swept.released += 1
    if cut:
        store._put(row, {"runs": runs})  # noqa: SLF001 — 평가 파일끼리 함께 쓰는 쓰기 함수다
        session.flush()
    return swept


def give_up(session: Any, now: datetime.datetime, again: Iterable[tuple[int, int]]) -> int:
    """줄 일을 다시 넣지 못한 줄만 '멈춘 채 끝남'으로 푼다(커밋은 부르는 쪽). 아직 그 이어 푼 횟수로 '줄 섬'인 줄만 — 푼 줄 수."""
    wanted = {int(run_id): int(attempt) for run_id, attempt in again}
    if not wanted:
        return 0
    row = store._locked(session, store.RESULTS_KEY)  # noqa: SLF001 — 평가 쓰기 길과 같은 잠금
    runs = store._runs_of(row)  # noqa: SLF001 — 평가 쓰기 길과 같은 읽기
    gone = [run for run in runs if wanted.get(run.get("id")) == resume.attempt_of(run) and run.get("status") == store.QUEUED]
    for run in gone:
        _stop(run, now)
    if gone:
        store._put(row, {"runs": runs})  # noqa: SLF001 — 평가 파일끼리 함께 쓰는 쓰기 함수다
        session.flush()
    return len(gone)
