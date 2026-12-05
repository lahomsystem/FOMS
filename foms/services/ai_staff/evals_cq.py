"""'AI 시험' ↔ 능력 질문 — 시험 문제마다 붙은 질문 번호로 (나) '시험에서 맞혔나'를 센다(설계 글 2026-11-29-brain-cq-ruler 3.1 (나) ·
2단계 · 5.3). 읽기만. 회사 지식 온톨로지 화면(:func:`foms.services.brain.ontology_view.ontology_summary` 의 ``exam``)과 ⑪ '능력
질문' 줄이 이 값을 넘겨받는다 — 회사 지식 쪽은 AI 직원 쪽을 읽지 않는다.

- **번호**(SystemSetting :data:`TAGS_KEY`): ``{"tags": {"<차례 번호>": ["S05", …]}, "confirmed_at", "confirmed_by"}`` — 사장님이
  확인한 번호만(관리자 스크립트 ``scripts/maintenance/eval_cq_tags.py`` 가 넣는다). 빈 목록 = '번호 없음'으로 확인됨. 확인 날 ·
  확인한 사람이 없거나 꼴이 틀리면 번호는 없는 것으로 본다(확인 안 된 번호는 점수에 세지 않는다).
- **시험**: 마지막으로 점수를 낸 주간 시험(상태 :data:`.evals.SCORED` · 판정 자 :data:`.evals.JUDGE_VERSION`) 한 번의 채점 줄
  (:class:`AiStaffEvalMark` 의 차례 · 판정 코드 · 사장님 답만 — 글 없음)을 한 번 읽는다.
- **맞음**: 사장님 채점이 있으면 그것('보내도 돼요' · '맞게 넘김'), 없으면 AI 판정 통과 · 그대로 보냄 · 옳은 넘김. **틀림**: 옳지
  않은 넘김 · 거절 · 근거 없는 약속 · 틀림 코드. 판정 못 받음(그 밖 코드)은 세지 않는다. 근거가 사람 판단인 질문은 AI 판정으로는
  '옳은 넘김'만 맞음이다(그 질문은 사람이 정한다).
"""

from __future__ import annotations

from typing import Any, Mapping, Optional

from sqlalchemy import select

from foms.persistence.graft.models import AiStaffEvalMark
from foms.services.ai_staff import evals_meaning as meaning
from foms.services.ai_staff.evals import JUDGE_VERSION, SCORED, latest_results
from foms.services.ai_staff.evals_marks import ANSWER_BAD, ANSWER_HANDOFF_RIGHT, ANSWER_OK, ANSWER_SHOULD_ANSWER
from foms.services.brain.ontology_cqs import CQS, HUMAN_BASIS
from foms.services.datetime_kst import format_datetime_kst
from models import SystemSetting

__all__ = ["MAX_TAGS", "RIGHT_CODES", "TAGS_KEY", "WRONG_CODES", "cq_exam", "read_tags", "scored_run", "verdict"]

TAGS_KEY = "ai_staff_eval_cq_tags"
#: 문제 하나에 붙는 질문 번호 상한(설계 글 2단계 — 0 ~ 2개).
MAX_TAGS = 2
RIGHT_CODES = frozenset({meaning.PASS, meaning.COPIED, meaning.RIGHT_HANDOFF})
WRONG_CODES = frozenset({meaning.HANDOFF, meaning.REFUSED, "unsupported", *meaning.FAILS})
_OWNER_RIGHT = frozenset({ANSWER_OK, ANSWER_HANDOFF_RIGHT})
_OWNER_WRONG = frozenset({ANSWER_BAD, ANSWER_SHOULD_ANSWER})
_KNOWN = frozenset(cq.cq_id for cq in CQS)
_HUMAN = frozenset(cq.cq_id for cq in CQS if cq.basis == HUMAN_BASIS)


def read_tags(session: Any) -> dict[int, tuple[str, ...]]:
    """확인된 번호 — 차례 번호 → 질문 번호들(모듈 설명). 꼴이 틀린 줄 · 모르는 질문 번호 · 상한을 넘는 줄은 뺀다."""
    row = session.get(SystemSetting, TAGS_KEY, populate_existing=True)
    value = row.setting_value if row is not None and isinstance(row.setting_value, Mapping) else {}
    tags = value.get("tags")
    if not isinstance(tags, Mapping) or not value.get("confirmed_at") or not value.get("confirmed_by"):
        return {}
    out: dict[int, tuple[str, ...]] = {}
    for turn, cqs in tags.items():
        if not str(turn).isdigit() or not isinstance(cqs, list) or len(cqs) > MAX_TAGS:
            continue
        if all(isinstance(c, str) and c in _KNOWN for c in cqs):
            out[int(turn)] = tuple(dict.fromkeys(cqs))
    return out


def scored_run(session: Any) -> Optional[dict[str, Any]]:
    """마지막으로 점수를 낸 주간 시험 결과 줄(지금 판정 자) — 없으면 ``None``."""
    return next((run for run in latest_results(session)
                 if run.get("status") in SCORED and run.get("judge") == JUDGE_VERSION and isinstance(run.get("id"), int)),
                None)


def verdict(code: Any, owner: Any, *, human: bool = False) -> Optional[bool]:
    """문제 하나의 맞음(참) · 틀림(거짓) · 세지 않음(``None``) — 모듈 설명."""
    if owner in _OWNER_RIGHT:
        return True
    if owner in _OWNER_WRONG:
        return False
    if code in RIGHT_CODES:
        return code == meaning.RIGHT_HANDOFF if human else True
    return False if code in WRONG_CODES else None


def cq_exam(session: Any) -> Optional[dict[str, Any]]:
    """(나) 값 — ``{"by_cq": {질문: {"right", "judged"}}, "run", "run_at", "tagged", "untagged"}``. 점수를 낸 시험이 없으면 ``None``.

    ``tagged`` · ``untagged`` = 그 시험 채점 줄 가운데 번호가 확인된 · 안 된 문제 수(빈 목록 확인 포함)."""
    run = scored_run(session)
    if run is None:
        return None
    tags = read_tags(session)
    rows = session.execute(select(AiStaffEvalMark.turn_id, AiStaffEvalMark.judge_code, AiStaffEvalMark.owner_answer)
                           .where(AiStaffEvalMark.run_id == int(run["id"]))).all()
    by_cq: dict[str, dict[str, int]] = {}
    tagged = untagged = 0
    for turn_id, code, owner in rows:
        cqs = tags.get(int(turn_id))
        if cqs is None:
            untagged += 1
            continue
        tagged += 1
        for cq_id in cqs:
            right = verdict(code, owner, human=cq_id in _HUMAN)
            if right is None:
                continue
            mark = by_cq.setdefault(cq_id, {"right": 0, "judged": 0})
            mark["judged"] += 1
            mark["right"] += int(right)
    return {"by_cq": by_cq, "run": int(run["id"]), "run_at": format_datetime_kst(run.get("started_at"), "%Y-%m-%d"),
            "tagged": tagged, "untagged": untagged}
