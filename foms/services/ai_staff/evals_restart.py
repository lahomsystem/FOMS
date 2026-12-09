"""상담 AI 평가 — WORKER 가 다시 켜질 때 끊긴 시험 줄 풀기(500줄 상한으로 :mod:`.evals` 에서 뗐다).

시험은 WORKER 의 RQ 줄 일로 돈다. 배포로 WORKER 컨테이너가 다시 켜지면 도는 중이던 시험은 끊기는데 결과 줄은 '줄 섬' ·
'도는 중' 으로 남는다. 컨테이너 시작 때 한 번(``tools/ops/release_interrupted_evals.py`` — 감독자가 큐 소비자를 켜기 전에 부른다)
그 줄들을 곧바로 '멈춘 채 끝남' + 까닭 :data:`.evals.RESTART_CODE` 로 바꾼다. 화면 글은 :mod:`.evals_view`.
"""

from __future__ import annotations

import datetime
from typing import Any

from foms.services.ai_staff import evals as store
from models import SystemSetting

__all__ = ["release_for_restart"]


def release_for_restart(session: Any, now: datetime.datetime) -> int:
    """줄 섬 · 도는 중 줄을 곧바로 '멈춘 채 끝남'(까닭 :data:`.evals.RESTART_CODE`)으로 푼다(커밋은 부르는 쪽).

    큐 소비자를 켜기 전에만 부른다(이전 프로세스의 평가는 이미 끊겼다). 결과 줄이 없으면 만들지 않고 지나가고,
    풀 줄이 없으면 아무것도 쓰지 않는다.

    Args:
        session: DB 세션.
        now: 끝난 때로 적을 지금(시간대 없으면 UTC 로 본다).

    Returns:
        푼 줄 수.
    """
    if session.get(SystemSetting, store.RESULTS_KEY) is None:
        return 0
    row = store._locked(session, store.RESULTS_KEY)  # noqa: SLF001 — 평가 쓰기 길과 같은 잠금
    runs = store._runs_of(row)  # noqa: SLF001
    cut = [run for run in runs if run.get("status") in store.ACTIVE]
    for run in cut:
        run.update(status=store.STALE, code=store.RESTART_CODE, finished_at=store._iso(now))  # noqa: SLF001
    if cut:
        store._put(row, {"runs": runs})  # noqa: SLF001
        session.flush()
    return len(cut)
