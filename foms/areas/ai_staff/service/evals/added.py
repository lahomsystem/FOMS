"""상담 AI 평가."""

from __future__ import annotations

import dataclasses
import datetime
from typing import Any, Callable, Mapping, Optional, Sequence

from sqlalchemy import select

from foms.areas.ai_staff.service.evals import base as store, repeat
from models import CsAgentTurn

__all__ = ["ADDED_CAP_STOP", "ADDED_TIME_STOP", "attach", "cases_of", "remaining", "settle", "solve", "start"]

#: 고정 묶음은 모두 풀고 덧붙인 문제에서 멈춘 시험의 까닭 코드(상태는 '완료').
ADDED_CAP_STOP, ADDED_TIME_STOP = "added_cap", "added_time"
_COUNTERS = ("onto_cases", "photo_cases", "case_turns")


def _cases(session: Any, ids: Sequence[int], at: Optional[datetime.datetime]) -> dict[int, store.EvalCase]:
    """번호 → 덧붙인 차례(가린 질문 · 직원 답이 있는 켠 브랜드의 줄만 — ``at`` 이 있으면 그때 뒤에 생긴 줄은 뺀다)."""
    if not ids:
        return {}
    where = [CsAgentTurn.id.in_(list(ids)), CsAgentTurn.staff_reply_masked.isnot(None)]
    if at is not None:
        where += list(store._where(at))  # noqa: SLF001 — 고정 묶음과 같은 조건
    rows = session.execute(select(*store._TEXT_COLUMNS).where(*where))  # noqa: SLF001 — 고정 묶음과 같은 칸만 읽는다
    return {int(row.id): dataclasses.replace(store._case(row, store.SET_PAST), added=True) for row in rows}  # noqa: SLF001 — 고정 묶음과 같은 꼴로 만든다


def attach(session: Any, settings: store.EvalSettings, eval_set: store.EvalSet, now: datetime.datetime) -> store.EvalSet:
    """묶음에 덧붙인 문제를 단다. 설정 번호 차례 그대로이고, 겹치는 번호 · 지금 조건에 안 맞는 번호는 빠진다."""
    skip = {*settings.fixed_ids, *settings.excluded_ids, *(case.turn_id for case in eval_set.past)}
    wanted = [n for n in dict.fromkeys(settings.added_ids) if n not in skip]
    found = _cases(session, wanted, store.naive_utc(now))
    return dataclasses.replace(eval_set, added=tuple(found[n] for n in wanted if n in found))


def start(eval_set: store.EvalSet) -> dict[str, int]:
    """결과 줄 ``added`` 처음 값 — 덧붙인 문제가 없으면 빈 칸(칸 자체를 싣지 않는다)."""
    return {"total": len(eval_set.added), "done": 0, "passed": 0} if eval_set.added else {}


def cases_of(session: Any, ids: Sequence[int]) -> Optional[tuple[store.EvalCase, ...]]:
    """이어 풀기 — 번호로 덧붙인 차례를 다시 읽는다(번호 차례 그대로). 한 줄이라도 없으면 ``None``."""
    found = _cases(session, ids, None)
    return tuple(found[n] for n in ids) if len(found) == len(set(ids)) else None


def remaining(plan: Mapping[str, Any], tally: repeat.Tally) -> list[int]:
    """아직 안 푼 덧붙인 차례 번호 — 센 수(``added.done``) 뒤부터다(``plan`` 에 칸이 없는 줄은 없음)."""
    return list(plan.get("added") or [])[int(tally.added.get("done", 0)):]


def solve(tally: repeat.Tally, attempt: Callable[[], tuple[Any, ...]]) -> None:
    """덧붙인 차례 하나를 한 번 풀고 ``added`` 에만 센다. 상한 예외는 그대로 올린다(그 차례는 세지 않는다)."""
    kept = tuple(getattr(tally, name) for name in _COUNTERS)
    try:
        solved = attempt()
    finally:
        for name, value in zip(_COUNTERS, kept):
            setattr(tally, name, value)
    part = dict(tally.added)
    part["done"] = int(part.get("done", 0)) + 1
    part["passed"] = int(part.get("passed", 0)) + int(repeat.passed(solved))
    tally.added = part


def settle(tally: repeat.Tally, status: str, code: Optional[str]) -> tuple[str, Optional[str]]:
    """끝 상태 고르기 — 고정 묶음을 모두 풀고 덧붙인 문제에서 돈 · 시간 상한에 멈췄으면 '완료' + 까닭 코드, 그 밖에는 그대로."""
    part = tally.added
    fixed_done = (tally.past.get("done", 0) >= tally.past.get("total", 0)
                  and tally.risk.get("done", 0) >= tally.risk.get("total", 0))
    if not part or part.get("done", 0) >= part.get("total", 0) or not fixed_done:
        return status, code
    if status == store.CAP_STOPPED:
        return store.DONE, ADDED_CAP_STOP
    if status == store.TIME_STOPPED:
        return store.DONE, ADDED_TIME_STOP
    return status, code
