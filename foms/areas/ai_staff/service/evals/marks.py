"""AI 시험의 초안을 남겨 두고, 관리자가 하루 `DAILY_LIMIT` 개까지 직접 채점하게 한다.

- 남기기(`record`): 지난 상담 차례마다 한 줄이다. 초안은 가리고 검사까지 지난 글만 남기고, 걸리면 줄을 만들지 않는다.
  둘째 풀이부터는 `tries` 칸에 담으며, 채점과 견주기는 첫 풀이만 쓴다.
- 비우기(`blank_old`): `KEEP` 이 지난 줄은 초안과 판정 까닭을 지우고 `tries` 를 통째로 비운다. 채점한 답과 첫 풀이의
  코드 · 표 목록은 남는다.
- 채점할 차례(`queue_view`): 새 시험부터 AI가 통과라 한 것, 실패라 한 것, 넘긴 것을 번갈아 낸다. AI의 판정은 화면에
  보내지 않는다. 채점하는 사람이 AI 판정에 끌려가지 않게 하려는 것이다.
- 채점 저장(`save_mark`): 화면이 보낸 값을 서버가 다시 검사한다. 이미 채점했거나 오래된 줄은 받지 않는다.
- 견주기 재료(`graded_pairs` · `observed`): `schemas.evals.calibrate` 가 통과율을 바로잡을 때 쓴다.

채점 화면과 저장은 ADMIN만 쓸 수 있다. 로그와 감사 줄에는 번호 · 코드 · 수만 싣는다. 커밋은 부르는 쪽이 한다.
"""

from __future__ import annotations

import collections
import datetime
import logging
from typing import Any, Mapping, Optional, Sequence

from sqlalchemy import func, null, or_, select

from foms.areas.assistant.service.masking.mask import MaskLeak, mask, require_masked
from foms.areas.assistant.service.state import KST
from foms.persistence.graft.models import AiStaffEvalMark, MARK_ANSWERS, MARK_FAIL_KINDS
from foms.areas.ai_staff.service.evals import base as store, meaning
from foms.services.audit_writer import normalize_security_detail
from models import CsAgentTurn, SecurityLog

logger = logging.getLogger("foms.services.ai_staff.evals_marks")

__all__ = [
    "ANSWERS", "AUDIT_MARK", "DAILY_LIMIT", "FAIL_KINDS", "FAIL_LABELS", "HANDOFF_SAID", "KEEP", "TRY_CHARS", "blank_old",
    "graded_pairs", "graded_today", "judge_passed", "observed", "queue_view", "record", "save_mark",
]
ANSWER_OK, ANSWER_BAD, ANSWER_HANDOFF_RIGHT, ANSWER_SHOULD_ANSWER = MARK_ANSWERS
ANSWERS, FAIL_KINDS = MARK_ANSWERS, MARK_FAIL_KINDS
DRAFT_ANSWERS = (ANSWER_OK, ANSWER_BAD)
HANDOFF_ANSWERS = (ANSWER_HANDOFF_RIGHT, ANSWER_SHOULD_ANSWER)

#: 틀린 종류 → 화면 말.
FAIL_LABELS: dict[str, str] = {"wrong_fact": "사실과 다름", "no_basis": "근거 없는 약속", "tone": "말투가 맞지 않음"}
DAILY_LIMIT = 30
KEEP = datetime.timedelta(days=90)

#: 둘째 풀이부터 남기는 풀이 하나의 초안 글자 상한(가림 검사 뒤에 자른다) · 표 목록 글 상한(칸 길이).
TRY_CHARS = 2000
VOTES_CHARS = 64

#: 채점할 차례 후보로 읽는 줄 수(새 시험부터) — 번갈아 고르기 재료.
POOL = 300
AUDIT_MARK = "AI_STAFF_EVAL_MARK"

#: 넘김 · 거절 코드(초안 없음 — 넘김 단추) · AI 통과 코드 · 판정을 못 받은 코드(채점할 차례로 내지 않는다).
HANDOFF_CODES = frozenset({meaning.HANDOFF, meaning.RIGHT_HANDOFF, meaning.REFUSED})
PASS_CODES = frozenset({meaning.COPIED, meaning.PASS})
UNJUDGED = frozenset({meaning.UNKNOWN, meaning.MASK_LEAK})

#: 넘긴 까닭 코드 → 채점 화면의 쉬운 말(:data:`foms.areas.assistant.service.ai.prompt.HANDOFF_REASONS` + 까닭 없음 · 거절).
HANDOFF_SAID: dict[str, str] = {
    "none": "이유 없이 빈 초안을 냈습니다.", "unsure": "회사 지식에 근거가 없다고 판단했습니다.",
    "human_only_amount": "담당자가 정해야 하는 금액이라고 판단했습니다.", "discount_refund": "할인이나 환불 상담이라고 판단했습니다.",
    "schedule": "날짜나 연락 약속이 필요하다고 판단했습니다.", "complaint": "불만이나 하자 상담이라고 판단했습니다.",
    "order_lookup": "주문이나 배송 내용을 확인해야 한다고 판단했습니다.", "photo": "사진이나 파일만 왔다고 판단했습니다.",
    "asked_if_ai": "고객이 사람인지 AI인지 물었다고 판단했습니다.", "other": "AI가 답하기 어렵다고 판단했습니다.",
    meaning.REFUSED: "이 상담에는 답하지 않겠다고 했습니다.",
}
_FIELDS = frozenset({"mark", "answer", "fail_kind"})


def judge_passed(code: str) -> Optional[bool]:
    """초안 차례의 AI 판정 — 통과 참 · 실패 거짓. 넘김 · 거절 · 판정을 못 받은 코드는 ``None``."""
    if code in HANDOFF_CODES or code in UNJUDGED:
        return None
    return code in PASS_CODES


def _day_start(now: datetime.datetime) -> datetime.datetime:
    """오늘(KST) 0시 — UTC naive(채점 때 칸과 견준다)."""
    local = store.naive_utc(now).replace(tzinfo=datetime.timezone.utc).astimezone(KST)
    return store.naive_utc(datetime.datetime.combine(local.date(), datetime.time.min, tzinfo=KST))


# ── 남기기 · 비우기(시험 바퀴) ───────────────────────────────────────────
def _clean_draft(text: Any) -> str:
    """풀이 하나의 초안 → 가리고 검사하고 :data:`TRY_CHARS` 에서 자른 글(걸리면 빈 글)."""
    try:
        return require_masked(mask(str(text or "")))[:TRY_CHARS]
    except MaskLeak:
        return ""


def _try_entry(attempt: Sequence[Any]) -> dict[str, Any]:
    """둘째 풀이부터의 풀이 하나 → ``tries`` 한 칸 ``{code, votes, why, handoff_reason, draft}``(글은 가림 검사를 지난 것만)."""
    result, _ok, code = attempt[:3]
    votes, why = (attempt[3] if len(attempt) > 3 and attempt[3] else ("", ""))
    handed = result is not None and code in HANDOFF_CODES
    return {"code": str(code)[:32], "votes": str(votes)[:VOTES_CHARS], "why": meaning.clean_why(why),
            "handoff_reason": str(result.handoff_reason or "none")[:24] if handed else None,
            "draft": _clean_draft(result.draft) if result is not None and not handed else ""}


def record(session: Any, run_id: int, case: Any, result: Any, code: str, note: Optional[tuple[str, str]] = None,
           later: Sequence[Sequence[Any]] = ()) -> bool:
    """'지난 상담' 차례 하나를 남긴다(커밋은 부르는 쪽). 초안이 가림 검사에 걸리거나 같은 (시험, 차례) 줄이 이미 있으면 남기지 않는다.

    ``note`` 는 첫 풀이의 ``(표 목록 글, 까닭)`` — ``judge_votes`` · ``judge_why`` 에, ``later`` 는 둘째 풀이부터의 풀이들 —
    ``tries`` 에 남긴다(둘 다 없으면 칸은 비운다). 까닭 · 초안은 다시 한 번 가림 검사를 지나고 글자 상한으로 자른다.

    Returns:
        남겼으면 참.
    """
    if session.scalar(select(AiStaffEvalMark.id).where(AiStaffEvalMark.run_id == int(run_id),
                                                       AiStaffEvalMark.turn_id == case.turn_id)) is not None:
        logger.warning("[AI 시험] 채점 줄이 이미 있어 넘긴다 run=%s turn=%s", run_id, case.turn_id)
        return False
    handed = code in HANDOFF_CODES
    draft = ""
    if not handed:
        try:
            draft = require_masked(mask(result.draft))
        except MaskLeak as exc:
            logger.warning("[AI 시험] 초안 가림 검사 0 아님 — 채점 줄을 남기지 않음 run=%s turn=%s counts=%s",
                           run_id, case.turn_id, exc.counts)
            return False
    row = AiStaffEvalMark(run_id=int(run_id), turn_id=case.turn_id, brand=case.brand, draft=draft, judge_code=str(code)[:32],
                          handoff_reason=str(result.handoff_reason or "none")[:24] if handed else None)
    if note:
        row.judge_votes, row.judge_why = str(note[0])[:VOTES_CHARS], meaning.clean_why(note[1])
    if later:  # 비어 있으면 칸을 건드리지 않는다 — JSON 칸에 파이썬 None 을 넣으면 SQL NULL 이 아니라 JSON null 이 된다
        row.tries = [_try_entry(attempt) for attempt in later]
    session.add(row)
    return True


def blank_old(session: Any, now: datetime.datetime) -> int:
    """:data:`KEEP` 지난 줄의 초안 · 판정 까닭을 빈 글로, 둘째 풀이부터의 기록(``tries``)은 통째로 SQL NULL 로(커밋은 부르는 쪽).
    첫 풀이의 코드 · 표 목록은 남는다. ``tries`` 를 NULL 로 두므로 비운 줄은 다시 걸리지 않는다.

    Returns:
        비운 줄 수.
    """
    cutoff = store.naive_utc(now) - KEEP
    rows = list(session.scalars(select(AiStaffEvalMark).where(
        AiStaffEvalMark.created_at < cutoff,
        or_(AiStaffEvalMark.draft != "", AiStaffEvalMark.judge_why != "", AiStaffEvalMark.tries.isnot(None)))))
    blanked = 0
    for row in rows:
        if row.draft == "" and not row.judge_why and row.tries is None:
            continue
        row.draft, row.judge_why = "", (None if row.judge_why is None else "")
        if row.tries is not None:
            row.tries = null()  # 파이썬 None 은 JSON null 이라 `IS NOT NULL` 에 다시 걸린다 — SQL NULL 을 넣는다
        blanked += 1
    session.flush()
    return blanked


# ── 채점할 차례 · 채점 저장(ADMIN) ──────────────────────────────────────
def graded_today(session: Any, user_id: int, now: datetime.datetime) -> int:
    """이 사람이 오늘(KST) 채점한 수."""
    return int(session.scalar(select(func.count()).select_from(AiStaffEvalMark).where(
        AiStaffEvalMark.graded_by == int(user_id), AiStaffEvalMark.graded_at >= _day_start(now))) or 0)


def _group(code: str) -> int:
    """번갈아 고를 무리 — 0 AI 통과 · 1 AI 실패 · 2 넘김."""
    return 2 if code in HANDOFF_CODES else 0 if code in PASS_CODES else 1


def _mixed(rows: Sequence[Any]) -> list[Any]:
    """새 시험부터 읽은 후보를 무리마다 줄 세운 뒤 통과 · 실패 · 넘김 차례로 하나씩 번갈아 꺼낸다."""
    queues = [collections.deque(row for row in rows if _group(row.judge_code) == n) for n in range(3)]
    out: list[Any] = []
    while any(queues):
        out.extend(queue.popleft() for queue in queues if queue)
    return out


def _said(reason: Optional[str]) -> str:
    """넘김 차례의 화면 말 한 문장."""
    return "AI가 답하지 않고 직원에게 넘겼습니다. " + HANDOFF_SAID.get(reason or "none", HANDOFF_SAID["other"])


def _items(session: Any, picked: Sequence[Any], left: int) -> list[dict[str, Any]]:
    """고른 줄 → 화면 칸(번호 · 갈래 · 손님 글 · 직원 답 · 초안 또는 넘김 말 — 채점 코드 없음). 차례 줄이 없으면 뺀다."""
    ids = [row.id for row in picked]
    marks = {row.id: row for row in session.execute(select(
        AiStaffEvalMark.id, AiStaffEvalMark.draft, AiStaffEvalMark.handoff_reason).where(AiStaffEvalMark.id.in_(ids)))}
    turns = {row.id: row for row in session.execute(select(
        CsAgentTurn.id, CsAgentTurn.masked_question, CsAgentTurn.staff_reply_masked).where(
        CsAgentTurn.id.in_([row.turn_id for row in picked])))}
    out: list[dict[str, Any]] = []
    for row in picked:
        turn, mark = turns.get(row.turn_id), marks.get(row.id)
        if turn is None or mark is None or not (turn.masked_question or "").strip():
            continue
        item = {"id": row.id, "question": turn.masked_question, "staff_reply": turn.staff_reply_masked or ""}
        if row.judge_code in HANDOFF_CODES:
            item.update(kind="handoff", handoff=_said(mark.handoff_reason))
        elif mark.draft:
            item.update(kind="draft", draft=mark.draft)
        else:
            continue
        out.append(item)
        if len(out) >= left:
            break
    return out


def queue_view(session: Any, actor: Any, now: datetime.datetime) -> dict[str, Any]:
    """오늘 채점할 차례(ADMIN 만 — 모듈 설명). 읽기만 한다.

    Returns:
        ``{"items": [...], "graded_today", "left", "limit", "fail_kinds": [{"code", "label"}]}``.

    Raises:
        EvalError: ``EVAL_FORBIDDEN``(ADMIN 아님).
    """
    viewer = store._admin(actor)  # noqa: SLF001 — 평가 쓰기 길과 같은 ADMIN 확인
    done = graded_today(session, int(viewer.user_id), now)
    left = max(0, DAILY_LIMIT - done)
    items: list[dict[str, Any]] = []
    if left:
        cutoff = store.naive_utc(now) - KEEP
        pool = session.execute(
            select(AiStaffEvalMark.id, AiStaffEvalMark.run_id, AiStaffEvalMark.turn_id, AiStaffEvalMark.judge_code)
            .where(AiStaffEvalMark.owner_answer.is_(None), AiStaffEvalMark.created_at >= cutoff,
                   AiStaffEvalMark.judge_code.notin_(tuple(UNJUDGED)))
            .order_by(AiStaffEvalMark.run_id.desc(), AiStaffEvalMark.id.asc()).limit(POOL)).all()
        items = _items(session, _mixed(pool)[:left * 2 + 5], left)
    return {"items": items, "graded_today": done, "left": left, "limit": DAILY_LIMIT,
            "fail_kinds": [{"code": code, "label": FAIL_LABELS[code]} for code in FAIL_KINDS]}


def _parse(body: Any) -> tuple[int, str, Optional[str]]:
    """본문 ``{"mark", "answer", "fail_kind"?}`` → (번호, 답, 틀린 종류). 하나라도 틀리면 ``EVAL_MARK_SHAPE``(칸 이름)."""
    if not isinstance(body, Mapping):
        raise store.EvalError("EVAL_MARK_SHAPE", ("mark",))
    mark, answer, kind = body.get("mark"), body.get("answer"), body.get("fail_kind")
    problems = [str(name)[:20] for name in body if name not in _FIELDS]
    if not isinstance(mark, int) or isinstance(mark, bool) or mark <= 0:
        problems.append("mark")
    if not isinstance(answer, str) or answer not in ANSWERS:
        problems.append("answer")
    if (kind is not None and (not isinstance(kind, str) or kind not in FAIL_KINDS)) or ((answer == ANSWER_BAD) != (
            kind is not None)):
        problems.append("fail_kind")
    if problems:
        raise store.EvalError("EVAL_MARK_SHAPE", tuple(dict.fromkeys(problems)))
    return int(mark), str(answer), kind


def save_mark(session: Any, actor: Any, body: Any, now: datetime.datetime) -> dict[str, Any]:
    """채점 하나 저장(ADMIN 만 — 커밋은 부르는 쪽). ``{"graded_today", "left"}``(채점 코드는 돌려주지 않는다).

    Raises:
        EvalError: ``EVAL_FORBIDDEN`` · ``EVAL_MARK_SHAPE``(꼴 · 갈래에 안 맞는 답) · ``EVAL_MARK_GONE``(없음 · 이미 채점함 ·
            오래됨 · 판정을 못 받은 줄) · ``EVAL_MARK_LIMIT``(오늘 :data:`DAILY_LIMIT` 개를 다 함).
    """
    viewer = store._admin(actor)  # noqa: SLF001 — 평가 쓰기 길과 같은 ADMIN 확인
    mark_id, answer, kind = _parse(body)
    at, user_id = store.naive_utc(now), int(viewer.user_id)
    done = graded_today(session, user_id, now)
    if done >= DAILY_LIMIT:
        raise store.EvalError("EVAL_MARK_LIMIT")
    row = (session.query(AiStaffEvalMark).filter(AiStaffEvalMark.id == mark_id)
           .populate_existing().with_for_update().first())
    if (row is None or row.owner_answer is not None or row.created_at < at - KEEP or row.judge_code in UNJUDGED
            or (row.judge_code not in HANDOFF_CODES and not row.draft)):
        raise store.EvalError("EVAL_MARK_GONE")
    if answer not in (HANDOFF_ANSWERS if row.judge_code in HANDOFF_CODES else DRAFT_ANSWERS):
        raise store.EvalError("EVAL_MARK_SHAPE", ("answer",))
    row.owner_answer, row.fail_kind, row.graded_by, row.graded_at = answer, kind, user_id, at
    session.add(SecurityLog(user_id=user_id, action=AUDIT_MARK, target_type="ai_staff_eval_mark", target_id=row.id,
                            message=f"AI 시험 채점 #{row.id}", detail=normalize_security_detail(
                                {"run": row.run_id, "turn": row.turn_id, "answer": answer, "fail_kind": kind})))
    session.flush()
    return {"graded_today": done + 1, "left": max(0, DAILY_LIMIT - done - 1)}


# ── 견주기 재료(판 ⑪ 지난 상담 줄 글) ───────────────────────────────────
def graded_pairs(session: Any) -> tuple[list[tuple[bool, bool]], tuple[int, int]]:
    """채점한 줄 모두 → (초안 짝 (사람이 '보내도 돼요'라고 했는가, AI 통과인가) 목록, (넘김 채점 수, '늘 사람 몫' 분류와 같은 수))."""
    pairs: list[tuple[bool, bool]] = []
    handed = agreed = 0
    rows = session.execute(select(AiStaffEvalMark.judge_code, AiStaffEvalMark.owner_answer)
                           .where(AiStaffEvalMark.graded_at.isnot(None)))
    for code, answer in rows:
        if code in HANDOFF_CODES and answer in HANDOFF_ANSWERS:
            handed += 1
            agreed += int((answer == ANSWER_HANDOFF_RIGHT) == (code == meaning.RIGHT_HANDOFF))
        elif answer in DRAFT_ANSWERS and judge_passed(code) is not None:
            pairs.append((answer == ANSWER_OK, bool(judge_passed(code))))
    return pairs, (handed, agreed)


def observed(session: Any, run_id: int) -> tuple[int, int]:
    """한 시험의 (판정받은 초안 수, 그 가운데 AI 통과 수) — 바로잡을 '본 통과율'."""
    verdicts = [judge_passed(code) for (code,) in session.execute(
        select(AiStaffEvalMark.judge_code).where(AiStaffEvalMark.run_id == int(run_id)))]
    known = [verdict for verdict in verdicts if verdict is not None]
    return len(known), sum(known)
