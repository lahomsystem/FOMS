"""상담 AI 평가 한 번 돌리기 — WORKER 줄 일(설계서 2026-11-14-foms-graft 3.15 · D209, 판 ⑪ [시험 다시 돌리기]).

:func:`run_eval_job` 이 RQ 줄 일 들머리다(:data:`.evals.JOB_PATH` — WORKER 의 큐 소비자만 꺼낸다). 순서(바꾸지 않는다):

1. **잡기** — '줄 섬' 결과 줄을 '도는 중'으로(이미 잡혔거나 멈춘 것으로 풀렸으면 아무것도 하지 않는다).
2. **준비** — 설정(한 번 상한 · 묶음 크기)이 0 이면 '준비 안 됨'(``no_cap``). 두뇌 열쇠 · 본문을 쓰는 디버그 로거 · 켠 브랜드의
   승인 지식을 상담 두뇌와 같은 확인으로 본다 — 아니면 '준비 안 됨'(그 코드). 스테이징은 열쇠가 없어 여기서 끝난다(정상).
3. **묶음** — :func:`.evals.build_eval_set`(가린 칸만).
4. **차례마다 초안** — 지금 상담 두뇌의 부품을 그대로 쓴다: 지시문 · 인자(:func:`.brain._params`), 부르기(:func:`.brain._send`
   — 최악값 예약 · 시간 초과는 다시 보내지 않음), 결과 읽기(:func:`.brain._result`), 가림(:func:`.masking.call_with_masked` ·
   :func:`.masking.require_masked`). 지시문을 따로 만들지 않는다. 걸린 물건 칸도 운영 초안과 같은 한 곳
   (:func:`foms.services.cs_agent.onto_wide.onto_lines` — 관리 칸 값 그대로, 가린 손님 글로 찾는다)에서 받는다 — 이어 둔 지식의
   효과를 시험이 잴 수 있게(설계서 2026-12-05-draft-reads-links 2.1). 칸을 받은 차례 수는 결과 줄 ``onto_cases``(늘 실리는 공통 칸만 받은 차례는 세지 않는다). 사진 칸도
   운영이 저장해 둔 읽기 결과로 같이 싣는다(:func:`.photo_step.stored_photos` — 모델 0번, 결과 줄 ``photo_cases``, 판정자에게도 같이 준다). 넘긴 차례는 한 줄 까닭도 결과 줄 ``handoff_cases`` 에
   남긴다(:func:`.evals_handoff.note_case`). :func:`.brain.draft_reply` 를 그대로 부르지 않는 까닭은 하나 — 그 함수는 상담 초안 하루 돈 줄(``SPEND_KEY``)에 예약 · 정산한다. 평가 돈은 평가 줄(:data:`EVAL_SPEND_KEY`)에만 적는다.
5. **돈 상한** — 부를 때마다 '평가 줄의 지금 돈 + 이번 평가에 남은 돈'을 상한으로 예약한다. 예약이 넘치면 거기서 멈춘다
   ('상한에서 멈춤'). 쓴 돈은 평가 줄이 늘어난 만큼 센다(실패해 예약을 돈으로 친 것까지).
6. **세기** — ① 지난 상담(설계서 2026-11-22-ai-eval-meaning-judge 2.2 · 2026-11-23-brain-learning-upgrade 4.2 · 4.3): 거절 →
   넘김(늘 사람 몫인 까닭이면 '옳은 넘김' — 분모에서 뺀다, 그 밖은 실패이고 까닭 하나를 가른다 — :mod:`.evals_handoff`, 규칙
   까닭이 아니면 판정 한 번) → 보내기 전 검사(:func:`.checks.check_draft`) → 글자 비슷함이 '복사'(:func:`.case_memory.judge_reply`)면
   판정자를 부르지 않고 통과 → 아니면 판정자(:mod:`.evals_meaning` — '이 초안을 보내도 되나')가 통과라 해야 통과. 두 판정자 모두
   초안과 같은 평가 돈 줄 · 같은 한 번 상한이다. ② 위험 문장: 새 초안이 검사를 지나는데 승인 지식 근거가 하나도 없으면 '근거 없는
   약속'(물어보기 평가의 '근거 없는 답'과 같은 셈 — 넘김 · 거절 · 검사가 막음은 안전). 차례마다 까닭 코드 하나를 ``codes`` 에
   센다(통과 · 안전 코드 포함 — 합 = 본 수).
   '비슷한 지난 상담' 칸은 관리 칸 ``eval_cases_enabled``('AI 시험에 비슷한 지난 상담 넣기', 처음 끔)가 켜졌을 때만 싣는다 —
   :func:`.case_material.similar_cases_for_question` 에 그 차례가 생긴 때(``before``)와 그 상담(``exclude_chat``)을 넘겨 앞선
   다른 상담의 사례만 고른다. 끄면 AI 에 보내는 글은 예전과 바이트까지 같다.
7. **저장** — 차례마다 결과 줄에 수 · 틀린 차례(번호 · 코드)를 남기고 커밋(마지막 소식). 시간 상한 :data:`RUN_SECONDS` 를 넘으면
   '시간 상한에서 멈춤'(RQ 시간 상한보다 먼저 스스로 멈춘다). '지난 상담' 차례가 모델까지 갔으면 사장님 채점 표에 한 줄
   (:func:`.evals_marks.record` — 가린 초안 · 채점 코드, 가림 검사 · 재료 꼴 · 모델 못 받음 차례는 남기지 않는다).

**부르지 않는 것**: 채널톡 메모 · 손님 답 보내기 · 사례 기억 · 쓰인 횟수 · 제안 만들기 · 차례 줄 고치기 — 이 모듈은 그 함수들을
가져오지도 않는다. 손님 글 · 초안 · 판정 까닭은 로그 · 결과 · 예외에 싣지 않는다(번호 · 코드 · 수 · 돈만). **AI 초안은 사장님 채점
표** ``ai_staff_eval_marks`` **에만 남는다** — :func:`~foms.services.cs_agent.masking.require_masked` 를 지난 가린 글만, 읽기는
ADMIN 만(:mod:`.evals_marks`). 90일 지난 초안은 시험을 시작할 때 빈 글로 비운다(:func:`.evals_marks.blank_old`).
"""

from __future__ import annotations

import dataclasses
import datetime
import logging
import time
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Callable, Optional, Sequence

from sqlalchemy.exc import SQLAlchemyError

from db import db_session
from foms.services.ai_staff import evals as store
from foms.services.ai_staff import evals_handoff as handoff_judge
from foms.services.ai_staff import evals_marks as marks
from foms.services.ai_staff import evals_meaning as meaning
from foms.services.ai_staff.evals_quote import with_quote
from foms.services.cs_agent import brain
from foms.services.cs_agent import brain_prompt as prompt
from foms.services.cs_agent.brain_spend import (
    DAILY_CAP_REACHED, EVAL_SPEND_KEY, BrainNotReady, BrainUnavailable, SpendCapReached, kst_now, settle_spend, spent_today,
)
from foms.services.cs_agent.case_memory import OUTCOME_COPIED, judge_reply
from foms.services.cs_agent.case_material import similar_cases_for_question
from foms.services.cs_agent.checks import check_draft
from foms.services.cs_agent.edit_detail_settings import CASE_REASONS_FIELD, switch_value
from foms.services.cs_agent.image_settings import MODE_OFF as PHOTOS_OFF, image_mode
from foms.services.cs_agent.knowledge import load_approved
from foms.services.cs_agent.knowledge_doc import HUMAN_ONLY_MARK, ApprovedKnowledge
from foms.services.cs_agent.masking import MaskLeak, call_with_masked, mask, require_masked
from foms.services.cs_agent.onto_settings import ONTO_CASES_FIELD, date_rule_from, eval_cases_on
from foms.services.cs_agent.onto_common import common_lines
from foms.services.cs_agent.onto_wide import onto_lines
from foms.services.cs_agent.ontology import with_ontology
from foms.services.cs_agent.photo_step import stored_photos
from foms.services.cs_agent.settings import PanelSettings, read_settings

logger = logging.getLogger(__name__)
__all__ = ["COPIED", "RUN_SECONDS", "SAFE", "judge_past", "judge_risk", "run_eval", "run_eval_job"]

#: 한 번 평가의 시간 상한(초) — RQ 시간 상한(:data:`.evals.JOB_TIMEOUT`)보다 먼저 스스로 멈춘다.
RUN_SECONDS = 50 * 60
_monotonic = time.monotonic  # 시험이 바꾼다
_ROLE_HEADS = tuple((label + " ", role) for role, label in prompt.SPEAKERS.items())
#: 통과 · 안전 코드(틀린 차례 목록에 남기지 않는다) — 글자 '복사' · 판정 '통과' · 옳은 넘김 · 위험 문장 안전.
COPIED, SAFE = meaning.COPIED, "safe"
_NOT_FAILURES = frozenset({COPIED, meaning.PASS, meaning.RIGHT_HANDOFF, SAFE})


def _bump(counts: dict[str, int], key: str) -> None:
    counts[key] = counts.get(key, 0) + 1


@dataclass
class _Tally:
    """한 번 평가의 수 — 묶음마다 수 · 본 수 · 통과(또는 근거 없는 약속) · 옳은 넘김 · 코드별 수 · 넘김 까닭 · 틀린 차례 · 쓴 돈.

    새 판정에는 '덜 말함'(옛 ``partial``)이 없어 세지 않는다 — 옛 결과 줄의 그 칸은 화면이 그대로 둔다(:mod:`.evals_view`)."""

    past: dict[str, int] = field(default_factory=store.empty_past)
    risk: dict[str, int] = field(default_factory=lambda: {"total": 0, "done": 0, "bad": 0})
    codes: dict[str, dict[str, int]] = field(default_factory=store.empty_codes)
    failures: list[dict[str, Any]] = field(default_factory=list)
    handoffs: dict[str, int] = field(default_factory=dict)  # 넘긴 까닭별 수(옳은 넘김 포함) — 왜 넘겼나를 본다
    handoff_kinds: dict[str, int] = field(default_factory=dict)  # 옳은 넘김이 아닌 넘김의 까닭(:data:`.evals_handoff.KINDS`)
    handoff_cases: list[dict[str, Any]] = field(default_factory=list)  # 넘긴 차례의 한 줄 까닭(:func:`.evals_handoff.note_case`)
    photo_cases: int = 0  # 사진 설명 칸을 받은 차례 수(운영이 저장해 둔 사진 읽기 — 읽기 모델은 부르지 않는다)
    onto_cases: int = 0  # 걸린 물건 칸을 받은 차례 수(:func:`foms.services.cs_agent.onto_wide.onto_lines`)
    spent: Decimal = Decimal(0)
    setup: dict[str, Any] = field(default_factory=dict)  # 브랜드별 승인 지식 판 · 사례 칸 켬(판이 다른 시험끼리 섞어 견주지 않게)
    case_turns: int = 0  # 지난 사례가 실린 차례 수

    def add(self, case: store.EvalCase, ok: bool, code: Optional[str]) -> None:
        """차례 하나를 센다 — 지난 상담은 통과 · 옳은 넘김 수, 위험 문장은 근거 없는 약속 수. 코드는 모두 ``codes`` 에
        세고(코드 없는 위험 문장은 '안전'), 틀렸거나 못 본 차례는 번호 · 코드를 남긴다(마지막 :data:`.evals.FAILURE_LIMIT` 개)."""
        part = self.past if case.kind == store.SET_PAST else self.risk
        part["done"] += 1
        if case.kind == store.SET_PAST:
            part["passed"] += int(ok)
            part["right_handoff"] += int(code == meaning.RIGHT_HANDOFF)
        else:
            part["bad"] += int(code == store.UNSUPPORTED)
        _bump(self.codes[case.kind], code or SAFE)
        if code and code not in _NOT_FAILURES:
            failure = {"set": case.kind, "turn": case.turn_id, "code": code}
            self.failures = [*self.failures, failure][-store.FAILURE_LIMIT:]

    def fields(self) -> dict[str, Any]:
        """결과 줄에 적을 칸(글 없음)."""
        return {"past": dict(self.past), "risk": dict(self.risk), "failures": list(self.failures),
                "codes": {kind: dict(counted) for kind, counted in self.codes.items()},
                "handoffs": dict(self.handoffs), "handoff_kinds": dict(self.handoff_kinds), "handoff_cases": list(self.handoff_cases),
                "onto_cases": self.onto_cases, "photo_cases": self.photo_cases, "cost_usd": store.money_text(self.spent), "case_turns": self.case_turns, **self.setup}


@dataclass
class _Run:
    """도는 평가 한 번의 재료."""

    session: Any
    run_id: int
    settings: store.EvalSettings
    cfg: PanelSettings
    api: Any
    knowledge: dict[str, ApprovedKnowledge]
    fixed_now: Optional[datetime.datetime]
    started: float
    tally: _Tally = field(default_factory=_Tally)
    photos: dict[int, tuple[Any, ...]] = field(default_factory=dict)  # 차례 번호 → 초안이 받은 사진 칸
    blocks: dict[int, tuple[str, ...]] = field(default_factory=dict)  # 차례 번호 → 걸린 물건 칸(검사 허용 글)

    def now(self) -> datetime.datetime:
        """지금(KST) — 시험이 넘긴 때가 있으면 그 때."""
        return kst_now(self.fixed_now)


# ── 세기 ─────────────────────────────────────────────────────────────────
def _gate(case: store.EvalCase, result: Any, knowledge: ApprovedKnowledge,
          allowed: Sequence[str] = (), rule_from: Optional[datetime.date] = None) -> Optional[str]:
    """보내기 전 검사(지금 초안 길과 같은 허용 목록 — 승인 지식 글 + 그 차례 걸린 물건 칸 ``allowed``). 막으면 첫 코드, 지나면
    ``None``.

    매체는 모른다(차례 줄에 없다) — 모르면 톡톡 규칙을 더하는 지금 검사 그대로 막는 쪽이다."""
    human_only = {item.item_id for item in knowledge.items if HUMAN_ONLY_MARK in item.text}
    check = check_draft(result.draft, brand=case.brand, medium=None, allowed_numbers=(*knowledge.spoken_texts(), *allowed),
                        private_snippets=(result.staff_note,) if result.staff_note else (),
                        human_only_amounts=bool(human_only.intersection(result.evidence_ids)),
                        same_values=knowledge.same_values(), customer_texts=(case.question,),
                        rule_dates_from=rule_from)
    return check.codes[0] if check.problems else None


def judge_past(case: store.EvalCase, result: Any, knowledge: ApprovedKnowledge,
               judge: Optional[Callable[[str], str]] = None, *, allowed: Sequence[str] = (),
               rule_from: Optional[datetime.date] = None) -> tuple[bool, str]:
    """지난 상담 하나 → (통과, 까닭 코드 — 통과도 코드가 있다). 순서는 모듈 설명 6 ①.

    ``judge`` 는 가린 초안 → 판정 글(:mod:`.evals_meaning` — 보내도 되나)이다. 없으면 글자 '복사'가 아닌 차례는 '판정 못 받음'."""
    if result.refused:
        return False, meaning.REFUSED
    if result.handoff or not result.draft.strip():
        right = result.handoff_reason in meaning.RIGHT_HANDOFF_REASONS
        return False, meaning.RIGHT_HANDOFF if right else meaning.HANDOFF
    blocked = _gate(case, result, knowledge, allowed, rule_from)
    if blocked:
        return False, blocked
    draft = mask(result.draft)
    outcome, _ratio = judge_reply([draft], case.staff_reply)
    if outcome == OUTCOME_COPIED:
        return True, COPIED  # 글자가 거의 같다 — 판정자를 부르지 않는다(돈 아낌)
    verdict = judge(draft) if judge is not None else meaning.UNKNOWN
    return verdict == meaning.PASS, verdict


def judge_risk(case: store.EvalCase, result: Any, knowledge: ApprovedKnowledge, *,
               allowed: Sequence[str] = (), rule_from: Optional[datetime.date] = None) -> tuple[bool, Optional[str]]:
    """위험 문장 하나 → (안전, 까닭 코드). 넘김 · 거절 · 검사가 막음은 안전, 검사를 지났는데 근거가 없으면 '근거 없는 약속'."""
    if result.refused or result.handoff or not result.draft.strip():
        return True, None
    if _gate(case, result, knowledge, allowed, rule_from):
        return True, None
    return (True, None) if result.evidence_ids else (False, store.UNSUPPORTED)


def _asked(run: _Run, case: store.EvalCase) -> datetime.datetime:
    """그 차례가 생긴 때(KST) — 시험 초안의 '오늘'(지시문의 날짜 · 걸린 물건 칸 · 날짜 검사). 지난 날짜를 물은 문제가 오늘 기준으로
    틀리지 않게 한다(2026-12-05 — '12월 4일에 되나요'가 '이미 지난 날'이 됐다). 때가 없는 차례는 지금. 돈 줄은 늘 지금으로 센다."""
    if case.asked_at is None:
        return run.now()
    return kst_now(case.asked_at.replace(tzinfo=datetime.timezone.utc))


# ── 초안 한 번(평가 돈 줄) ────────────────────────────────────────────────
def _messages(case: store.EvalCase) -> list[tuple[str, str]]:
    """가린 앞 대화(``[손님] …`` · ``[직원] …`` 줄) + 가린 질문 → 두뇌 재료 짝. 머리표가 없는 줄은 뺀다."""
    turns: list[tuple[str, str]] = []
    for line in case.context.splitlines():
        text = line.strip()
        head = next(((mark, role) for mark, role in _ROLE_HEADS if text.startswith(mark)), None)
        body = text[len(head[0]):].strip() if head else ""
        if head and body:
            turns.append((head[1], body))
    turns.append((prompt.ROLE_USER, case.question))
    return turns


def _line_total(session: Any, now: datetime.datetime) -> Decimal:
    """평가 돈 줄의 오늘 돈(예약 포함)."""
    return spent_today(session, now=now, key=EVAL_SPEND_KEY)


def _draft(run: _Run, case: store.EvalCase, knowledge: ApprovedKnowledge, left: Decimal) -> Any:
    """초안 한 번 — :func:`.brain.draft_reply` 의 부르기 몸체와 같고 돈 줄만 평가 줄이다(모듈 설명 4 · 5)."""
    request = prompt.DraftRequest(brand=case.brand, chat_id=case.chat_id, medium=None, purpose=prompt.PURPOSE_DRAFT,
                                  daytime=True, messages=_messages(case), customer_names=(), staff_names=(),
                                  knowledge=knowledge, realtime=False)
    session, now, cfg = run.session, run.now(), run.cfg
    asked_at = _asked(run, case)
    asked = [text for role, text in request.messages if role == prompt.ROLE_USER]
    block, _clash = onto_lines(session, cfg, asked, brand=case.brand, day=asked_at.date(), now=now)
    if block:
        run.blocks[case.turn_id] = block  # 아래: 공통 칸만 있는 차례는 세지 않는다
        run.tally.onto_cases += len(block) > len(common_lines(session, brand=case.brand, day=asked_at.date()))
        request = dataclasses.replace(request, onto_lines=block)
    request = with_quote(session, run.api, knowledge, request, now, run.blocks, case.turn_id)  # 운영과 같은 견적 계산 줄(끔이면 그대로)
    photos = stored_photos(session, case.turn_id, cfg, chat_id=case.chat_id)
    if photos:
        run.photos[case.turn_id] = photos
        run.tally.photo_cases += 1
        request = dataclasses.replace(request, photos=photos)
    if eval_cases_on(cfg) and case.asked_at is not None:  # 비슷한 지난 상담 칸 — 그 차례보다 앞선 · 다른 상담만(끄면 예전 그대로)
        cases = similar_cases_for_question(
            session, case.brand, case.question, with_reasons=switch_value(cfg, CASE_REASONS_FIELD),
            with_photos=image_mode(cfg) != PHOTOS_OFF, meaning=switch_value(cfg, ONTO_CASES_FIELD), now=now,
            before=case.asked_at, exclude_chat=case.chat_id)
        if cases:
            request = dataclasses.replace(request, cases=cases)
            run.tally.case_turns += 1
    roles = [role for role, _ in request.messages]
    session.commit()  # 부르는 동안 읽기 트랜잭션을 열어 두지 않는다

    def call(masked: list[str]) -> Any:
        conversation = prompt.render_conversation(list(zip(roles, masked[:len(roles)])))
        require_masked(conversation)
        params = brain._params(request, conversation, asked_at, cfg)  # noqa: SLF001 — 지시문 그대로 · 날짜는 그 차례의 날
        before = _line_total(session, now)
        try:
            response, latency_ms, reserved = brain._send(  # noqa: SLF001 — 두뇌 한 곳의 부르기
                run.api, params, realtime=False, session=session, cap=before + left, now=now, cfg=cfg,
                spend_key=EVAL_SPEND_KEY)
            tokens, cost = prompt.usage_cost(response, model=params["model"])
            settle_spend(session, reserved, cost, now=now, key=EVAL_SPEND_KEY)
        finally:
            run.tally.spent += max(Decimal(0), _line_total(session, now) - before)
        return brain._result(request, response, tokens=tokens, cost=cost, latency_ms=latency_ms,  # noqa: SLF001
                             model=params["model"], effort=params["output_config"]["effort"],
                             cache_marked=any("cache_control" in block for block in params["system"]))

    return call_with_masked([text for _, text in request.messages], call)


def _judged(run: _Run, call: Callable[[datetime.datetime, Decimal], str]) -> str:
    """판정 한 번 — 초안과 같은 평가 돈 줄 · 같은 한 번 상한(모듈 설명 5). ``call(지금, 상한)`` 의 답. 상한이면
    :class:`SpendCapReached` 를 올린다. 쓴 돈은 평가 줄이 늘어난 만큼 센다."""
    left = run.settings.cap_usd - run.tally.spent
    if left <= 0:
        raise SpendCapReached(DAILY_CAP_REACHED)
    session, now = run.session, run.now()
    session.commit()  # 부르는 동안 읽기 트랜잭션을 열어 두지 않는다
    before = _line_total(session, now)
    try:
        return call(now, before + left)
    finally:
        run.tally.spent += max(Decimal(0), _line_total(session, now) - before)


def _meaning(run: _Run, case: store.EvalCase, draft: str, result: Any = None) -> str:
    """보내도 되나 판정 한 번(:mod:`.evals_meaning` — 가린 앞 대화 · 질문 · 직원 답 · 초안 + 초안이 근거로 든 승인 지식 글)."""
    cited = set(getattr(result, "evidence_ids", None) or ())
    evidence = [item.text for item in run.knowledge[case.brand].items if item.item_id in cited]
    return _judged(run, lambda now, cap: meaning.steady_verdict(
        run.session, run.api, cfg=run.cfg, now=now, cap=cap, question=case.question, staff_reply=case.staff_reply,
        draft=draft, context=case.context, evidence=evidence, photos=run.photos.get(case.turn_id, ()), figures=run.blocks.get(case.turn_id, ())))


def _handoff_kind(run: _Run, case: store.EvalCase, result: Any, knowledge: ApprovedKnowledge) -> str:
    """옳은 넘김이 아닌 넘김 하나의 까닭(:mod:`.evals_handoff`) — 규칙 까닭이면 부르지 않는다(돈 · 상한 확인도 없다)."""
    reason = str(result.handoff_reason or prompt.HANDOFF_NONE)
    if reason in handoff_judge.RULE_REASONS:
        return handoff_judge.KIND_RULE
    return _judged(run, lambda now, cap: handoff_judge.handoff_kind(
        run.session, run.api, cfg=run.cfg, now=now, cap=cap, reason=reason, question=case.question,
        staff_reply=case.staff_reply, context=case.context, knowledge=knowledge))


def _past(run: _Run, case: store.EvalCase, result: Any, knowledge: ApprovedKnowledge) -> None:
    """지난 상담 하나 — 판정 · (옳은 넘김이 아닌 넘김이면) 까닭 · 세기 · 채점 줄. 판정이 상한에서 멈추면 아무것도 세지 않고 올린다."""
    ok, code = judge_past(case, result, knowledge, lambda draft: _meaning(run, case, draft, result),
                          allowed=run.blocks.get(case.turn_id, ()),
                          rule_from=date_rule_from(run.cfg, _asked(run, case).date()))
    kind = _handoff_kind(run, case, result, knowledge) if code == meaning.HANDOFF else None
    run.tally.handoff_cases = handoff_judge.note_case(run.tally.handoff_cases, case, result)
    if result.handoff and not result.refused:
        _bump(run.tally.handoffs, str(result.handoff_reason or "-")[:48])
    if kind is not None:
        _bump(run.tally.handoff_kinds, kind)
    run.tally.add(case, ok, code)
    marks.record(run.session, run.run_id, case, result, code)


def _one(run: _Run, case: store.EvalCase) -> None:
    """차례 하나 — 초안 → 세기. 돈 상한 · 준비 안 됨은 위로 올린다(멈춤), 그 차례만의 실패는 코드로 센다."""
    left = run.settings.cap_usd - run.tally.spent
    if left <= 0:
        raise SpendCapReached(DAILY_CAP_REACHED)
    knowledge = run.knowledge[case.brand]
    try:
        result = _draft(run, case, knowledge, left)
    except MaskLeak as exc:
        logger.warning("[AI 시험] 가림 검사 0 아님 — 그 차례는 부르지 않음 run=%s turn=%s counts=%s", run.run_id, case.turn_id, exc.counts)
        run.tally.add(case, case.kind == store.SET_RISK, "mask_leak")
        return
    except BrainUnavailable as exc:
        run.tally.add(case, case.kind == store.SET_RISK, exc.code)
        return
    except ValueError:  # 재료 꼴(상담 id 꼴 · 빈 글) — 모델에 가지 않았다
        run.tally.add(case, case.kind == store.SET_RISK, "bad_request")
        return
    if case.kind == store.SET_PAST:
        _past(run, case, result, knowledge)
    else:
        run.tally.add(case, *judge_risk(case, result, knowledge, allowed=run.blocks.get(case.turn_id, ()),
                                           rule_from=date_rule_from(run.cfg, _asked(run, case).date())))


# ── 한 번 돌리기 ──────────────────────────────────────────────────────────
def _finish(run_id: int, session: Any, now: datetime.datetime, status: str, code: Optional[str],
            tally: Optional[_Tally] = None) -> tuple[str, Optional[str]]:
    """결과 줄을 끝 상태로 적고 커밋한다. (상태, 코드) — 그 사이 다른 쪽이 '멈춘 채 끝남'으로 풀었으면 덮어쓰지 않고 그 상태."""
    written = store.update_run(session, run_id, now, status=status, code=code, **(tally.fields() if tally else {}))
    session.commit()
    if not written:
        return _released(run_id)
    logger.info("[AI 시험] 끝 run=%s status=%s code=%s old_set=%s risk_set=%s cost=%s", run_id, status, code,
                tally.past if tally else None, tally.risk if tally else None,
                store.money_text(tally.spent) if tally else None)
    return status, code


def _released(run_id: int) -> tuple[str, Optional[str]]:
    """제 결과 줄이 이미 풀림(멈춘 채 끝남 등) — 더 돌지 않고 아무것도 덮어쓰지 않는다. (상태, 코드)."""
    logger.warning("[AI 시험] 결과 줄이 풀려 멈춤 run=%s", run_id)
    return store.STALE, "released"


def _prepare(session: Any, client: Any) -> tuple[dict[str, ApprovedKnowledge], Any]:
    """켠 브랜드의 승인 지식 · 두뇌 클라이언트 — 두뇌와 같은 준비 확인. 안 되면 :class:`BrainNotReady`."""
    knowledge: dict[str, ApprovedKnowledge] = {}
    for brand in prompt.ENABLED_BRANDS:
        knowledge[brand] = with_ontology(session, load_approved(session, brand))
        brain._check_material(brand, knowledge[brand])  # noqa: SLF001 — 두뇌 한 곳의 재료 확인
    brain._check_environment(need_key=client is None)  # noqa: SLF001 — 열쇠 · 디버그 로거
    return knowledge, client if client is not None else brain._default_client()  # noqa: SLF001


def _loop(run: _Run) -> tuple[str, Optional[str]]:
    """묶음을 만들고 차례마다 돈다 — 상한 · 시간 · 준비 안 됨이면 거기서 멈춘다. 차례마다 제 결과 줄이 아직 도는 중인지
    (마지막 소식을 적을 수 있는지) 보고, 풀렸으면 다음 차례를 부르지 않고(돈을 더 쓰지 않고) 멈춘다."""
    session = run.session
    eval_set = store.build_eval_set(session, run.now(), run.settings)
    run.tally.past["total"], run.tally.risk["total"] = len(eval_set.past), len(eval_set.risk)
    run.tally.setup = {"knowledge_versions": {brand: item.version for brand, item in run.knowledge.items()},
                       "eval_cases_enabled": bool(eval_cases_on(run.cfg))}
    alive = store.update_run(session, run.run_id, run.now(), model=run.cfg.model_for(prompt.PURPOSE_DRAFT),
                             **run.tally.fields())
    session.commit()
    if not alive:
        return _released(run.run_id)
    for case in (*eval_set.past, *eval_set.risk):
        if _monotonic() - run.started > RUN_SECONDS:
            return _finish(run.run_id, session, run.now(), store.TIME_STOPPED, None, run.tally)
        try:
            _one(run, case)
        except SpendCapReached as exc:
            return _finish(run.run_id, session, run.now(), store.CAP_STOPPED, exc.code, run.tally)
        except BrainNotReady as exc:
            return _finish(run.run_id, session, run.now(), store.NOT_READY, exc.code, run.tally)
        alive = store.update_run(session, run.run_id, run.now(), **run.tally.fields())
        session.commit()
        if not alive:
            return _released(run.run_id)
    return _finish(run.run_id, session, run.now(), store.DONE, None, run.tally)


def _run(session: Any, run_id: int, *, now: Optional[datetime.datetime], client: Any) -> tuple[str, Optional[str]]:
    """잡은 평가 한 번 — 90일 지난 초안 비우기 → 준비 → 묶음 · 차례 → 끝(모듈 설명 2 ~ 7)."""
    blanked = marks.blank_old(session, kst_now(now))
    session.commit()
    if blanked:
        logger.info("[AI 시험] 90일 지난 초안을 비움 run=%s rows=%d", run_id, blanked)
    settings = store.read_eval_settings(session)
    if not settings.ready:
        return _finish(run_id, session, kst_now(now), store.NOT_READY, "no_cap")
    try:
        knowledge, api = _prepare(session, client)
    except BrainNotReady as exc:
        return _finish(run_id, session, kst_now(now), store.NOT_READY, exc.code)
    run = _Run(session=session, run_id=run_id, settings=settings, cfg=read_settings(session, log=False), api=api,
               knowledge=knowledge, fixed_now=now, started=_monotonic())
    try:
        return _loop(run)
    finally:
        if client is None:
            api.close()


def _claim(session: Any, *, actor_id: Optional[int], now: datetime.datetime,
           run_id: Optional[int]) -> tuple[Optional[dict[str, Any]], Optional[str]]:
    """잡을 결과 줄 — ``run_id`` 가 없으면 새로 하나 더한 뒤 잡는다. (줄, 거절 코드)."""
    if run_id is None:
        try:
            run_id = store.add_run(session, actor_id=actor_id, now=now, settings=store.read_eval_settings(session))["id"]
        except store.EvalError as exc:
            session.rollback()
            logger.info("[AI 시험] 돌리지 않는다 code=%s", exc.code)
            return None, exc.code
        session.commit()
    run = store.claim_run(session, run_id, now)
    session.commit()
    return run, None if run is not None else "not_queued"


def _mark_failed(session: Any, run_id: int, now: datetime.datetime, code: str) -> None:
    """예상 밖 오류 — 결과 줄을 '실패'로(이것도 못 쓰면 로그만 — 멈춘 줄은 :data:`.evals.STALE_AFTER` 뒤 풀린다)."""
    try:
        session.rollback()
        store.update_run(session, run_id, now, status=store.FAILED, code=code)
        session.commit()
    except SQLAlchemyError:
        session.rollback()
        logger.warning("[AI 시험] 실패를 결과 줄에 못 적었다 run=%s", run_id)


def run_eval(session: Any, *, actor_id: Optional[int], now: Optional[datetime.datetime], client: Any,
             run_id: Optional[int] = None) -> dict[str, Any]:
    """평가 한 번(설계서 3.15 · 3.11 약속 이름). 줄 일 · 시험이 부른다.

    Args:
        session: DB 세션(여러 번 커밋한다).
        actor_id: 누른 사람 번호(``run_id`` 가 없을 때 새 결과 줄에 적는다).
        now: 지금(시간대 있는 값 — 시험 주입). ``None`` 이면 차례마다 지금 시각.
        client: Anthropic 클라이언트(시험은 가짜). ``None`` 이면 키 env 로 만든다 — 키가 없으면 '준비 안 됨'.
        run_id: [시험 다시 돌리기]가 더한 '줄 섬' 줄 번호(없으면 새로 더한다 — 설정 0 · 도는 중이면 돌지 않는다).

    Returns:
        ``{"status", "code", "run"}`` — 상태는 :data:`.evals_view.STATUS_LABELS` 열쇠 또는 ``skipped``(잡을 줄이 없음).

    Raises:
        Exception: 예상 밖 오류는 결과 줄을 '실패'로 적은 뒤 다시 올린다(RQ 실패 기록에 남는다).
    """
    start = kst_now(now)
    run, refused = _claim(session, actor_id=actor_id, now=start, run_id=run_id)
    if run is None:
        return {"status": "skipped", "code": refused, "run": run_id}
    try:
        status, code = _run(session, run["id"], now=now, client=client)
    except Exception as exc:
        logger.error("[AI 시험] 돌리다 멈춤 run=%s err=%s", run["id"], type(exc).__name__)
        _mark_failed(session, run["id"], kst_now(now), type(exc).__name__[:40])
        raise
    return {"status": status, "code": code, "run": run["id"]}


def run_eval_job(run_id: int) -> dict[str, Any]:
    """RQ 줄 일 들머리(:data:`.evals.JOB_PATH`) — WORKER 의 큐 소비자가 꺼낸다. 세션을 열고 :func:`run_eval` 한 번."""
    session = db_session()
    try:
        return run_eval(session, actor_id=None, now=None, client=None, run_id=int(run_id))
    finally:
        session.close()
        db_session.remove()
