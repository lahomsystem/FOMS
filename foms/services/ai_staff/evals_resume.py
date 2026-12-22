"""상담 AI 평가 — 끊긴 곳부터 이어 풀기(설계서 2026-12-15-ai-eval-resume 2).

운영 WORKER 가 다시 켜지면 도는 시험이 끊긴다. 이 모듈은 :mod:`.evals_run` 의 ``_loop`` 머리가 부르는 ``begin`` 한 곳으로 두 길을 가른다.

- **처음 푸는 시험**(이어 푼 횟수 ``resumes`` 가 0): 묶음을 만들고, 결과 줄에 ``plan``(풀 차례 번호 — ``{"past": [...], "risk": [...]}``) ·
  ``resumes`` · ``resume_key`` 를 첫 소식과 같이 적는다.
- **이어 푸는 시험**(``resumes`` 가 1 이상 — 다시 켜질 때 줄 섬으로 되돌린 줄): ``resume_key`` 가 지금 값과 같을 때만 이어 푼다.
  묶음은 다시 만들지 않는다 — ``plan`` 에서 이미 센 수(``past.done`` · ``risk.done``) 뒤 번호만 다시 읽는다. 세던 값은 결과 줄에서
  되살린다. 하나라도 다르면 집계를 건드리지 않고 '멈춘 채 끝남' + :data:`RESUME_CHANGED` 로 끝낸다(지식 · 설정 · 두뇌 코드가 바뀐 뒤의
  점수가 섞이지 않게).

차례 하나의 채점 줄(:func:`.evals_marks.record`)과 집계는 한 커밋에 들어가므로, 끊긴 차례는 채점 줄도 집계도 없다 — 그 차례부터 처음
부터 푼다. 그래도 남은 번호의 채점 줄이 있으면(커밋 구멍으로 남은 것) 지운다. 사장님이 채점한 줄은 남긴다.

이 모듈은 :mod:`.evals_run` 을 가져오지 않는다(:mod:`.evals_repeat` 와 같은 버릇 — ``run`` 은 부르는 쪽이 넘긴다).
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

from foms.persistence.graft.models import AiStaffEvalMark
from foms.services.ai_staff import evals as store
from foms.services.ai_staff import evals_added as added
from foms.services.ai_staff import evals_repeat as repeat
from foms.services.cs_agent import brain_prompt as prompt
from foms.services.cs_agent.latest_models import resolve
from foms.services.cs_agent.onto_settings import eval_cases_on, general_rule_mode

logger = logging.getLogger(__name__)
__all__ = ["MAX_RESUMES", "RELEASED", "RESUME_CHANGED", "attempt_of", "begin", "changed", "key_of", "plan_of", "remaining",
           "restore", "source_hash"]

MAX_RESUMES = 3  # 한 시험을 이어 풀 수 있는 가장 많은 횟수 — 넘으면 다시 켜질 때 '멈춘 채 끝남'
RESUME_CHANGED = "resume_changed"  # 그사이 조건이 바뀌어 이어 풀지 못한 까닭 코드
RELEASED = "released"  # 제 결과 줄이 이미 풀림 · 다른 이어 푼 횟수가 줄을 잡음
_SERVICES = pathlib.Path(__file__).resolve().parents[1]
#: 결과 줄에 차례마다 통째로 적는 칸(:meth:`.evals_repeat.Tally.fields`) — 같은 이름에서 되살린다.
_TALLY_FIELDS = ("past", "risk", "codes", "failures", "handoffs", "handoff_kinds", "handoff_cases", "onto_cases", "photo_cases",
                 "case_turns", "steady", "case_marks", "ctx_cases", "added")
_SETUP_FIELDS = ("knowledge_versions", "eval_cases_enabled", "general_rule_answer_mode", "repeats", "set_key", "missing", "excluded")


@functools.lru_cache(maxsize=1)
def source_hash() -> str:
    """상담 두뇌(``cs_agent/*.py``)와 평가(``ai_staff/evals*.py``) 소스의 해시(앞 12자) — 코드가 바뀐 배포 뒤의 점수와 섞지 않으려는 열쇠."""
    digest = hashlib.sha1()
    for path in sorted((*(_SERVICES / "cs_agent").glob("*.py"), *(_SERVICES / "ai_staff").glob("evals*.py"))):
        try:
            body = path.read_bytes().replace(b"\r\n", b"\n")
        except OSError:
            body = b""
        digest.update(f"{path.parent.name}/{path.name}\n".encode("utf-8"))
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
    if todo_past:  # 커밋 구멍으로 남은 채점 줄 — 사장님이 채점한 줄은 남긴다
        run.session.execute(delete(AiStaffEvalMark).where(
            AiStaffEvalMark.run_id == run.run_id, AiStaffEvalMark.turn_id.in_(todo_past), AiStaffEvalMark.owner_answer.is_(None)))
    run.session.commit()
    return [*eval_set.past, *eval_set.risk, *todo_added], None


def begin(run: Any) -> tuple[Optional[list[store.EvalCase]], Optional[tuple[str, Optional[str]]]]:
    """``_loop`` 머리 — ``(풀 차례들, None)`` 또는 ``(None, (상태, 코드))``(더 돌지 않고 그 상태로 끝낸다).

    ``run`` 은 :class:`.evals_run._Run`(``session`` · ``run_id`` · ``settings`` · ``cfg`` · ``knowledge`` · ``tally`` · ``row`` · ``attempt`` ·
    ``now()``)다. 이어 푸는 시험이 아닌 줄(``attempt`` 0)은 처음 푸는 길이다."""
    return _again(run) if run.attempt > 0 else _first(run)
