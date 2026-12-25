"""매주 월요일에 AI 시험을 저절로 한 번 큐에 넣는다.

아래 조건이 모두 맞을 때만 넣는다. 사람이 누른 시험과 구별되게 누른 사람 칸은 비워 둔다.

1. 한국 시간으로 월요일이다. 그날 처음 불렸을 때 넣는다.
2. 시험 설정이 준비됐다.
3. 지난 `GAP` 안에 시작한 시험 가운데 돈을 쓴 것도, 누른 사람이 없는 것도 없다. 누른 사람이 없는 시험까지 보는 까닭은,
   돈을 쓰지 않고 '준비되지 않음'으로 끝나는 서버에서 부를 때마다 새로 넣어 지난 결과를 밀어내지 않게 하려는 것이다.
4. 돌고 있는 시험이 없다.

큐에 넣지 못하면 그 시험을 '실패'로 적어 단추가 막히지 않게 한다. 그 주에는 다시 넣지 않는다.
"""

from __future__ import annotations

import datetime
import logging
from typing import Any, Mapping

from foms.areas.assistant.service.state import KST
from foms.areas.ai_staff.service.evals import base as store

logger = logging.getLogger("foms.services.ai_staff.evals_weekly")
__all__ = ["GAP", "run_weekly_eval"]

#: 이 안에 돈을 쓴(또는 이 단계가 넣은) 결과 줄이 있으면 넣지 않는다.
GAP = datetime.timedelta(days=6)


def _counts(run: Mapping[str, Any], since: datetime.datetime) -> bool:
    """이번 주 몫으로 치는 결과 줄인가 — ``since`` 뒤에 시작했고 돈을 썼거나 누른 사람이 없다(모듈 설명 3)."""
    started = store.parse_started(run)
    if started is None or started < since:
        return False
    cost = store.parse_money(run.get("cost_usd", "0"))
    return run.get("actor_id") is None or (cost is not None and cost > 0)


def run_weekly_eval(session: Any, *, now: datetime.datetime) -> dict[str, Any]:
    """매주 한 번 넣기(모듈 설명). 커밋한다. ``{"off": 코드}`` 이면 넣지 않았다 — 바퀴 요약에 싣지 않는다."""
    if now.astimezone(KST).weekday() != 0:
        return {"off": "not_monday"}
    settings = store.read_eval_settings(session)
    if not settings.ready:
        session.rollback()
        return {"off": "not_ready"}
    since = store.naive_utc(now) - GAP
    if any(_counts(run, since) for run in store.latest_results(session)):
        session.rollback()
        return {"off": "already_this_week"}
    try:
        run = store.add_run(session, actor_id=None, now=now, settings=settings)
    except store.EvalError as exc:
        session.rollback()
        return {"off": "busy" if exc.code == "EVAL_BUSY" else exc.code}
    session.commit()
    if store.enqueue_run(run["id"]):
        logger.info("[AI 시험] 매주 한 번 줄에 넣음 run=%s", run["id"])
        return {"queued": run["id"]}
    store.update_run(session, run["id"], now, status=store.FAILED, code="queue_unavailable")
    session.commit()
    logger.warning("[AI 시험] 매주 한 번 줄 넣기 실패 — 이번 주는 다시 넣지 않는다 run=%s", run["id"])
    return {"queued": None, "code": "queue_unavailable"}
