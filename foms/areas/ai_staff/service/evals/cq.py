"""AI 시험 문제에 붙은 능력 질문 번호로, 능력 질문마다 시험에서 몇 번 맞혔는지 센다.

읽기만 한다. 회사 지식 화면은 이 값을 넘겨받아 쓴다.

- 번호: 설정 `TAGS_KEY` 에 차례 번호마다 질문 번호가 적혀 있다. 확인한 때와 확인한 사람이 함께 적혀 있어야 쓴다. 빈 목록은
  '붙일 번호가 없음'을 확인했다는 뜻이다.
- 시험: 지금 판정 판(`JUDGE_VERSION`)으로 점수를 낸 가장 최근 시험 하나만 본다.
- 맞음과 틀림: 사람이 채점한 답이 있으면 그것을 따른다. 없으면 AI 판정을 따라 통과 · 직원 답과 같음 · 옳은 넘김은 맞음,
  그 밖의 넘김 · 거절 · 실패 코드는 틀림으로 센다. 판정을 받지 못한 문제는 세지 않는다.
- 사람이 정해야 하는 질문은 사람이 채점하지 않았다면 '옳은 넘김'일 때만 맞음이다. AI가 답하고 통과했어도 틀림으로 센다.
"""

from __future__ import annotations

from typing import Any, Mapping, Optional

from sqlalchemy import select

from foms.areas.ai_staff.service.evals.base import JUDGE_VERSION, SCORED, latest_results
from foms.areas.ai_staff.service.evals.marks import ANSWER_BAD, ANSWER_HANDOFF_RIGHT, ANSWER_OK, ANSWER_SHOULD_ANSWER
from foms.persistence.graft.models import AiStaffEvalMark
from foms.areas.ai_staff.service.evals import meaning
from foms.services.brain.ontology_cqs import CQS, HUMAN_BASIS
from foms.services.datetime_kst import format_datetime_kst
from models import SystemSetting  # noqa: FOMS1 — 이미 읽은 줄도 새로 읽어야 하는데 설정 문의 읽기는 그러지 않는다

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
