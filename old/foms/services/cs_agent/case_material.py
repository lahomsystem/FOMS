"""사례 기억(L0)의 다음 초안 재료 — 같은 브랜드 비슷한 지난 사례 고르기 · 다듬기 · 사례에만 있는 이름 뽑기.

설계서 17.2 · 17.5(사례는 관찰) · 17.6 L0, 플랜 C10-4 · 검수 R14. 사례를 쌓는 쪽은 :mod:`.case_memory`, 두뇌에 싣는 꼴은
:mod:`.brain_cases` 다(500줄 상한으로 나눴다).

- **고르기**(:func:`similar_cases` — 초안 차례가 두뇌를 부르기 전에): 같은 브랜드 · 끝난 꼴이 그대로 · 고침 · 직접 답(복사 ·
  버림 · 시험용 떼어 둠 제외)이고 질문 · 사람 답 글이 있는 사례 가운데 가린 질문이 지금 손님 글과 비슷한 것
  :data:`~.brain_cases.MAX_CASES` 개까지. PostgreSQL 은 pg_trgm(``%`` 로 GIN 색인을 타고 ``similarity`` 순 — 문턱
  :data:`CASE_MIN_SIMILARITY` 를 이 트랜잭션에만), SQLite 시험 레인은 같은 셈의 파이썬 대체(:func:`trigram_similarity`).
  DB 오류면 되돌리고 사례 없이 초안을 쓴다(R14-7 — 사례 때문에 그 차례 초안을 잃지 않게).
- **한글 묶음 확인(R14-2)**: pg_trgm 은 DB 지역 설정이 한글을 글자로 보지 않으면(예 ``C``) 한글 낱말을 묶지 못해 비슷함이
  늘 0 이 된다 — 오류 없이 사례 0 건. 프로세스마다 한 번 ``show_trgm`` 이 비면 경고(코드만)를 남긴다.
- **다듬기(R14-3 · R14-8)**: 질문은 :data:`CASE_QUESTION_LIMIT` 자로 짧게, 사람 답은 앞 인사 줄 · 끝 맺음말 줄(담당 이름 ·
  직함 · 감사 인사)을 떼고 :data:`CASE_TEXT_LIMIT` 자로. 파일만 보낸 답처럼 남는 글이 없으면 재료에서 뺀다. 모두 가림 검사를
  다시 넘은 것만.
- **고친 까닭 · 이유 · 사진 설명(설계서 17.6.1 (d))**: ``with_reasons`` 가 참이면(관리 패널 '사례 재료에 이유 싣기') 고른 사례
  가운데 끝난 꼴이 '고침'인 것에 고친 까닭 · 가린 자세한 이유 · 설명을 다 뽑은(``done``) 사진의 가린 설명을 더해
  :class:`~.brain_cases.CaseItem` 으로 낸다 — 고르기에는 쓰지 않는다(견줄 것은 질문뿐). 비슷한 사례부터 덧붙은 글 합
  :data:`~.brain_cases.EXTRA_LIMIT` 자까지 채우고, 가림 검사가 0 이 아닌 덧붙은 글은 뺀다. 사진 설명은 차례 id 묶음 한 번에
  읽는다(N+1 없음). 거짓이면 예전 짝 그대로다.
- **앞 대화(설계서 17.2.2)**: '고침' · '직접 답' 사례에 적힌 질문 앞 대화(``masked_context``)가 있으면 최근
  :data:`~.brain_cases.CONTEXT_CASE_LINES` 줄을 :class:`~.brain_cases.CaseItem` 의 ``context`` 로 싣는다(비슷한 사례부터 합
  :data:`~.brain_cases.CONTEXT_LIMIT` 자까지, 가림 검사가 0 이 아닌 줄은 뺀다). '그대로' 사례 · 앞 대화가 없는 옛 사례는
  예전 꼴 그대로다. 고르기에는 쓰지 않는다.
- **손님이 보낸 사진(설계서 17.11.1 의 6)**: ``with_photos`` 면(패널 '사진 · 그림 읽기'가 끔이 아님) '고침' · '직접 답' 사례의
  차례가 읽은 손님 사진 설명(:func:`.image_summaries.summaries_by_turn` — 차례 번호로 잇는다, 한 번에 읽음)을 사례마다
  :data:`~.brain_cases.MAX_PHOTO_NOTES` 줄까지 붙인다 — 비슷한 사례부터, 덧붙은 글 합 :data:`~.brain_cases.EXTRA_LIMIT` 자의
  남은 자리 안. 가림 검사가 0 이 아닌 줄은 뺀다. 고르기에는 쓰지 않는다.
- **사례에만 있는 이름(R14-3)**: 가림이 놓친 이름꼴(직함 · 맺음말 · '저는 …' 문맥의 세 글자 이름)이 사례에만 있고 지금 상담 ·
  승인 지식에는 없으면 :func:`case_only_names` 가 돌려준다 — 초안 차례가 보내기 전 검사의 '예시에만 있는 낱말'로 넘겨, 다른
  손님 · 다른 직원 이름을 새 초안에 옮기면 막힌다.
"""

from __future__ import annotations

import datetime
import logging
import re
from typing import Any, Iterable, Optional, Sequence

from sqlalchemy import func, select, text
from sqlalchemy.exc import SQLAlchemyError

from foms.persistence.main.models import CsAgentTurn, CsAgentTurnPhoto
from foms.services.cs_agent.brain_cases import (
    CONTEXT_CASE_LINES, CONTEXT_LIMIT, CONTEXT_LINE_LIMIT, DETAIL_LIMIT, EXTRA_LIMIT, MAX_CASES, MAX_PHOTO_NOTES,
    PHOTO_NOTE_LIMIT, REASON_LABELS, CaseItem, extra_chars,
)
from foms.services.cs_agent.case_meaning import meaning_case_ids, merge_ranks
from foms.services.cs_agent.case_memory import LEARNING_OUTCOMES, OUTCOME_DIRECT, OUTCOME_EDITED, masked_join
from foms.services.cs_agent.drafting_read import FILE_NOTE, ChatLine
from foms.services.cs_agent.image_summaries import summaries_by_turn
from foms.services.cs_agent.masking import MASK_TOKENS, leak_counts, looks_like_name

logger = logging.getLogger(__name__)

__all__ = [
    "CASE_MIN_SIMILARITY", "CASE_QUERY_MIN_CHARS", "CASE_QUESTION_LIMIT", "CASE_TEXT_LIMIT", "TRGM_BLIND", "case_only_names", "case_pair",
    "comparable_text", "current_question", "similar_cases", "similar_cases_for_question", "trim_answer", "trigram_similarity",
]

#: 비슷한 사례로 보는 가장 낮은 trgm 비슷함 — 한국어 짧은 문의는 같은 뜻이어도 0.2~0.3 이라 pg_trgm 처음 값(0.3)보다 낮춘다.
CASE_MIN_SIMILARITY = 0.2
CASE_TEXT_LIMIT = 500  # 두뇌에 싣는 사람 답 하나의 글자 상한
CASE_QUESTION_LIMIT = 200  # 두뇌에 싣는 사례 질문 하나의 글자 상한(짧게 — R14-4)
QUERY_TEXT_LIMIT = 1000  # 비슷함을 재는 지금 손님 글의 글자 상한
#: 표시 · 인사말을 뺀 지금 손님 글의 글자(빈칸 뺀) 최소 수 — 이보다 짧으면 비슷함을 잴 알맹이가 없어(첨부만 · 인사만 보낸 글)
#: 아무 사례나 걸리므로 사례를 싣지 않는다. 기존 최소 길이 상수가 없어 새로 둔다(한글 낱말 하나는 보통 2~3 자, 둘 이상이 문의다).
CASE_QUERY_MIN_CHARS = 4
CASE_POOL = 2000  # SQLite 레인이 비슷함을 재는 최근 사례 수
TRGM_PROBE = "선반 깊이"  # 한글 묶음 확인 글
TRGM_BLIND = "trgm_no_hangul"  # pg_trgm 이 한글을 못 묶는다(경고 코드)
CASES_FAILED = "cases_read_failed"  # 사례 읽기 DB 오류(경고 코드)
_CHECKED = {"trgm": False}  # 프로세스마다 한 번

# ── 비슷함(pg_trgm 과 같은 셈) ───────────────────────────────────────────
_WORD = re.compile(r"[^\W_]+")


def _trigrams(value: str) -> set[str]:
    """pg_trgm 과 같은 셈의 세 글자 묶음 — 소문자 · 글자 · 숫자 낱말마다 앞 빈칸 둘 · 뒤 빈칸 하나를 붙인다."""
    out: set[str] = set()
    for word in _WORD.findall(value.lower()):
        padded = f"  {word} "
        out.update(padded[i:i + 3] for i in range(len(padded) - 2))
    return out


def trigram_similarity(left: str, right: str) -> float:
    """pg_trgm ``similarity`` 의 파이썬 대체 — 겹친 세 글자 묶음 수 ÷ 합친 묶음 수(0~1). 묶음이 없으면 0."""
    a, b = _trigrams(left or ""), _trigrams(right or "")
    return len(a & b) / len(a | b) if a and b else 0.0


#: 비슷함을 잴 때 뺄 것 — 첨부 표시 · 가림 표시(``[이름]`` · ``[전화]`` · ``[링크:도메인]`` 꼴, :data:`.masking.MASK_TOKENS`) · 인사말.
#: 이런 말은 사례 내용과 상관없이 거의 모든 글에 있어 겹치기만 해도 문턱을 넘는다.
_NOISE = re.compile("|".join([re.escape(FILE_NOTE),
                              *(r"\[" + re.escape(tok[1:-1] if tok.endswith("]") else tok[1:]) + r"[^\]]*\]"
                                for tok in MASK_TOKENS),
                              r"안녕하세요|안녕하십니까|반갑습니다"]))


def comparable_text(value: str) -> str:
    """비슷함을 재기 전 글 — 첨부 표시 · 가림 표시 · 인사말을 뺀다(:data:`_NOISE`)."""
    return _NOISE.sub(" ", value or "")


def current_question(lines: Sequence[ChatLine]) -> Optional[str]:
    """지금 손님 글 — 마지막 공개 직원 글 뒤 손님 글을 가려 이은 것(가림 검사를 넘은 글만, :data:`QUERY_TEXT_LIMIT` 자까지)."""
    after = max((i for i, line in enumerate(lines) if line.meta.is_answer), default=-1)
    joined = masked_join(line for line in lines[after + 1:] if line.meta.is_customer_signal)
    return joined[:QUERY_TEXT_LIMIT] if joined else None


# ── 다듬기 ───────────────────────────────────────────────────────────────
#: 앞 인사 줄(짧은 줄만) · 끝 맺음말 줄(짧은 줄만 — '… 드림' · 감사 · 작별 인사 · '담당: …' · 직함으로 끝나는 줄).
_GREETING = re.compile(r"^(?:안녕하세요|안녕하십니까|반갑습니다)")
_CLOSING = re.compile(r"(?:드림|올림)\W*$|^(?:감사합니다|감사드립니다)|좋은 하루|행복한 하루|수고하세요|"
                      r"^담당자?\s*[:：]?\s*\S+\W*$|"
                      r"(?:매니저|실장|대리|팀장|과장|주임|상담원|상담사)(?:입니다|이었습니다|였습니다)?\W*$")
_SHORT_LINE = 30


def trim_answer(answer: str) -> str:
    """사람 답에서 앞 인사 줄 · 끝 맺음말 줄을 뗀다(줄 전체가 짧은 인사 · 맺음일 때만 — 본문 줄은 남긴다)."""
    lines = [line.strip() for line in answer.replace("\r\n", "\n").split("\n") if line.strip()]
    while lines and len(lines[0]) <= _SHORT_LINE and _GREETING.search(lines[0]):
        lines.pop(0)
    while lines and len(lines[-1]) <= _SHORT_LINE and _CLOSING.search(lines[-1]):
        lines.pop()
    return "\n".join(lines)


def _trimmed(question: str, answer: str) -> Optional[tuple[str, str]]:
    """두뇌에 실을 짝 — 짧게 자르고 인사 · 맺음말을 떼고 가림 검사를 다시 넘은 것만. 남는 답 글(파일 표시 말고)이 없으면 ``None``."""
    answer = trim_answer(answer)[:CASE_TEXT_LIMIT].strip()
    pair = (question[:CASE_QUESTION_LIMIT].strip(), answer)
    if not answer.replace(FILE_NOTE, "").strip():
        return None
    return pair if all(part and not any(leak_counts(part).values()) for part in pair) else None


#: 같은 다듬기 · 가림 검사(회사 지식 의미 찾기의 상담 사례 백필이 쓴다 — 두뇌 재료와 같은 글만 바깥 처리자에게).
case_pair = _trimmed


# ── 사례에만 있는 이름 ───────────────────────────────────────────────────
_TITLES = "님|씨|고객님|매니저|실장|대리|팀장|과장|부장|차장|주임|사원|상담원|상담사|드림|올림|앞으로|이랑|한테|에게|께"
_NAME_BEFORE_TITLE = re.compile(rf"(?<![가-힣])([가-힣]{{3}})\s?(?:{_TITLES})")
_NAME_AFTER_INTRO = re.compile(r"(?:담당자?는?|저는|제가|성함은?|이름은?)\s*[:：]?\s*([가-힣]{3})"
                               r"(?=$|[^가-힣]|요|입니다|이에요|예요|인데요|이고)")


def _names_in(value: str) -> set[str]:
    """글 속 이름꼴 — 직함 · 맺음 앞, '저는 · 담당 · 성함' 뒤의 세 글자 낱말 가운데 가림과 같은 판정으로 이름꼴인 것."""
    found = {m.group(1) for rx in (_NAME_BEFORE_TITLE, _NAME_AFTER_INTRO) for m in rx.finditer(value)}
    return {word for word in found if looks_like_name(word)}


def _case_text(item: Any) -> str:
    """사례 하나의 글 전부(질문 · 답 · 덧붙은 이유 · 사진 설명)."""
    extra = ([item.detail or "", *item.photo_notes, *item.context, *item.customer_photos]
             if isinstance(item, CaseItem) else [])
    return "\n".join([item[0], item[1], *extra])


def case_only_names(cases: Sequence[Any], known: Iterable[str]) -> tuple[str, ...]:
    """사례 글에만 있는 이름꼴 — ``known``(지금 상담 글 · 승인 지식 글)에 없는 것만, 정렬해서. 보내기 전 검사의 예시 낱말로 쓴다."""
    seen = "\n".join(known)
    names = {name for item in cases for name in _names_in(_case_text(item))}
    return tuple(sorted(name for name in names if name not in seen))


# ── 고르기 ───────────────────────────────────────────────────────────────
def _usable(brand: str, before: Optional[datetime.datetime] = None, exclude_chat: Optional[str] = None) -> tuple[Any, ...]:
    """재료가 되는 사례 줄 — 같은 브랜드 · 그대로 · 고침 · 직접 답 · 떼어 두지 않음 · 질문과 사람 답이 있음.

    ``before`` 가 있으면 그 시각보다 앞서 생긴 차례만, ``exclude_chat`` 이 있으면 그 상담의 차례는 뺀다(AI 시험 — 답이 새지
    않게). 둘 다 없으면 예전 조건 그대로다."""
    turn = CsAgentTurn
    base = (turn.brand == brand, turn.outcome.in_(LEARNING_OUTCOMES), turn.held_out.is_(False),
            turn.masked_question.isnot(None), turn.staff_reply_masked.isnot(None))
    extra: tuple[Any, ...] = ()
    if before is not None:
        if before.tzinfo is not None:  # 차례 시각 칸은 UTC 맨몸 시각이다
            before = before.astimezone(datetime.timezone.utc).replace(tzinfo=None)
        extra += (turn.created_at < before,)
    if exclude_chat is not None:
        extra += (turn.chat_id != exclude_chat,)
    return base + extra


_COLUMNS = (CsAgentTurn.id, CsAgentTurn.masked_question, CsAgentTurn.staff_reply_masked, CsAgentTurn.outcome,
            CsAgentTurn.edit_reason, CsAgentTurn.edit_detail_masked, CsAgentTurn.masked_context)
#: 앞 대화를 싣는 끝난 꼴 — 사람이 고쳤거나 직접 쓴 답(그대로 보낸 답은 AI 초안과 같아 앞 대화가 더 알려 주는 것이 적다).
CONTEXT_OUTCOMES = (OUTCOME_EDITED, OUTCOME_DIRECT)


def _pg_statement(brand: str, query: str, limit: int, before: Optional[datetime.datetime] = None,
                  exclude_chat: Optional[str] = None) -> Any:
    """PostgreSQL 사례 질의 — ``%``(trgm 문턱 — GIN 색인을 탄다)로 거르고 ``similarity`` 높은 것 · 새 사례부터."""
    score = func.similarity(CsAgentTurn.masked_question, query)
    return (select(*_COLUMNS)
            .where(*_usable(brand, before, exclude_chat), CsAgentTurn.masked_question.bool_op("%")(query))
            .order_by(score.desc(), CsAgentTurn.id.desc()).limit(limit))


def warn_if_trgm_blind(session: Any) -> None:
    """프로세스마다 한 번 — pg_trgm 이 한글 낱말을 묶지 못하면(DB 지역 설정) 경고한다(코드만, 글 없음)."""
    if _CHECKED["trgm"]:
        return
    _CHECKED["trgm"] = True
    if not session.execute(text("SELECT show_trgm(:probe)"), {"probe": TRGM_PROBE}).scalar():
        logger.warning("[CS 사례] pg_trgm 이 한글 낱말을 묶지 못해 비슷한 사례가 늘 0 건이다 — DB 지역 설정을 본다 code=%s",
                       TRGM_BLIND)


def _pg_cases(session: Any, brand: str, query: str, limit: int, before: Optional[datetime.datetime] = None,
              exclude_chat: Optional[str] = None) -> list[Any]:
    """PostgreSQL — 이 트랜잭션만 trgm 문턱을 :data:`CASE_MIN_SIMILARITY` 로 두고 :func:`_pg_statement` 로 읽는다."""
    warn_if_trgm_blind(session)
    session.execute(text("SELECT set_config('pg_trgm.similarity_threshold', :value, true)"),
                    {"value": str(CASE_MIN_SIMILARITY)})
    rows = session.execute(_pg_statement(brand, query, limit * 2, before, exclude_chat))
    # 색인은 원문 비슷함으로 거르므로, 표시 · 인사말을 뺀 글로 다시 재서 문턱 아래는 버린다(SQLite 길과 같은 셈).
    kept = [row for row in rows
            if trigram_similarity(comparable_text(row.masked_question), query) >= CASE_MIN_SIMILARITY]
    return kept[:limit]


def _py_cases(session: Any, brand: str, query: str, limit: int, before: Optional[datetime.datetime] = None,
              exclude_chat: Optional[str] = None) -> list[Any]:
    """SQLite 시험 레인 — 최근 :data:`CASE_POOL` 사례를 :func:`trigram_similarity` 로 재서 같은 문턱 · 같은 순서."""
    stmt = select(*_COLUMNS).where(*_usable(brand, before, exclude_chat)).order_by(CsAgentTurn.id.desc()).limit(CASE_POOL)
    scored = [(trigram_similarity(comparable_text(row.masked_question), query), row.id, row)
              for row in session.execute(stmt)]
    scored = sorted((item for item in scored if item[0] >= CASE_MIN_SIMILARITY), key=lambda item: (-item[0], -item[1]))
    return [row for _, _, row in scored[:limit]]


# ── 고친 까닭 · 이유 · 사진 설명(설계서 17.6.1 (d)) ───────────────────────
def _clean(text: Any, limit: int) -> Optional[str]:
    """덧붙은 글 — 자르고 가림 검사 0 일 때만(아니면 ``None`` — 그 글만 뺀다)."""
    if not isinstance(text, str) or not text.strip():
        return None
    cut = text.strip()[:limit].strip()
    return cut if cut and not any(leak_counts(cut).values()) else None


def _photo_notes(session: Any, turn_ids: Sequence[int]) -> dict[int, list[str]]:
    """차례마다 설명을 다 뽑은(``done``) 사진의 가린 설명 — 차례 번호 순, 한 번에 읽는다."""
    if not turn_ids:
        return {}
    stmt = (select(CsAgentTurnPhoto.turn_id, CsAgentTurnPhoto.desc_masked)
            .where(CsAgentTurnPhoto.turn_id.in_(list(turn_ids)), CsAgentTurnPhoto.desc_state == "done",
                   CsAgentTurnPhoto.desc_masked.isnot(None))
            .order_by(CsAgentTurnPhoto.turn_id, CsAgentTurnPhoto.seq))
    out: dict[int, list[str]] = {}
    for row in session.execute(stmt):
        out.setdefault(row.turn_id, []).append(row.desc_masked)
    return out


def _with_reason(pair: tuple[str, str], row: Any, notes: list[str], room: int) -> tuple[Any, int]:
    """'고침' 사례에 덧붙은 글을 남은 자리(``room`` 자)만큼 — (사례, 쓴 글자 수). 덧붙은 글이 없으면 짝 그대로."""
    reason = row.edit_reason if row.edit_reason in REASON_LABELS else None
    used = len(REASON_LABELS[reason]) if reason else 0
    if used > room:
        return pair, 0
    detail = _clean(row.edit_detail_masked, min(DETAIL_LIMIT, room - used))
    used += len(detail or "")
    kept: list[str] = []
    for note in notes:
        cut = _clean(note, min(PHOTO_NOTE_LIMIT, room - used)) if len(kept) < MAX_PHOTO_NOTES and room > used else None
        if cut:
            kept.append(cut)
            used += len(cut)
    if not (reason or detail or kept):
        return pair, 0
    return CaseItem(pair[0], pair[1], reason=reason, detail=detail, photo_notes=tuple(kept)), used


def _enriched(session: Any, chosen: list[tuple[tuple[str, str], Any]]) -> tuple[Any, ...]:
    """비슷한 사례부터 '고침' 사례에 덧붙은 글을 :data:`EXTRA_LIMIT` 자까지 채운다."""
    edited = [row.id for _pair, row in chosen if row.outcome == "edited"]
    notes = _photo_notes(session, edited)
    room, out = EXTRA_LIMIT, []
    for pair, row in chosen:
        if row.outcome != "edited" or room <= 0:
            out.append(pair)
            continue
        item, used = _with_reason(pair, row, notes.get(row.id, []), room)
        room -= used
        out.append(item)
    return tuple(out)


def _context_lines(value: Any, room: int) -> tuple[str, ...]:
    """적힌 앞 대화 → 최근 :data:`~.brain_cases.CONTEXT_CASE_LINES` 줄(줄마다 자르고 가림 검사 0 인 줄만, 남은 자리
    ``room`` 자 안 — 넘으면 오래된 줄부터 뺀다)."""
    if not isinstance(value, str) or room <= 0:
        return ()
    kept = [cut for line in value.splitlines() if (cut := _clean(line, CONTEXT_LINE_LIMIT))][-CONTEXT_CASE_LINES:]
    while kept and sum(len(line) for line in kept) > room:
        kept.pop(0)
    return tuple(kept)


def _with_contexts(items: Sequence[Any], rows: Sequence[Any]) -> tuple[Any, ...]:
    """'고침' · '직접 답' 사례에 앞 대화를 비슷한 사례부터 :data:`~.brain_cases.CONTEXT_LIMIT` 자까지 붙인다."""
    room, out = CONTEXT_LIMIT, []
    for item, row in zip(items, rows):
        context = _context_lines(row.masked_context, room) if row.outcome in CONTEXT_OUTCOMES else ()
        if context:
            room -= sum(len(line) for line in context)
            item = (item._replace(context=context) if isinstance(item, CaseItem)
                    else CaseItem(item[0], item[1], context=context))
        out.append(item)
    return tuple(out)


def _with_photos(session: Any, items: Sequence[Any], rows: Sequence[Any]) -> tuple[Any, ...]:
    """'고침' · '직접 답' 사례에 그 차례가 읽은 손님 사진 설명을 비슷한 사례부터 덧붙은 글 남은 자리까지 붙인다(17.11.1 의 6)."""
    found = summaries_by_turn(session, [row.id for row in rows if row.outcome in CONTEXT_OUTCOMES])
    room = EXTRA_LIMIT - sum(extra_chars(item) for item in items)
    out = []
    for item, row in zip(items, rows):
        kept: list[str] = []
        for line in found.get(row.id, []):
            cut = _clean(line.text, min(PHOTO_NOTE_LIMIT, room)) if len(kept) < MAX_PHOTO_NOTES and room > 0 else None
            if cut:
                kept.append(cut)
                room -= len(cut)
        if kept:
            item = (item._replace(customer_photos=tuple(kept)) if isinstance(item, CaseItem)
                    else CaseItem(item[0], item[1], customer_photos=tuple(kept)))
        out.append(item)
    return tuple(out)


def _with_meaning(session: Any, brand: str, query: str, rows: list[Any], limit: int,
                  now: datetime.datetime, before: Optional[datetime.datetime] = None,
                  exclude_chat: Optional[str] = None) -> list[Any]:
    """③ 뜻으로 찾은 사례를 글자 순위와 섞는다(:mod:`.case_meaning` — 못 쓰면 글자 순위 그대로). 새로 든 사례는 한 번에 읽는다."""
    ids = meaning_case_ids(session, query, usable=_usable(brand), now=now, limit=limit * 2)
    if not ids:
        return rows
    by_id = {row.id: row for row in rows}
    missing = [turn_id for turn_id in ids if turn_id not in by_id]
    if missing:
        by_id.update({row.id: row for row in session.execute(
            select(*_COLUMNS).where(CsAgentTurn.id.in_(missing), *_usable(brand, before, exclude_chat)))})
    return [by_id[turn_id] for turn_id in merge_ranks([row.id for row in rows], ids, limit) if turn_id in by_id]


def similar_cases(session: Any, brand: str, lines: Sequence[ChatLine], *, limit: int = MAX_CASES,
                  with_reasons: bool = False, with_photos: bool = False, meaning: bool = False,
                  now: Optional[datetime.datetime] = None, before: Optional[datetime.datetime] = None,
                  exclude_chat: Optional[str] = None) -> tuple[Any, ...]:
    """다음 초안 재료 — 같은 브랜드 비슷한 지난 사례 (가린 질문, 사람이 보낸 가린 답), 비슷한 것부터 ``limit`` 개까지.

    지금 손님 글(:func:`current_question`)이 없으면 빈 튜플. 다듬기(모듈 설명)를 지나 남은 사례만 돌려준다(두뇌가 실을 때
    가림 검사를 한 번 더 본다). DB 를 읽기만 한다 — 커밋은 부르는 쪽(두뇌가 곧 커밋한다). DB 오류면 되돌리고 빈 튜플.
    ``with_reasons`` 면 '고침' 사례를 :class:`~.brain_cases.CaseItem` 으로 넓힌다(모듈 설명). 앞 대화가 적힌 '고침' · '직접
    답' 사례는 스위치와 상관없이 앞 대화를 붙인다(설계서 17.2.2). ``with_photos`` 면 그 두 꼴 사례에 손님 사진 설명 줄(17.11.1).
    ``meaning`` 이고 ``now`` 가 있으면 뜻이 가까운 사례도 섞는다(:func:`_with_meaning` — 온톨로지 10절 15, 처음 끔).
    ``before`` · ``exclude_chat`` 은 AI 시험만 넘긴다 — 그 시각보다 앞선 사례만 · 그 상담(chat)의 사례는 뺀다(둘 다 비우면 예전 그대로).
    """
    return similar_cases_for_question(session, brand, current_question(lines), limit=limit, with_reasons=with_reasons,
                                      with_photos=with_photos, meaning=meaning, now=now, before=before,
                                      exclude_chat=exclude_chat)


def similar_cases_for_question(session: Any, brand: str, query: Optional[str], *, limit: int = MAX_CASES,
                               with_reasons: bool = False, with_photos: bool = False, meaning: bool = False,
                               now: Optional[datetime.datetime] = None, before: Optional[datetime.datetime] = None,
                               exclude_chat: Optional[str] = None) -> tuple[Any, ...]:
    """:func:`similar_cases` 의 몸체 — 이미 가린 손님 글(``query``)로 바로 고른다(AI 시험이 차례의 가린 질문을 그대로 넘긴다).
    ``query`` 가 비면 빈 튜플. 나머지 뜻은 :func:`similar_cases` 와 같다."""
    if not query:
        return ()
    query = query[:QUERY_TEXT_LIMIT]
    plain = comparable_text(query)
    if len("".join(plain.split())) < CASE_QUERY_MIN_CHARS:  # 첨부 · 인사만 남은 글 — 잴 알맹이가 없다
        return ()
    pick = _pg_cases if session.get_bind().dialect.name == "postgresql" else _py_cases
    try:
        rows = pick(session, brand, plain, int(limit), before, exclude_chat)
        if meaning and now is not None and rows:  # 글자로 고른 사례가 없으면 뜻만으로는 싣지 않는다(문턱 0.5 를 겨우 넘는 엉뚱한 1건)
            rows = _with_meaning(session, brand, query, rows, int(limit), now, before, exclude_chat)
        chosen = [(pair, row) for row in rows
                  if (pair := _trimmed(row.masked_question, row.staff_reply_masked)) is not None]
        items = _enriched(session, chosen) if with_reasons else tuple(pair for pair, _row in chosen)
        items = _with_contexts(items, [row for _pair, row in chosen])
        return _with_photos(session, items, [row for _pair, row in chosen]) if with_photos else items
    except SQLAlchemyError as exc:
        session.rollback()
        logger.warning("[CS 사례] 비슷한 사례를 못 읽어 사례 없이 초안을 쓴다 code=%s error=%s", CASES_FAILED,
                       type(exc).__name__)
        return ()
