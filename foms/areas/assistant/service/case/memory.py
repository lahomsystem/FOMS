"""직원이 채널톡에서 직접 보낸 답을 찾아 지난 상담 사례로 적어 둔다.

`attach_staff_replies` 는 이 순서로 돈다. 다음 초안에 쓸 사례를 고르는 일은 `case.material` 이 맡는다.
1. DB로 가르기: 손님 글 뒤, 다음 손님 글 전에 온 직원 답을 찾는다. 직원은 답을 여러 번 나눠 보내므로 다음 손님 글이 오거나
   `REPLY_SETTLE` 동안 조용해야 끝난 답으로 본다. 답 없이 다음 손님 글이 왔으면 '버림'으로 적는다. 우리가 보낸 글은 뺀다.
2. 읽기: 상담마다 한 번만 채널톡에서 읽고 원문은 저장하지 않는다. 읽는 수와 시간에 상한이 있다.
3. 판정: 직원 답을 가장 비슷한 AI 초안과 견준다. `COPY_SIMILARITY` 이상이면 '복사', `EDIT_SIMILARITY` 이상이면 '고침',
   아니면 '직접 답'이다. '복사'는 AI가 쓴 글이라 다음 초안의 재료로 쓰지 않는다.
4. 적기: 사례가 비어 있는 줄에만 적는다. 가림 검사에 걸렸거나 글이 없으면 글 대신 까닭 코드를 남긴다.

로그와 요약에는 상담 번호 · 코드 · 숫자만 싣는다. 직원별로 모아 보거나 세지 않는다.
"""

from __future__ import annotations

import datetime
import difflib
import logging
import time
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Callable, Iterable, Optional, Sequence

from sqlalchemy import and_, select

from foms.areas.assistant.service.ai.prompt import SPEAKERS
from foms.areas.assistant.service.channel_read import ChannelRateLimited, ChannelReadError, OpenApiReader, naive_utc
from foms.areas.assistant.service.drafting.read import ChatLine, FILE_NOTE, read_lines
from foms.areas.assistant.service.masking.mask import MaskLeak, leak_counts, mask
from foms.areas.assistant.service.turns import (
    STATE_POSTED,
    STATE_SKIPPED,
    STATE_STAFF_REPLIED,
    STATE_STORED,
    TurnStateError,
    record_staff_reply,
)
from foms.persistence.main.models import CsAgentChat, CsAgentMessage, CsAgentTurn

logger = logging.getLogger("foms.services.cs_agent.case_memory")

__all__ = [
    "CONTEXT_CHARS", "CONTEXT_LINE_CHARS", "CONTEXT_LINES", "COPY_SIMILARITY", "EDIT_REASONS", "EDIT_SIMILARITY",
    "LEARNING_OUTCOMES", "OUTCOMES", "PASS_LIMITS", "REPLY_SETTLE", "REPLY_STATES", "TICK_LIMITS", "AttachLimits",
    "AttachSummary", "attach_staff_replies", "judge_reply", "line_text", "masked_join", "prior_context",
    "text_similarity",
]

# ── 꼴 ───────────────────────────────────────────────────────────────────
OUTCOME_AS_IS, OUTCOME_EDITED, OUTCOME_DIRECT = "as_is", "edited", "direct"  # 그대로 · 고침 · 직접 답
OUTCOME_COPIED, OUTCOME_DISCARDED = "copied", "discarded"  # 복사(학습 무게 0) · 버림(무게 0)

#: 끝난 꼴 — 마이그레이션 ``csagent_03`` · 모델 검사 제약과 같은 순서 · 글자(시험이 맞춘다).
OUTCOMES: tuple[str, ...] = (OUTCOME_AS_IS, OUTCOME_EDITED, OUTCOME_DIRECT, OUTCOME_COPIED, OUTCOME_DISCARDED)

#: 고친 까닭(틀린 사실 · 약속 · 말투 · 빠짐 · 기타) — 2주차 [수정하기] 화면(C10-3)이 채운다.
EDIT_REASONS: tuple[str, ...] = ("wrong_fact", "promise", "tone", "missing", "other")

#: 다음 초안 재료가 되는 끝난 꼴 — 복사 · 버림은 빼고, 시험용 떼어 둔 줄도 뺀다.
LEARNING_OUTCOMES: tuple[str, ...] = (OUTCOME_AS_IS, OUTCOME_EDITED, OUTCOME_DIRECT)

#: 직원 답을 붙일 수 있는 끝난 차례(:func:`.turns.record_staff_reply` 가 받는 상태와 같다).
REPLY_STATES: tuple[str, ...] = (STATE_POSTED, STATE_STORED, STATE_SKIPPED, STATE_STAFF_REPLIED)

# ── 기준 숫자(시험이 고정한다) ───────────────────────────────────────────
#: 가린 직원 답 ↔ 가린 AI 초안 글자 비슷함(0~1)이 이 이상이면 '복사' — 끝 인사 · 문장 부호만 바꾼 복사.
COPY_SIMILARITY = 0.9

#: 이 이상(복사 아래)이면 '고침' — 메모를 복사해 한 문장 더하거나 한 덩어리 뺀 답(검수 R14-5 의 0.86 · 0.89 꼴).
EDIT_SIMILARITY = 0.6
SIMILARITY_TEXT_LIMIT = 4000  # 글자 비슷함을 재는 글 길이 상한(셈 시간 상한)

#: 마지막 직원 글 뒤 이만큼 조용하면(또는 다음 손님 글이 오면) 직원 답이 끝난 것으로 본다.
REPLY_SETTLE = datetime.timedelta(seconds=120)

#: 사례 질문 앞 대화(설계서 17.2.2 — '이전 대화 맥락을 이해하면서') — 최근 줄 수 · 한 줄 글자 · 전체 글자 상한.
CONTEXT_LINES, CONTEXT_LINE_CHARS, CONTEXT_CHARS = 6, 200, 800

#: 이 안에 바뀐 차례만 본다(긴 연휴를 덮는 넓이 — 빠른 길 고르기 창과 같다).
ATTACH_WINDOW = datetime.timedelta(days=7)
_CHUNK = 500
HALT_READS, HALT_TIME, HALT_RATE_LIMITED = "read_cap", "time_budget", "rate_limited"

#: 직원 답 글이 없는 사례의 까닭 코드(``judgment`` 칸 — 같은 뜻 판정을 못 하는 자리 표시).
NO_ANCHOR, NO_REPLY_TEXT, DELETED_CHAT = "anchor_missing", "reply_missing", "chat_not_found"
MASK_LEAK, FILE_ONLY = "mask_leak", "file_only"
_READY, _CLOSED, _WAIT = "ready", "closed", "wait"


@dataclass(frozen=True)
class AttachLimits:
    """한 바퀴 사례 붙이기 상한 — 상담 글 읽기 수 · 시간(초, 읽기 전에 본다) · DB 로 살펴볼 차례 수(새 차례부터)."""

    max_reads: int
    seconds: float
    max_pending: int


TICK_LIMITS = AttachLimits(max_reads=2, seconds=5.0, max_pending=50)  # 빠른 길 5초 차례
PASS_LIMITS = AttachLimits(max_reads=20, seconds=30.0, max_pending=200)  # 15분 바퀴


@dataclass
class AttachSummary:
    """한 바퀴 결과 — 숫자 · 코드만(상담 id · 글 · 직원 정보 없음)."""

    pending: int = 0  # 사례가 없는 끝난 차례 가운데 그 뒤 직원 글이 온 상담의 것
    ready: int = 0  # 그중 직원 답이 끝난 것(다음 손님 글 · 조용 기다림)
    reads: int = 0
    direct: int = 0
    edited: int = 0
    copied: int = 0
    discarded: int = 0  # 직원 답 없이 창이 닫혀 버림으로 적은 차례
    no_text: int = 0  # 글 없이 코드만 남긴 사례
    read_errors: int = 0  # 읽기가 실패해 건너뛴 상담
    conflicts: int = 0  # 그사이 다른 쪽이 그 줄을 바꿈
    halted: Optional[str] = None

    def counts(self) -> dict[str, Any]:
        """JSON 한 덩어리."""
        return {key: getattr(self, key) for key in ("pending", "ready", "reads", "direct", "edited", "copied",
                                                    "discarded", "no_text", "read_errors", "conflicts", "halted")}


# ── 판정 ─────────────────────────────────────────────────────────────────
def text_similarity(left: str, right: str) -> float:
    """가린 글끼리 글자 비슷함(0~1) — 빈칸을 하나로 맞춘 뒤 이어진 같은 글자 비율(``difflib`` · 쓰레기 글자 거르기 끔)."""
    a = " ".join((left or "").split())[:SIMILARITY_TEXT_LIMIT]
    b = " ".join((right or "").split())[:SIMILARITY_TEXT_LIMIT]
    if not a or not b:
        return 0.0
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()


def judge_reply(masked_drafts: Iterable[str], masked_reply: str) -> tuple[str, Optional[Decimal]]:
    """(끝난 꼴, 고친 정도) — 가장 비슷한 AI 초안과 견줘 '복사' · '고침' · '직접 답'(모듈 설명 3).

    고친 정도 = 1 − 가장 비슷한 초안과의 글자 비슷함(소수 셋째 자리). 견줄 초안이나 직원 글이 없으면 ``(직접 답, None)``.
    """
    drafts = [draft for draft in masked_drafts if draft and draft.strip()]
    if not drafts or not masked_reply.strip():
        return OUTCOME_DIRECT, None
    best = max(text_similarity(draft, masked_reply) for draft in drafts)
    ratio = Decimal(str(round(1.0 - best, 3)))
    if best >= COPY_SIMILARITY:
        return OUTCOME_COPIED, ratio
    return (OUTCOME_EDITED if best >= EDIT_SIMILARITY else OUTCOME_DIRECT), ratio


# ── 글 모으기(원문은 이 바퀴 메모리에만) ─────────────────────────────────
def line_text(line: ChatLine) -> str:
    """글 하나의 재료 글 — 두뇌 재료와 같은 꼴(첨부는 왔다는 표시만)."""
    return "\n".join(part for part in (line.text.strip(), FILE_NOTE if line.meta.has_file else "") if part)


def _clean(text_value: str) -> Optional[str]:
    """가린 글 — 가림 검사가 0 이 아니거나 비었으면 ``None``."""
    masked = mask(text_value).strip()
    return masked if masked and not any(leak_counts(masked).values()) else None


def masked_join(lines: Iterable[ChatLine]) -> Optional[str]:
    """글마다 가려 가림 검사를 넘은 글만 잇는다(줄바꿈). 이은 글도 한 번 더 본다 — 남은 것이 없으면 ``None``."""
    parts = [masked for line in lines if (masked := _clean(line_text(line)))]
    joined = "\n".join(parts)
    return joined if joined and not any(leak_counts(joined).values()) else None


def prior_context(lines: Sequence[ChatLine], end: int) -> Optional[str]:
    """사례 질문 **앞** 공개 대화(``lines[:end]``) — 손님 · 직원 공개 글만(비공개 메모 · AI 메모 · 기록 · 확인코드 글은 뺀다)
    가려 줄마다 ``[손님]`` · ``[직원]`` 머리표를 붙인 최근 :data:`CONTEXT_LINES` 줄(한 줄 :data:`CONTEXT_LINE_CHARS` 자,
    합 :data:`CONTEXT_CHARS` 자 — 넘으면 오래된 줄부터 뺀다). 가림 검사를 넘은 줄만이고 이은 글도 한 번 더 본다 — 없으면
    ``None``. 글은 메모리에서만 다룬다(로그 · 예외에 싣지 않는다)."""
    out: list[str] = []
    for line in lines[:max(0, int(end))]:
        meta = line.meta
        if meta.is_private or meta.is_log or meta.is_code_message or meta.person_type not in SPEAKERS:
            continue
        masked = _clean(line_text(line))
        if masked:
            body = " ".join(masked.split())
            out.append(f"{SPEAKERS[meta.person_type]} {body[:CONTEXT_LINE_CHARS].rstrip()}")
    out = out[-CONTEXT_LINES:]
    while out and len("\n".join(out)) > CONTEXT_CHARS:
        out.pop(0)
    joined = "\n".join(out)
    return joined if joined and not any(leak_counts(joined).values()) else None


@dataclass(frozen=True)
class _Found:
    """읽은 상담에서 찾은 한 차례의 짝 — 직원 답 원문은 메모리에만(repr 없음)."""

    asked_ids: tuple[str, ...]
    question: Optional[str]
    reply: str
    manager_id: Optional[str]
    missing: Optional[str]
    context: Optional[str] = None  # 질문 앞 공개 대화(가린 글 — :func:`prior_context`)

    def __repr__(self) -> str:
        """글 없이 코드만."""
        return f"_Found(asked={len(self.asked_ids)}, missing={self.missing})"


def _find(lines: Sequence[ChatLine], anchor_id: str, sent: set[str]) -> _Found:
    """그 차례 손님 글들(앞 공개 직원 글 뒤 ~ 차례 글) · 그 뒤 다음 손님 글 전의 공개 직원 글(보낸 글 id 뺌)."""
    at = next((i for i, line in enumerate(lines) if line.meta.message_id == anchor_id), None)
    if at is None:
        return _Found((anchor_id,), None, "", None, NO_ANCHOR)
    start = max((i for i in range(at) if lines[i].meta.is_answer), default=-1) + 1
    asked = [line for line in lines[start:at + 1] if line.meta.is_customer_signal]
    replies: list[ChatLine] = []
    for line in lines[at + 1:]:
        if line.meta.is_customer_signal:
            break
        if line.meta.is_answer and line.meta.message_id not in sent:
            replies.append(line)
    reply = "\n".join(part for part in (line_text(line) for line in replies) if part)
    manager = next((line.person_id for line in replies if line.person_id), None)
    ids = tuple(line.meta.message_id for line in asked) or (anchor_id,)
    missing = NO_REPLY_TEXT if not reply else FILE_ONLY if not reply.replace(FILE_NOTE, "").strip() else None
    return _Found(ids, masked_join(asked), "" if missing else reply, manager, missing, prior_context(lines, start))


# ── DB 로 가르기 ─────────────────────────────────────────────────────────
@dataclass(frozen=True)
class _Pending:
    """직원 글이 온 상담의 사례 없는 끝난 차례 — 차례 id · 상담 · 브랜드 · 차례 손님 글 id · 그 글 시각(UTC naive)."""

    turn_id: int
    chat_id: str
    brand: str
    message_id: str
    message_at: datetime.datetime


def _pending(session: Any, now: datetime.datetime, limit: int) -> list[_Pending]:
    """사례가 없는 끝난 차례 가운데 그 손님 글 뒤 공개 직원 글이 온 상담의 것 — 상담 줄 요약으로 먼저 거르고 새 차례부터."""
    turn, user, chat = CsAgentTurn, CsAgentMessage, CsAgentChat
    stmt = (select(turn.id, turn.chat_id, turn.brand, turn.last_user_message_id, user.created_at)
            .join(user, and_(user.chat_id == turn.chat_id, user.message_id == turn.last_user_message_id))
            .join(chat, chat.chat_id == turn.chat_id)
            .where(turn.state.in_(REPLY_STATES), turn.outcome.is_(None),
                   turn.updated_at >= naive_utc(now) - ATTACH_WINDOW,
                   chat.last_answer_at.isnot(None), chat.last_answer_at > user.created_at)
            .order_by(user.created_at.desc(), turn.id.desc()).limit(int(limit)))
    return [_Pending(*row) for row in session.execute(stmt)]


def _chat_rows(session: Any, pending: Sequence[_Pending]) -> tuple[dict[str, list[Any]], dict[str, set[str]]]:
    """상담마다 (차례 손님 글 이후의 상태 표 글 줄 — 시간순, 우리가 보낸 글 id) — 한 번에 읽는다(글 원문 없음)."""
    chats = sorted({item.chat_id for item in pending})
    floor = min(item.message_at for item in pending)
    rows: dict[str, list[Any]] = {}
    sent: dict[str, set[str]] = {chat_id: set() for chat_id in chats}
    for start in range(0, len(chats), _CHUNK):
        part = chats[start:start + _CHUNK]
        stmt = (select(CsAgentMessage.chat_id, CsAgentMessage.message_id, CsAgentMessage.person_type,
                       CsAgentMessage.created_at, CsAgentMessage.is_private, CsAgentMessage.is_log,
                       CsAgentMessage.is_code_message)
                .where(CsAgentMessage.chat_id.in_(part), CsAgentMessage.created_at >= floor))
        for row in session.execute(stmt):
            rows.setdefault(row.chat_id, []).append(row)
        ids = select(CsAgentTurn.chat_id, CsAgentTurn.sent_message_id).where(
            CsAgentTurn.chat_id.in_(part), CsAgentTurn.sent_message_id.isnot(None))
        for chat_id, message_id in session.execute(ids):
            sent[chat_id].add(message_id)
    for found in rows.values():
        found.sort(key=lambda row: (row.created_at, row.message_id))
    return rows, sent


def _is_customer_row(row: Any) -> bool:
    """상태 표 줄이 손님 글(확인코드 글 · 기록 · 비공개 제외)인가 — :attr:`.channel_read.DerivedMessage.is_customer_signal`."""
    return row.person_type == "user" and not row.is_private and not row.is_log and not row.is_code_message


def _is_answer_row(row: Any) -> bool:
    """상태 표 줄이 공개 상담원 글인가 — :attr:`.channel_read.DerivedMessage.is_answer`."""
    return row.person_type == "manager" and not row.is_private and not row.is_log


def _window(item: _Pending, rows: Sequence[Any], sent: set[str], now: datetime.datetime) -> str:
    """직원 답 창 판정 — 준비됨(직원 답이 끝남) · 닫힘(직원 답 없이 다음 손님 글) · 기다림(아직 · 우리가 보낸 글만 있는 창)."""
    anchor = (item.message_at, item.message_id)
    staff: list[Any] = []
    ours = False
    for row in rows:
        if (row.created_at, row.message_id) <= anchor or row.message_id == item.message_id:
            continue
        if _is_customer_row(row):
            return _READY if staff else _WAIT if ours else _CLOSED  # 다음 손님 글이 직원 답 창을 닫는다
        if _is_answer_row(row):
            ours = ours or row.message_id in sent
            if row.message_id not in sent:
                staff.append(row)
    return _READY if staff and naive_utc(now) - staff[-1].created_at >= REPLY_SETTLE else _WAIT


# ── 한 바퀴 ──────────────────────────────────────────────────────────────
def attach_staff_replies(session: Any, *, now: datetime.datetime, stop: Any, reader: Any = None,
                         limits: AttachLimits = PASS_LIMITS,
                         clock: Callable[[], float] = time.monotonic) -> AttachSummary:
    """직원이 데스크에서 직접 보낸 답을 그 차례 줄에 사례로 붙인다(모듈 설명의 순서). 차례마다 커밋한다.

    Args:
        session: DB 세션.
        now: 지금(시간대 있는 값).
        stop: 멈춤 깃발(``check`` · ``reader_sleep`` — 읽기 전 · 쓰기 전마다 본다).
        reader: 채널톡 읽기 도우미(없으면 읽을 상담이 있을 때 기본 — 기다림이 깃발을 본다).
        limits: 읽기 수 · 시간 · 살펴볼 차례 수 상한. clock: 시간 상한 시계(단조, 시험 주입).

    Returns:
        :class:`AttachSummary`.

    Raises:
        PassStopped: TERM 깃발(그때까지 쓴 차례는 커밋돼 있다).
        SQLAlchemyError: DB 오류 — 부르는 바퀴 · 러너가 기록한다.
    """
    summary = AttachSummary()
    stop.check()
    pending = _pending(session, now, limits.max_pending)
    summary.pending = len(pending)
    rows, sent = _chat_rows(session, pending) if pending else ({}, {})
    verdicts = {item: _window(item, rows.get(item.chat_id, ()), sent[item.chat_id], now) for item in pending}
    session.commit()  # 읽기 트랜잭션을 닫는다 — 채널톡을 읽는 동안 열어 두지 않는다
    for item in (item for item, verdict in verdicts.items() if verdict == _CLOSED):
        stop.check()  # 쓰기 전
        _write_case(session, item, summary, now=now, reply=None, case={"outcome": OUTCOME_DISCARDED})
    ready = [item for item, verdict in verdicts.items() if verdict == _READY]
    summary.ready = len(ready)
    if ready:
        _attach_ready(session, ready, sent, summary, now=now, stop=stop, limits=limits, clock=clock,
                      reader=reader or OpenApiReader(sleep=stop.reader_sleep))
    if summary.direct or summary.edited or summary.copied or summary.discarded or summary.halted:
        logger.info("[CS 사례] 직원 답 붙이기 %s", summary.counts())
    return summary


def _attach_ready(session: Any, ready: Sequence[_Pending], sent: dict[str, set[str]], summary: AttachSummary, *,
                  now: datetime.datetime, stop: Any, limits: AttachLimits, clock: Callable[[], float],
                  reader: Any) -> None:
    """상담마다(새 차례 글부터) 한 번 읽고 그 상담의 준비된 차례를 모두 적는다 — 읽기 수 · 시간 상한 · 한도면 멈춘다."""
    groups: dict[str, list[_Pending]] = {}
    for item in ready:
        groups.setdefault(item.chat_id, []).append(item)
    deadline = clock() + limits.seconds
    for chat_id, items in groups.items():
        if summary.reads >= limits.max_reads or clock() >= deadline:
            summary.halted = HALT_READS if summary.reads >= limits.max_reads else HALT_TIME
            return
        stop.check()  # 읽기 전
        summary.reads += 1
        try:
            lines: Optional[list[ChatLine]] = read_lines(reader, items[0].brand, chat_id)
        except ChannelRateLimited:
            summary.halted = HALT_RATE_LIMITED
            return
        except ChannelReadError as exc:
            if exc.status != 404:  # 그 상담만 건너뛴다(R14-6) — 다음 바퀴에 다시
                logger.warning("[CS 사례] 상담 글 읽기 실패 — 이 상담만 건너뛴다 chat=%s status=%s", chat_id, exc.status)
                summary.read_errors += 1
                continue
            lines = None  # 지워진 상담 — 직원이 답한 것은 상태 표로 안다(글 없이 코드만)
        for item in items:
            stop.check()  # 쓰기 전
            _attach_one(session, item, lines, sent[chat_id], summary, now=now)


def _batch_drafts(session: Any, chat_id: str, asked_ids: Sequence[str]) -> list[str]:
    """그 묶음(차례 손님 글들) 차례들의 가린 AI 초안 — 지우지 못한 앞 메모를 복사해도 '복사'로 잡는다."""
    stmt = select(CsAgentTurn.masked_draft).where(CsAgentTurn.chat_id == chat_id,
                                                  CsAgentTurn.last_user_message_id.in_(list(asked_ids)),
                                                  CsAgentTurn.masked_draft.isnot(None))
    return [draft for draft in session.scalars(stmt) if draft]


def _attach_one(session: Any, item: _Pending, lines: Optional[Sequence[ChatLine]], sent: set[str],
                summary: AttachSummary, *, now: datetime.datetime) -> None:
    """한 차례 — 짝 찾기 → 판정 → 적기(가림 검사에 걸리면 글 없이 코드만)."""
    found = _find(lines, item.message_id, sent) if lines is not None else _Found((item.message_id,), None, "",
                                                                                 None, DELETED_CHAT)
    outcome, ratio = judge_reply(_batch_drafts(session, item.chat_id, found.asked_ids), mask(found.reply))
    case = {"masked_question": found.question, "outcome": outcome, "edit_ratio": ratio,
            "desk_manager_id": found.manager_id, "masked_context": found.context}
    _write_case(session, item, summary, now=now, reply=found.reply or None, case=case, missing=found.missing)


def _write_case(session: Any, item: _Pending, summary: AttachSummary, *, now: datetime.datetime,
                reply: Optional[str], case: dict[str, Any], missing: Optional[str] = None) -> None:
    """사례 칸 조건부 쓰기 → 커밋. 가림 검사에 걸리면 글 없이 코드만. 그사이 바뀐 줄 · 이미 사례가 있는 줄은 손대지 않는다."""
    row = session.get(CsAgentTurn, item.turn_id, populate_existing=True)
    if row is None or row.outcome is not None:
        session.commit()
        return
    try:
        try:
            record_staff_reply(row, reply, judgment=missing, case=case, now=now)
        except MaskLeak as exc:
            logger.warning("[CS 사례] 직원 답이 가림 검사를 못 넘어 글 없이 코드만 남긴다 chat=%s turn=%s counts=%s",
                           item.chat_id, item.turn_id, exc.counts)
            missing = MASK_LEAK
            record_staff_reply(row, None, judgment=missing, case=case, now=now)
    except TurnStateError:
        session.rollback()
        summary.conflicts += 1
        return
    session.commit()
    outcome = case["outcome"]
    summary.no_text += int(missing is not None)
    setattr(summary, outcome, getattr(summary, outcome) + 1)
    logger.info("[CS 사례] 사례를 적었다 chat=%s turn=%s outcome=%s missing=%s", item.chat_id, item.turn_id, outcome,
                missing)
