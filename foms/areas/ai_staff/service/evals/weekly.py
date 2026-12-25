"""'AI 시험' 매주 저절로 한 번."""

from __future__ import annotations

import datetime
import logging
from typing import Any, Mapping

from foms.areas.assistant.service.state import KST
from foms.areas.ai_staff.service.evals import base as store

logger = logging.getLogger(__name__)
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
