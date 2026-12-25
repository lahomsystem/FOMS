"""도중에 끊긴 AI 시험을 끊긴 문제부터 이어서 푼다.

- 처음 푸는 시험: 풀 차례 번호(`plan`)와 조건 열쇠(`resume_key`)를 결과 줄에 먼저 적어 둔다.
- 이어 푸는 시험: 문제를 새로 뽑지 않는다. `plan` 에서 이미 센 수 뒤의 번호만 다시 읽고, 세던 값은 결과 줄에서 되살린다.
- 조건 열쇠가 다르거나 문제 줄이 지워졌으면 이어 풀지 않고 `RESUME_CHANGED` 로 끝낸다. 지식 · 설정 · 모델이 바뀐 뒤의
  점수가 앞의 점수와 섞이지 않게 하려는 것이다.
- 끊긴 문제는 처음부터 다시 푼다. 그 문제의 채점 줄이 남아 있으면 지우되, 사람이 채점한 줄은 남긴다.

결과 줄에 새로 세는 칸을 더하면 `_TALLY_FIELDS` 에도 넣어야 이어 풀 때 값이 되살아난다.
`evals.run` 을 가져오지 않는다. 시험 몸체(`run`)는 부르는 쪽이 넘긴다.
"""

from __future__ import annotations

import copy
import functools
import hashlib
import json
import logging
import pathlib
from decimal import Decimal
from typing import Any, Mapping, Optional, Sequence

from sqlalchemy import delete

from foms.areas.assistant.service.latest_models import resolve
from foms.areas.assistant.service.onto.settings import eval_cases_on, general_rule_mode
from foms.persistence.graft.models import AiStaffEvalMark
from foms.areas.ai_staff.service.evals import added, base as store, repeat
from foms.areas.assistant.service.ai import prompt

logger = logging.getLogger("foms.services.ai_staff.evals_resume")

__all__ = ["MAX_RESUMES", "RELEASED", "RESUME_CHANGED", "attempt_of", "begin", "changed", "key_of", "plan_of", "remaining",
           "restore", "source_hash"]
MAX_RESUMES = 3  # 한 시험을 이어 풀 수 있는 가장 많은 횟수 — 넘으면 다시 켜질 때 '멈춘 채 끝남'
RESUME_CHANGED = "resume_changed"  # 그사이 조건이 바뀌어 이어 풀지 못한 까닭 코드
RELEASED = "released"  # 제 결과 줄이 이미 풀림 · 다른 이어 푼 횟수가 줄을 잡음
_AREAS = pathlib.Path(__file__).resolve().parents[3]
#: 시험 점수를 바꿀 수 있는 코드가 있는 폴더.
_SCORED = ("assistant/schemas", "assistant/queries", "assistant/service", "ai_staff/service/evals")

#: 결과 줄에 차례마다 통째로 적는 칸(:meth:`evals.repeat.Tally.fields`) — 같은 이름에서 되살린다.
_TALLY_FIELDS = ("past", "risk", "codes", "failures", "handoffs", "handoff_kinds", "handoff_cases", "onto_cases", "photo_cases",
                 "case_turns", "steady", "case_marks", "ctx_cases", "added")
_SETUP_FIELDS = ("knowledge_versions", "eval_cases_enabled", "general_rule_answer_mode", "repeats", "set_key", "missing", "excluded")


@functools.lru_cache(maxsize=1)  # noqa: FOMS1 — 도는 동안 바뀌지 않는 코드 파일의 해시라 회사 자료가 아니다
def source_hash() -> str:
    """상담 AI 와 시험 코드의 해시 앞 12자. 배포로 코드가 바뀌면 달라져, 앞 코드로 매긴 점수와 섞이지 않는다."""
    digest = hashlib.sha1()
    for path in sorted(path for folder in _SCORED for path in (_AREAS / folder).rglob("*.py")):
        try:
            body = path.read_bytes().replace(b"\r\n", b"\n")
        except OSError:
            body = b""
        digest.update(f"{path.relative_to(_AREAS).as_posix()}\n".encode("utf-8"))
        digest.update(body)
    return digest.hexdigest()[:12]


def attempt_of(row: Optional[Mapping[str, Any]]) -> int:
    """결과 줄의 이어 푼 횟수(칸이 없는 옛 줄은 0)."""
    try:
        return max(0, int((row or {}).get("resumes") or 0))
    except (TypeError, ValueError):
        return 0


def _setup(run: Any, eval_set: store.EvalSet) -> dict[str, Any]:
    """결과 줄에 적는 조건 칸 — 승인 지식 판 · 사례 칸 켬 · 일반 규칙 방식 · 되풀이 수 · 고정 지문 · 뺀 문제."""
    return {"knowledge_versions": {brand: item.version for brand, item in run.knowledge.items()},
            "eval_cases_enabled": bool(eval_cases_on(run.cfg)), "general_rule_answer_mode": general_rule_mode(run.cfg),
            **repeat.setup_fields(run.settings, eval_set)}


def _model_of(run: Any) -> str:
    """실제로 부를 초안 모델 — 새 모델로 바뀌면 이어 풀지 않고 처음부터 푼다."""
    return resolve(run.session, run.cfg.model_for(prompt.PURPOSE_DRAFT)).model


def key_of(run: Any) -> str:
    """같은 조건인지 가리는 열쇠 — 판정 판 · 모델 · 조건 칸(묶음에서 빠진 수 ``missing`` 은 빼고) · 관리 칸 판 · 소스 해시."""
    setup = {name: value for name, value in _setup(run, store.EvalSet()).items() if name != "missing"}
    parts = {"judge": store.JUDGE_VERSION, "model": _model_of(run), "setup": setup,
             "panel": int(run.cfg.version or 0), "source": source_hash(), "added": list(run.settings.added_ids)}
    return hashlib.sha1(json.dumps(parts, sort_keys=True, ensure_ascii=True).encode("ascii")).hexdigest()[:16]


def plan_of(eval_set: store.EvalSet) -> dict[str, list[int]]:
    """풀 차례 번호 — 이어 풀 때 묶음을 다시 만들지 않고 이 목록에서 센 수 뒤만 푼다. 덧붙인 문제가 있을 때만 ``added`` 칸이 붙는다."""
    plan = {store.SET_PAST: [case.turn_id for case in eval_set.past], store.SET_RISK: [case.turn_id for case in eval_set.risk]}
    if eval_set.added:
        plan["added"] = [case.turn_id for case in eval_set.added]
    return plan


def changed(row: Mapping[str, Any], key: str) -> bool:
    """이어 풀 수 없나 — 열쇠가 다르거나 · 열쇠 · 풀 차례 목록이 없거나 꼴이 틀리다."""
    plan = row.get("plan")
    ok = isinstance(plan, Mapping) and all(isinstance(plan.get(kind), list) for kind in (store.SET_PAST, store.SET_RISK)) \
        and isinstance(plan.get("added", []), list)
    return not ok or row.get("resume_key") != key


def restore(tally: repeat.Tally, row: Mapping[str, Any]) -> None:
    """결과 줄에서 세던 값을 되살린다 — 수 · 차례 목록은 같은 이름의 칸에서, 쓴 돈은 ``cost_usd`` 에서."""
    for name in _TALLY_FIELDS:
        if name in row:
            setattr(tally, name, copy.deepcopy(row[name]))
    tally.setup = {name: copy.deepcopy(row[name]) for name in _SETUP_FIELDS if name in row}
    tally.spent = Decimal(str(row.get("cost_usd") or "0"))


def remaining(plan: Mapping[str, Sequence[int]], tally: repeat.Tally) -> tuple[list[int], list[int]]:
    """아직 안 센 차례 번호 — (지난 상담, 위험 문장). 센 수(``done``) 뒤부터다."""
    return (list(plan[store.SET_PAST][int(tally.past.get("done", 0)):]),
            list(plan[store.SET_RISK][int(tally.risk.get("done", 0)):]))


def _stop(run: Any, status: str, code: str) -> tuple[str, Optional[str]]:
    """결과 줄을 집계는 건드리지 않고 끝 상태로 적는다. 줄이 풀렸거나 이어 푼 횟수가 다르면 되돌리고 '풀림'."""
    if not store.update_run(run.session, run.run_id, run.now(), attempt=run.attempt, status=status, code=code):
        run.session.rollback()
        logger.warning("[AI 시험] 결과 줄이 풀려 멈춤 run=%s", run.run_id)
        return store.STALE, RELEASED
    run.session.commit()
    logger.info("[AI 시험] 이어 풀지 않음 run=%s code=%s attempt=%s", run.run_id, code, run.attempt)
    return status, code


def _first(run: Any) -> tuple[Optional[list[store.EvalCase]], Optional[tuple[str, Optional[str]]]]:
    """처음 푸는 시험 — 묶음을 만들고 ``plan`` · ``resumes`` · ``resume_key`` 를 첫 소식과 같이 적는다."""
    eval_set = repeat.without_excluded(run.settings, store.build_eval_set(run.session, run.now(), run.settings))
    eval_set = added.attach(run.session, run.settings, eval_set, run.now())  # 고정 묶음 뒤에 풀 덧붙인 문제
    run.tally.past["total"], run.tally.risk["total"] = len(eval_set.past), len(eval_set.risk)
    run.tally.added = added.start(eval_set)
    run.tally.setup = _setup(run, eval_set)
    alive = store.update_run(run.session, run.run_id, run.now(), attempt=run.attempt, model=_model_of(run),
                             plan=plan_of(eval_set), resumes=0, resume_key=key_of(run), **run.tally.fields())
    if not alive:
        run.session.rollback()
        return None, (store.STALE, RELEASED)
    run.session.commit()
    return [*eval_set.past, *eval_set.risk, *eval_set.added], None


def _again(run: Any) -> tuple[Optional[list[store.EvalCase]], Optional[tuple[str, Optional[str]]]]:
    """이어 푸는 시험 — 조건이 같으면 세던 값을 되살리고 남은 차례만 다시 읽는다. 다르면 집계를 건드리지 않고 끝낸다."""
    row = run.row
    if changed(row, key_of(run)):
        return None, _stop(run, store.STALE, RESUME_CHANGED)
    restore(run.tally, row)
    todo_past, todo_risk = remaining(row["plan"], run.tally)
    eval_set = store.cases_of(run.session, todo_past, todo_risk)
    todo_added = added.cases_of(run.session, added.remaining(row["plan"], run.tally))
    if eval_set is None or todo_added is None:  # 그사이 차례 줄이 지워졌다 — 같은 문제로 이을 수 없다
        return None, _stop(run, store.STALE, RESUME_CHANGED)
    if not store.update_run(run.session, run.run_id, run.now(), attempt=run.attempt):  # 마지막 소식 · 내 몫인지 확인
        run.session.rollback()
        return None, (store.STALE, RELEASED)
    if todo_past:  # 커밋 구멍으로 남은 채점 줄 — 사람이 채점한 줄은 남긴다
        run.session.execute(delete(AiStaffEvalMark).where(
            AiStaffEvalMark.run_id == run.run_id, AiStaffEvalMark.turn_id.in_(todo_past), AiStaffEvalMark.owner_answer.is_(None)))
    run.session.commit()
    return [*eval_set.past, *eval_set.risk, *todo_added], None


def begin(run: Any) -> tuple[Optional[list[store.EvalCase]], Optional[tuple[str, Optional[str]]]]:
    """``_loop`` 머리 — ``(풀 차례들, None)`` 또는 ``(None, (상태, 코드))``(더 돌지 않고 그 상태로 끝낸다).

    ``run`` 은 :class:`evals.run._Run`(``session`` · ``run_id`` · ``settings`` · ``cfg`` · ``knowledge`` · ``tally`` · ``row`` · ``attempt`` ·
    ``now()``)다. 이어 푸는 시험이 아닌 줄(``attempt`` 0)은 처음 푸는 길이다."""
    return _again(run) if run.attempt > 0 else _first(run)
