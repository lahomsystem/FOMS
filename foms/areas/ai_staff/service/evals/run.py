"""AI 시험을 한 번 돌린다. 문제마다 초안을 받아 판정하고, 돈과 시간 상한 안에서 결과 줄에 센다."""

from __future__ import annotations

import dataclasses
import datetime
import logging
import time
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Callable, Optional, Sequence

from sqlalchemy.exc import SQLAlchemyError

from foms.areas.assistant.service.ai.brand import ai_brands
from foms.areas.ai_staff.service.evals.quote import with_quote
from foms.areas.ai_staff.service.evals.repeat import COPIED, SAFE
from foms.areas.assistant.service.ai.spend import (
    BrainNotReady,
    BrainUnavailable,
    DAILY_CAP_REACHED,
    EVAL_SPEND_KEY,
    SpendCapReached,
    kst_now,
    settle_spend,
    spent_today,
)
from foms.areas.assistant.service.case.material import similar_cases_for_question
from foms.areas.assistant.service.case.memory import OUTCOME_COPIED, judge_reply
from foms.areas.assistant.service.checks.draft import check_draft
from foms.areas.assistant.service.edit.detail_settings import CASE_REASONS_FIELD, switch_value
from foms.areas.assistant.service.image.settings import MODE_OFF as PHOTOS_OFF, image_mode
from foms.areas.assistant.service.knowledge import load_approved
from foms.areas.assistant.service.knowledge_doc import ApprovedKnowledge, HUMAN_ONLY_MARK
from foms.areas.assistant.service.masking.mask import MaskLeak, call_with_masked, mask, require_masked
from foms.areas.assistant.service.onto.common import common_lines
from foms.areas.assistant.service.onto.graph import with_ontology
from foms.areas.assistant.service.onto.settings import (
    ONTO_CASES_FIELD,
    date_rule_from,
    eval_cases_on,
    with_general_rule,
)
from foms.areas.assistant.service.onto.wide import onto_lines
from foms.areas.assistant.service.photo.step import stored_photos
from foms.areas.assistant.service.settings import PanelSettings, read_settings
from foms.core.db import db_session
from foms.areas.ai_staff.service.evals import (
    added,
    base as store,
    context as live_ctx,
    handoff as handoff_judge,
    marks,
    meaning,
    repeat,
    resume,
)
from foms.areas.assistant.service.ai import call as brain, prompt

logger = logging.getLogger("foms.services.ai_staff.evals_run")
__all__ = ["COPIED", "RUN_SECONDS", "SAFE", "judge_past", "judge_risk", "run_eval", "run_eval_job"]

#: 한 번 평가의 시간 상한(초) — RQ 시간 상한(:data:`.evals.JOB_TIMEOUT`)보다 먼저 스스로 멈춘다.
RUN_SECONDS = 50 * 60
_monotonic = time.monotonic  # 시험이 바꾼다
_ROLE_HEADS = tuple((label + " ", role) for role, label in prompt.SPEAKERS.items())
_Tally, _bump = repeat.Tally, repeat.bump  # 세는 몸체는 :mod:`evals.repeat`(500줄 상한)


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
    note: Optional[tuple[str, str]] = None  # 방금 푼 풀이의 판정 메모(표 목록 글 · 까닭 — 채점 표 줄에만 남는다)
    row: dict[str, Any] = field(default_factory=dict)  # 잡은 결과 줄(이어 풀 때 :mod:`evals.resume` 이 읽는다)
    reader: Any = None  # 채널톡 읽기 도구 — 앞 대화 다시 읽기를 켰을 때 처음 필요할 때 만든다(:mod:`evals.context`)
    attempt: int = 0  # 이어 푼 횟수 — 결과 줄을 고칠 때마다 넘겨, 옛 컨테이너가 새로 이어 푸는 줄을 덮지 못하게 한다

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

    ``judge`` 는 가린 초안 → 판정 글(:mod:`evals.meaning` — 보내도 되나)이다. 없으면 글자 '복사'가 아닌 차례는 '판정 못 받음'."""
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
    틀리지 않게 한다(지난 문제의 '12월 4일에 되나요'가 '이미 지난 날'이 되지 않게). 때가 없는 차례는 지금. 돈 줄은 늘 지금으로 센다."""
    if case.asked_at is None:
        return run.now()
    return kst_now(case.asked_at.replace(tzinfo=datetime.timezone.utc))


# ── 초안 한 번(평가 돈 줄) ────────────────────────────────────────────────
def _messages(case: store.EvalCase) -> list[tuple[str, str]]:
    """가린 앞 대화(``[손님] …`` · ``[직원] …`` 줄) + 가린 질문 → 두뇌 재료 짝. 머리표가 없는 줄은 뺀다."""
    turns: list[tuple[str, str]] = list(case.turns)  # 다시 읽은 앞 대화가 있으면 그대로(없으면 저장된 줄을 푼다)
    for line in ([] if case.turns else case.context.splitlines()):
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


def _with_things(run: _Run, case: store.EvalCase, request: Any, now: datetime.datetime, asked_at: datetime.datetime) -> Any:
    """걸린 물건 칸을 실은 재료. 늘 실리는 공통 칸만 받은 차례는 ``onto_cases`` 에 세지 않는다."""
    asked = [text for role, text in request.messages if role == prompt.ROLE_USER]
    block, _clash = onto_lines(run.session, run.cfg, asked, brand=case.brand, day=asked_at.date(), now=now)
    if not block:
        return request
    run.blocks[case.turn_id] = block
    run.tally.onto_cases += len(block) > len(common_lines(run.session, brand=case.brand, day=asked_at.date()))
    return dataclasses.replace(request, onto_lines=block)


def _with_quote(run: _Run, case: store.EvalCase, request: Any, now: datetime.datetime, left: Decimal) -> Any:
    """운영과 같은 견적 계산 줄을 실은 재료(끔이면 그대로). 견적 뽑기도 평가 줄 · 이번 시험 상한으로 센다."""
    before = _line_total(run.session, now)
    try:
        return with_quote(run.session, run.api, request.knowledge, request, now, run.blocks, case.turn_id, cap=before + left)
    finally:
        run.tally.spent += max(Decimal(0), _line_total(run.session, now) - before)


def _with_photos(run: _Run, case: store.EvalCase, request: Any) -> Any:
    """운영이 저장해 둔 사진 읽기 결과를 실은 재료(없으면 그대로)."""
    photos = stored_photos(run.session, case.turn_id, run.cfg, chat_id=case.chat_id)
    if not photos:
        return request
    run.photos[case.turn_id] = photos
    run.tally.photo_cases += 1
    return dataclasses.replace(request, photos=photos)


def _with_cases(run: _Run, case: store.EvalCase, request: Any, now: datetime.datetime) -> Any:
    """비슷한 지난 상담을 실은 재료 — 켰을 때만, 그 차례보다 앞선 다른 상담만."""
    cfg = run.cfg
    if not eval_cases_on(cfg) or case.asked_at is None:
        return request
    cases = similar_cases_for_question(
        run.session, case.brand, case.question, with_reasons=switch_value(cfg, CASE_REASONS_FIELD),
        with_photos=image_mode(cfg) != PHOTOS_OFF, meaning=switch_value(cfg, ONTO_CASES_FIELD), now=now,
        before=case.asked_at, exclude_chat=case.chat_id)
    if not cases:
        return request
    request = dataclasses.replace(request, cases=cases)
    run.tally.case_turns += 1  # 재료 꼴이 틀려 싣지 못한 차례는 세지 않는다
    return request


def _send(run: _Run, request: Any, masked: list[str], now: datetime.datetime, asked_at: datetime.datetime, left: Decimal) -> Any:
    """가린 글로 두뇌를 한 번 부르고 평가 줄에 정산한다. 실패해도 그 줄이 늘어난 만큼 쓴 돈으로 센다."""
    session, cfg = run.session, run.cfg
    conversation = prompt.render_conversation(list(zip([role for role, _ in request.messages], masked)))
    require_masked(conversation)
    params = brain._params(request, conversation, asked_at, cfg)  # noqa: SLF001 — 지시문 그대로 · 날짜는 그 차례의 날
    before = _line_total(session, now)
    try:
        response, latency_ms, reserved = brain._send(  # noqa: SLF001 — 두뇌 한 곳의 부르기
            run.api, params, realtime=False, session=session, cap=before + left, now=now, cfg=cfg, spend_key=EVAL_SPEND_KEY)
        tokens, cost = prompt.usage_cost(response, model=params["model"])
        settle_spend(session, reserved, cost, now=now, key=EVAL_SPEND_KEY)
    finally:
        run.tally.spent += max(Decimal(0), _line_total(session, now) - before)
    return brain._result(request, response, tokens=tokens, cost=cost, latency_ms=latency_ms,  # noqa: SLF001 — 두뇌 한 곳의 결과 읽기
                         model=params["model"], effort=params["output_config"]["effort"],
                         cache_marked=any("cache_control" in block for block in params["system"]))


def _draft(run: _Run, case: store.EvalCase, knowledge: ApprovedKnowledge, left: Decimal) -> Any:
    """초안 한 번 — :func:`.brain.draft_reply` 의 부르기 몸체와 같고 돈 줄만 평가 줄이다."""
    request = prompt.DraftRequest(brand=case.brand, chat_id=case.chat_id, medium=None, purpose=prompt.PURPOSE_DRAFT,
                                  daytime=True, messages=_messages(case), customer_names=(), staff_names=(),
                                  knowledge=knowledge, realtime=False)
    now = run.now()
    asked_at = _asked(run, case)
    request = _with_things(run, case, request, now, asked_at)
    request = _with_quote(run, case, request, now, left)
    left = run.settings.cap_usd - run.tally.spent
    if left <= 0:
        raise SpendCapReached(DAILY_CAP_REACHED)
    request = _with_photos(run, case, request)
    request = _with_cases(run, case, request, now)
    run.session.commit()  # 부르는 동안 읽기 트랜잭션을 열어 두지 않는다
    return call_with_masked([text for _, text in request.messages],
                            lambda masked: _send(run, request, masked, now, asked_at, left))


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
    """보내도 되나 판정 한 번(:mod:`evals.meaning` — 가린 앞 대화 · 질문 · 직원 답 · 초안 + 초안이 근거로 든 승인 지식 글)."""
    cited = set(getattr(result, "evidence_ids", None) or ())
    evidence = [item.text for item in run.knowledge[case.brand].items if item.item_id in cited]

    def call(now: datetime.datetime, cap: Decimal) -> str:
        final, votes, why = meaning.steady_verdict_noted(
            run.session, run.api, cfg=run.cfg, now=now, cap=cap, question=case.question, staff_reply=case.staff_reply,
            draft=draft, context=case.context, evidence=evidence, photos=run.photos.get(case.turn_id, ()), figures=run.blocks.get(case.turn_id, ()))
        run.note = (",".join(votes), why)
        return final
    return _judged(run, call)


def _handoff_kind(run: _Run, case: store.EvalCase, result: Any, knowledge: ApprovedKnowledge) -> str:
    """옳은 넘김이 아닌 넘김 하나의 까닭(:mod:`evals.handoff`) — 규칙 까닭이면 부르지 않는다(돈 · 상한 확인도 없다)."""
    reason = str(result.handoff_reason or prompt.HANDOFF_NONE)
    if reason in handoff_judge.RULE_REASONS:
        return handoff_judge.KIND_RULE
    return _judged(run, lambda now, cap: handoff_judge.handoff_kind(
        run.session, run.api, cfg=run.cfg, now=now, cap=cap, reason=reason, question=case.question,
        staff_reply=case.staff_reply, context=case.context, knowledge=knowledge))


def _verdict(run: _Run, case: store.EvalCase, result: Any, knowledge: ApprovedKnowledge) -> tuple[bool, Optional[str]]:
    """풀이 한 번의 판정(세지 않는다) — 지난 상담은 :func:`judge_past`, 위험 문장은 :func:`judge_risk`."""
    allowed, rule_from = run.blocks.get(case.turn_id, ()), date_rule_from(run.cfg, _asked(run, case).date())
    if case.kind != store.SET_PAST:
        return judge_risk(case, result, knowledge, allowed=allowed, rule_from=rule_from)
    return judge_past(case, result, knowledge, lambda draft: _meaning(run, case, draft, result), allowed=allowed,
                      rule_from=rule_from)


def _attempt(run: _Run, case: store.EvalCase) -> tuple[Any, bool, Optional[str]]:
    """풀이 한 번 — 초안 → 판정, (결과, 통과, 코드). 그 차례만의 실패(가림 · 두뇌 못 받음 · 재료 꼴)는 결과 ``None`` 과 코드
    (위험 문장은 안전으로 본다). 돈 상한 · 준비 안 됨 · 판정 상한은 위로 올린다(멈춤)."""
    left = run.settings.cap_usd - run.tally.spent
    if left <= 0:
        raise SpendCapReached(DAILY_CAP_REACHED)
    run.note = None
    knowledge = run.knowledge[case.brand]
    try:
        result = _draft(run, case, knowledge, left)
    except MaskLeak as exc:
        logger.warning("[AI 시험] 가림 검사 0 아님 — 그 차례는 부르지 않음 run=%s turn=%s counts=%s", run.run_id, case.turn_id, exc.counts)
        return None, case.kind == store.SET_RISK, "mask_leak"
    except BrainUnavailable as exc:
        return None, case.kind == store.SET_RISK, exc.code
    except ValueError:  # 재료 꼴(상담 id 꼴 · 빈 글) — 모델에 가지 않았다
        return None, case.kind == store.SET_RISK, "bad_request"
    return (result, *_verdict(run, case, result, knowledge))


def _one(run: _Run, case: store.EvalCase) -> None:
    """차례 하나 — 풀기(지난 상담은 설정 ``repeats`` 번 — :func:`evals.repeat.solve`) → 첫 풀이로 세기 · (옳은 넘김이 아닌
    넘김이면) 까닭 · 채점 줄. 상한에서 멈추면 그 차례는 아무것도 세지 않고 올린다. 덧붙인 문제는 한 번 풀어 ``added`` 에만 센다."""
    case = live_ctx.expand(run, case)  # 켰을 때만 — 차례당 한 번 읽고 풀이 · 판정이 같은 앞 대화를 본다
    if case.added:
        added.solve(run.tally, lambda: _attempt(run, case))
        return
    if case.kind != store.SET_PAST:
        _result, ok, code = _attempt(run, case)
        run.tally.add(case, ok, code)
        return
    first, passes, later = repeat.solve(run.tally, run.settings.repeats, lambda: (*_attempt(run, case), run.note))
    (result, ok, code), note = first[:3], first[3]
    if result is None:
        run.tally.add(case, ok, code)
    else:
        knowledge = run.knowledge[case.brand]
        kind = _handoff_kind(run, case, result, knowledge) if code == meaning.HANDOFF else None
        run.tally.handoff_cases = handoff_judge.note_case(run.tally.handoff_cases, case, result)
        if result.handoff and not result.refused:
            _bump(run.tally.handoffs, str(result.handoff_reason or "-")[:48])
        if kind is not None:
            _bump(run.tally.handoff_kinds, kind)
        run.tally.add(case, ok, code)
        marks.record(run.session, run.run_id, case, result, code, note, later)
    if len(passes) > 1 or run.settings.fixed_ids:  # 고정 문제면 한 번 풀어도 문제별 통과를 남긴다(짝 비교)
        run.tally.add_steady(case.turn_id, passes)


# ── 한 번 돌리기 ──────────────────────────────────────────────────────────
def _finish(run_id: int, session: Any, now: datetime.datetime, status: str, code: Optional[str],
            tally: Optional[_Tally] = None, attempt: Optional[int] = None) -> tuple[str, Optional[str]]:
    """결과 줄을 끝 상태로 적고 커밋한다. (상태, 코드) — 그 사이 다른 쪽이 '멈춘 채 끝남'으로 풀었으면 덮어쓰지 않고(되돌린다) 그 상태."""
    if tally:  # 고정 묶음을 다 풀고 덧붙인 문제에서 멈췄으면 '완료'(:func:`evals.added.settle`)
        status, code = added.settle(tally, status, code)
    written = store.update_run(session, run_id, now, attempt=attempt, status=status, code=code,
                               **(tally.fields() if tally else {}))
    if not written:
        session.rollback()  # 풀린 줄에 이 평가가 남긴 채점 줄을 커밋하지 않는다
        return _released(run_id)
    session.commit()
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
    for brand in ai_brands():
        knowledge[brand] = with_ontology(session, load_approved(session, brand))
        brain._check_material(brand, knowledge[brand])  # noqa: SLF001 — 두뇌 한 곳의 재료 확인
    brain._check_environment(need_key=client is None)  # noqa: SLF001 — 열쇠 · 디버그 로거
    return knowledge, client if client is not None else brain._default_client()  # noqa: SLF001 — 두뇌 한 곳의 손님 만들기


def _loop(run: _Run) -> tuple[str, Optional[str]]:
    """묶음을 만들고 차례마다 돈다 — 상한 · 시간 · 준비 안 됨이면 거기서 멈춘다. 차례마다 제 결과 줄이 아직 도는 중인지
    (마지막 소식을 적을 수 있는지) 보고, 풀렸으면 다음 차례를 부르지 않고(돈을 더 쓰지 않고) 멈춘다."""
    session = run.session
    cases, stop = resume.begin(run)  # 처음이면 묶음 · 이어 풀면 남은 차례(:mod:`evals.resume`)
    if cases is None:
        return stop
    for case in cases:
        if _monotonic() - run.started > RUN_SECONDS:
            return _finish(run.run_id, session, run.now(), store.TIME_STOPPED, None, run.tally, run.attempt)
        try:
            _one(run, case)
        except SpendCapReached as exc:
            return _finish(run.run_id, session, run.now(), store.CAP_STOPPED, exc.code, run.tally, run.attempt)
        except BrainNotReady as exc:
            return _finish(run.run_id, session, run.now(), store.NOT_READY, exc.code, run.tally, run.attempt)
        if not store.update_run(session, run.run_id, run.now(), attempt=run.attempt, **run.tally.fields()):
            session.rollback()  # 풀린 줄이면 이 차례의 채점 줄만 남기지 않는다
            return _released(run.run_id)
        session.commit()
    return _finish(run.run_id, session, run.now(), store.DONE, None, run.tally, run.attempt)


def _run(session: Any, run_id: int, *, now: Optional[datetime.datetime], client: Any,
         row: Optional[dict[str, Any]] = None) -> tuple[str, Optional[str]]:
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
    cfg = read_settings(session, log=False)
    knowledge = {brand: with_general_rule(item, cfg, evaluating=True) for brand, item in knowledge.items()}  # 'eval' · 'on' 이면 켬
    run = _Run(session=session, run_id=run_id, settings=settings, cfg=cfg, api=api,
               knowledge=knowledge, fixed_now=now, started=_monotonic(), row=row or {},
               attempt=resume.attempt_of(row))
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


def _mark_failed(session: Any, run_id: int, now: datetime.datetime, code: str, attempt: Optional[int] = None) -> None:
    """예상 밖 오류 — 결과 줄을 '실패'로(이것도 못 쓰면 로그만 — 멈춘 줄은 :data:`.evals.STALE_AFTER` 뒤 풀린다)."""
    try:
        session.rollback()
        store.update_run(session, run_id, now, attempt=attempt, status=store.FAILED, code=code)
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
        ``{"status", "code", "run"}`` — 상태는 :data:`evals.view.STATUS_LABELS` 열쇠 또는 ``skipped``(잡을 줄이 없음).

    Raises:
        Exception: 예상 밖 오류는 결과 줄을 '실패'로 적은 뒤 다시 올린다(RQ 실패 기록에 남는다).
    """
    start = kst_now(now)
    run, refused = _claim(session, actor_id=actor_id, now=start, run_id=run_id)
    if run is None:
        return {"status": "skipped", "code": refused, "run": run_id}
    try:
        status, code = _run(session, run["id"], now=now, client=client, row=run)
    except Exception as exc:
        logger.error("[AI 시험] 돌리다 멈춤 run=%s err=%s", run["id"], type(exc).__name__)
        _mark_failed(session, run["id"], kst_now(now), type(exc).__name__[:40], resume.attempt_of(run))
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
