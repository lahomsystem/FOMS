"""검사를 마친 초안을 저장하거나 채널톡 내부 메모로 올린다.

- 저장만: 초안 스위치가 '저장만'이거나 메모가 허용되지 않은 상담이면 가린 초안만 적는다. 메모를 올리기 바로 전에 스위치와 비상
  정지를 DB에서 다시 읽으므로, 초안을 쓰는 사이에 꺼도 메모는 올라가지 않는다.
- 메모: '올리는 중'을 먼저 커밋하고 올린 뒤 결과를 적는다. 올라갔는지 알 수 없으면 '올리는 중'으로 두고 이번 바퀴를 멈춘다.
  올리지 못했으면 실패로 적고 멈춘다. 다음에는 AI를 다시 부르지 않고 저장된 초안을 올린다.
- 막는 장치: 메모가 손님에게 보이는 상태면 초안 스위치를 끄고, 비공개인지 확인하지 못하면 '저장만'으로 바꾼다. 둘 다 관리자에게
  알리고 바퀴를 멈춘다. 다시 켜는 일은 사람이 한다.
- 한 줄 메모(`post_note`)도 같은 길로 올린다. 넘김 메모(`guard_side_memo`)는 차례 줄은 그대로 두고 막는 장치만 같이 쓴다.
- 단추와 직원 알림은 초안 메모에만 붙는다. 알림이 실패해도 초안은 그대로다.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Optional, Sequence

from sqlalchemy.exc import SQLAlchemyError

from foms.areas.assistant.service.channel_read import naive_utc
from foms.areas.assistant.service.drafting.read import memo_text
from foms.areas.assistant.service.masking.mask import MaskLeak
from foms.areas.assistant.service.memo import MEMO_BRAND, REASON_NOT_PRIVATE, SEND_PREFIX, memo_allowed
from foms.areas.assistant.service.report import desk_link, post_admin_notification
from foms.areas.assistant.service.send.reply import memo_buttons
from foms.areas.assistant.service.settings import read_settings
from foms.areas.assistant.service.turns import (
    DRAFT_MEMO,
    DRAFT_OFF,
    DRAFT_STORE,
    TurnStateError,
    draft_mode,
    mark_failed,
    mark_posted,
    mark_posting,
    mark_stored,
    read_switch,
    set_draft_mode,
)
from foms.areas.assistant.service import staff_alert

logger = logging.getLogger("foms.services.cs_agent.drafting_post")

__all__ = [
    "FAIL_SEND", "HALT_PUBLIC", "HALT_SEND_FAILED", "HALT_SEND_UNKNOWN", "HALT_UNVERIFIED", "NOTIFY_MEMO_PUBLIC",
    "NOTIFY_MEMO_UNVERIFIED", "SKIP_DRAFT_MASK_LEAK", "guard_side_memo", "is_send_failure", "memo_on", "place",
    "post_note",
]

#: 알림 유형(``notifications.notification_type``) — 감시 보고(``CS_MORNING_REPORT`` …)와 같은 ``CS_`` 줄기.
NOTIFY_MEMO_PUBLIC = "CS_MEMO_PUBLIC"
NOTIFY_MEMO_UNVERIFIED = "CS_MEMO_UNVERIFIED"
HALT_PUBLIC, HALT_UNVERIFIED = "memo_not_private", "memo_unverified"
HALT_SEND_UNKNOWN, HALT_SEND_FAILED = "memo_unknown", "memo_send_failed"
SKIP_DRAFT_MASK_LEAK = "draft_mask_leak"

#: 보내기 실패 코드 — 감싸개 이유가 ``send_`` 로 시작하지 않으면 이 코드(다시 집을 때 ``send_`` 앞말로 가른다).
FAIL_SEND, UNVERIFIED = SEND_PREFIX + "failed", "not_verified"
_ID = re.compile(r"[\x21-\x7e]{1,64}")  # 채널톡 id 꼴(차례 기록과 같다)

_ALERTS = {
    DRAFT_OFF: (NOTIFY_MEMO_PUBLIC, "AI 초안 메모가 손님에게 보였을 수 있어 초안을 껐습니다",
                "off — 메모 · 저장 모두 멈춤",
                "데스크에서 그 메모가 손님에게 보이는지 보고 지운다 · 까닭을 고친 뒤 사람이 다시 켠다"),
    DRAFT_STORE: (NOTIFY_MEMO_UNVERIFIED, "AI 초안 메모가 비공개인지 확인하지 못해 '저장만'으로 바꿨습니다",
                  "store — 메모 멈춤 · 저장만",
                  "데스크에서 그 메모가 비공개인지 본다 · 스테이징에서 봇 메모가 Open API 글 목록에 오는지 확인한 뒤 "
                  "사람이 memo 로 다시 켠다"),
}


def is_send_failure(error_code: Any) -> bool:
    """보내기 실패로 끝난 줄의 이유 코드인가(``send_`` 앞말) — 다시 집으면 두뇌 대신 저장된 초안을 다시 올린다."""
    return isinstance(error_code, str) and error_code.startswith(SEND_PREFIX)


def memo_on(ctx: Any) -> bool:
    """메모를 올려도 되는 스위치인가 — 바퀴 시작 값 · DB 에서 새로 읽은 초안 스위치가 모두 ``memo`` 이고 비상 정지가 아님."""
    return ctx.mode == DRAFT_MEMO and draft_mode(ctx.session) == DRAFT_MEMO and read_switch(ctx.session)


def post_note(ctx: Any, row: Any, chat_id: str, *, text: str) -> Optional[str]:
    """초안 없는 한 줄 메모 — 초안 메모와 같은 길('올리는 중' 먼저 커밋 · 비공개 확인 · 막는 장치). 멈출 까닭을 돌려준다."""
    return _post(ctx, row, chat_id, draft="", staff_note="", masked=None, warnings=(), text=text)


def place(ctx: Any, row: Any, chat_id: str, *, draft: str, staff_note: str, masked: str,
          warnings: Sequence[str]) -> Optional[str]:
    """검사를 마친 초안을 놓는다 — 메모 스위치 · 허용된 상담이면 메모, 아니면 저장만. 이번 바퀴를 멈출 까닭(없으면 ``None``).

    ``ctx`` 는 초안 바퀴의 재료(세션 · 지금 · 깃발 · 감싸개 · 읽기 도우미 · 요약 · ``skip``)다. 메모 직전에 초안 스위치와
    비상 정지를 DB 에서 다시 읽는다 — 바퀴 도중(두뇌를 부르는 동안 포함) 꺼졌으면(사람 · 막는 장치, R7-1 · 설계서 16.4)
    메모를 쓰지 않고 저장만 한다. 허용 목록 밖 수(``not_allowed``)는 메모가 켜진 채 목록 밖이라 저장만 한 것만 센다.
    """
    memo_ready = memo_on(ctx)
    if memo_ready and memo_allowed(chat_id):
        return _post(ctx, row, chat_id, draft=draft, staff_note=staff_note, masked=masked, warnings=warnings)
    ctx.stop.check()  # 쓰기 전
    try:
        mark_stored(row, masked_draft=masked, check_codes=warnings, now=ctx.now)
    except MaskLeak as exc:
        logger.warning("[CS 초안] 가린 초안에 개인정보 꼴이 남아 건너뜀 chat=%s counts=%s", chat_id, exc.counts)
        return ctx.skip(row, SKIP_DRAFT_MASK_LEAK)
    ctx.session.commit()
    ctx.summary.stored += 1
    ctx.summary.not_allowed += int(memo_ready)
    return None


def _post(ctx: Any, row: Any, chat_id: str, *, draft: str, staff_note: str, masked: Optional[str],
          warnings: Sequence[str], text: Optional[str] = None) -> Optional[str]:
    """메모 — '올리는 중'을 먼저 커밋 → 감싸개 → 결과 적기(R1-3). 감싸개를 부른 뒤로는 깃발과 상관없이 결과를 적는다.

    ``text`` 를 주면 초안 메모 꼴(:func:`drafting.read.memo_text`) 대신 그 글을 올린다(빠른 길의 한 줄 메모).
    """
    ctx.stop.check()  # 쓰기 전 — 깃발 뒤엔 올리기를 시작하지 않는다
    try:
        mark_posting(row, masked_draft=masked, check_codes=warnings, now=ctx.now)
    except MaskLeak as exc:
        logger.warning("[CS 초안] 가린 초안에 개인정보 꼴이 남아 건너뜀 chat=%s counts=%s", chat_id, exc.counts)
        return ctx.skip(row, SKIP_DRAFT_MASK_LEAK)
    buttons = _buttons(ctx, row, chat_id) if text is None else ()
    ctx.session.commit()  # 채널톡을 부르기 전에 '올리는 중'을 커밋한다 — 죽어도 복구 단계가 찾는다
    body = memo_text(draft, staff_note) if text is None else text
    sent = ctx.poster(chat_id, body, brand=MEMO_BRAND, reader=ctx.reader, **({"buttons": buttons} if buttons else {}))
    if sent.outcome_unknown:
        ctx.summary.unknown += 1
        logger.warning("[CS 초안] 메모가 닿았는지 모른다 — 올리는 중 그대로 · 이번 바퀴 멈춤 chat=%s", chat_id)
        return HALT_SEND_UNKNOWN
    if not sent.posted:
        code = sent.reason if is_send_failure(sent.reason) else FAIL_SEND
        mark_failed(row, error_code=code, now=ctx.now)
        ctx.session.commit()
        ctx.summary.failed += 1
        logger.warning("[CS 초안] 메모를 못 올렸다 — 이번 바퀴 멈춤 chat=%s reason=%s", chat_id, sent.reason)
        return HALT_SEND_FAILED
    message_id = sent.message_id if isinstance(sent.message_id, str) and _ID.fullmatch(sent.message_id) else None
    reason = None if sent.verified else (sent.reason or UNVERIFIED)
    guard = None if sent.verified else (DRAFT_OFF if sent.reason == REASON_NOT_PRIVATE else DRAFT_STORE)
    _record_posted(ctx, row, chat_id, message_id, reason, guard)
    ctx.summary.posted += 1
    if guard is None:
        if text is None:  # 초안 메모만 — 한 줄 메모('AI 냐' 물음)는 알리지 않는다
            _notify_staff(ctx, row, chat_id)
        return None
    ctx.summary.unverified += 1
    logger.error("[CS 초안] 메모를 올렸지만 비공개를 확인 못 했다 — 초안 스위치를 %s 로 chat=%s message=%s reason=%s",
                 guard, chat_id, message_id, reason)
    _alert(ctx, chat_id, message_id, guard, reason)
    return HALT_PUBLIC if guard == DRAFT_OFF else HALT_UNVERIFIED


def guard_side_memo(ctx: Any, chat_id: str, sent: Any) -> Optional[str]:
    """차례 줄을 바꾸지 않는 메모(건너뛴 차례의 넘김 메모 — :mod:`handoff.memo`)의 막는 장치 — 초안 메모와 같은 규칙.

    비공개로 확인됐으면 일 0(``None``). 공개로 확인 → 초안 스위치 ``off``, 확인 못 함 → ``store`` 를 쓰고 커밋 → 관리자 알림 →
    이번 바퀴를 멈출 까닭(R7-1 · R7-2). 스위치를 못 쓰면(DB 오류) 올린다 — 공개였을 수 있는 메모 뒤에 켜진 채 남지 않게.
    """
    if sent.verified:
        return None
    message_id = sent.message_id if isinstance(sent.message_id, str) and _ID.fullmatch(sent.message_id) else None
    reason = sent.reason or UNVERIFIED
    guard = DRAFT_OFF if sent.reason == REASON_NOT_PRIVATE else DRAFT_STORE
    set_draft_mode(ctx.session, guard, reason=reason, now=ctx.now)
    ctx.session.commit()
    ctx.summary.unverified += 1
    logger.error("[CS 초안] 넘김 메모를 올렸지만 비공개를 확인 못 했다 — 초안 스위치를 %s 로 chat=%s message=%s reason=%s",
                 guard, chat_id, message_id, reason)
    _alert(ctx, chat_id, message_id, guard, reason)
    return HALT_PUBLIC if guard == DRAFT_OFF else HALT_UNVERIFIED


def _buttons(ctx: Any, row: Any, chat_id: str) -> tuple[Any, ...]:
    """초안 메모의 [보내기] · [수정하기] 단추(관리 화면 버튼 스위치가 켜졌을 때만 — 처음 끔, 플랜 C10-3). 여는 곳(링크 · 채널톡
    안 작은 창 — 설계서 17.2.2)은 관리 화면 칸을 따른다."""
    cfg = read_settings(ctx.session, log=False)
    if not cfg.get("send_buttons_enabled"):
        return ()
    return memo_buttons(row.id, chat_id, path=cfg.get("send_button_path"))


def _notify_staff(ctx: Any, row: Any, chat_id: str) -> None:
    """상담 직원 알림(관리 화면 스위치 · 구독한 사람만 — :mod:`.staff_alert`). 실패해도 초안 차례는 그대로다(기록만)."""
    try:
        staff_alert.notify_draft_ready(ctx.session, turn_id=row.id, brand=MEMO_BRAND, chat_id=chat_id, now=ctx.now)
    except Exception as exc:  # noqa: BLE001 — 알림(DB · 푸시 큐)은 덤이다 — 어떤 실패도 초안 바퀴를 멈추지 않는다(로그는 남긴다)
        ctx.session.rollback()
        logger.warning("[CS 초안] 상담 직원 알림을 못 남겼다 — 초안 메모는 그대로 chat=%s err=%s", chat_id,
                       type(exc).__name__)


def _record_posted(ctx: Any, row: Any, chat_id: str, message_id: Optional[str], reason: Optional[str],
                   guard: Optional[str]) -> None:
    """올림 기록과 막는 장치(초안 스위치)를 한 트랜잭션에 쓰고 커밋한다. 기록을 못 적으면(그사이 바뀜 · DB 오류) 막는 장치만
    따로 쓴다 — 공개로 보였을 수 있는 메모 뒤에 스위치가 켜진 채 남으면 안 된다."""
    try:
        mark_posted(row, memo_message_id=message_id, error_code=reason, now=ctx.now)
        if guard is not None:
            set_draft_mode(ctx.session, guard, reason=reason, now=ctx.now)
        ctx.session.commit()
        return
    except (TurnStateError, SQLAlchemyError):
        ctx.session.rollback()
        if guard is None:
            raise
    logger.error("[CS 초안] 올림 기록을 못 적었다 — 초안 스위치만 따로 바꾼다 chat=%s mode=%s", chat_id, guard)
    set_draft_mode(ctx.session, guard, reason=reason, now=ctx.now)
    ctx.session.commit()


def _alert(ctx: Any, chat_id: str, message_id: Optional[str], guard: str, reason: Optional[str]) -> None:
    """관리자 앱 안 알림 1건(감시 보고와 같은 길). 실패해도 스위치는 이미 바뀌었다 — 오류만 남긴다."""
    kind, title, switch_line, todo = _ALERTS[guard]
    message = "\n".join((f"[상담] {desk_link(MEMO_BRAND, chat_id)}", f"[메모 id] {message_id or '없음'}",
                         f"[까닭] {reason}", f"[초안 스위치] {switch_line}", f"[할 일] {todo}"))
    try:
        post_admin_notification(ctx.session, kind=kind, title=title, message=message, now=naive_utc(ctx.now))
        ctx.session.commit()
    except SQLAlchemyError:
        ctx.session.rollback()
        logger.error("[CS 초안] 관리자 알림을 못 남겼다 — 초안 스위치는 이미 바꿨다 chat=%s kind=%s", chat_id, kind)
