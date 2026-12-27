"""주문을 올리기 전에 고객에게 보낼 알림을 준비하고 보낸 것을 적는다."""

from __future__ import annotations

import datetime
import logging
from typing import Any

from foms.areas.order_new.queries.send import load_draft
from foms.areas.order_new.service.draft_payload import (
    draft_flags,
    draft_load_date,
    draft_payload_to_structured,
)
from foms.areas.order_new.service.drafts import (
    SEND_KIND_ALIMTALK,
    SEND_KIND_CHANNEL_MEASURE,
    OrderDraftNotFoundError,
    record_draft_send,
)
from foms.areas.order_rules.service.construction_type import PARTNER_CONSTRUCTION_TYPE
from foms.core.auth import log_access
from foms.core.db import get_db
from foms.services.audit_message_display import describe_action
from foms.services.channel_client import is_configured as channel_is_configured
from foms.services.channel_draft_push import (
    collect_draft_measure_files,
    push_measure_room_for_draft,
)
from foms.services.datetime_kst import now_utc_naive
from foms.services.kakao_alimtalk import (
    build_draft_dedupe_key,
    build_draft_history_entry,
    build_draft_schedule_signature,
    draft_ineligible_reason,
    is_configured as alimtalk_is_configured,
    send_alimtalk_for_sd,
)
from models import OrderDraft, User

logger = logging.getLogger("foms.api.erp_order_draft_send")  # 운영 기록에 남는 이름을 옛것과 같게 둔다

#: 초안으로 안내를 보낼 수 있는 권한. 초안 저장 · PC 에서 손으로 보내기와 같다(VIEWER 는 못 보낸다).
SEND_ROLES = ["ADMIN", "MANAGER", "STAFF"]

#: 재전송 변경 메모 길이 규칙 — PC 채널톡 수동 푸쉬와 같은 값
#: (``channel_integration._MIN_CHANGE_NOTE_LEN`` / ``_MAX_CHANGE_NOTE_LEN``).
_MIN_CHANGE_NOTE_LEN = 1
_MAX_CHANGE_NOTE_LEN = 500

#: 재전송 변경 이력 보존 개수 — PC ``_PUSH_CHANGE_LOG_CAP`` 과 같은 값.
_PUSH_CHANGE_LOG_CAP = 20

#: 같은 초안·같은 종류의 발송이 이 시간(초) 안에 또 들어오면 중복 요청으로 본다.
#: 줄 잠금은 한 번에 하나씩 보내게 할 뿐, 기다리던 뒤 요청이 그대로 또 보내는 것은 못 막는다.
#: 사람이 일부러 다시 보낼 때는 이력을 보고 누르니 이 시간이 지나고, 두 번 누른 것은 이 안에 걸린다.
_DUPLICATE_SEND_WINDOW_SECONDS = 10


# ---------------------------------------------------------------------------
# 공통 헬퍼
# ---------------------------------------------------------------------------
def answer_envelope(data: Any, error: str | None, status: int = 200) -> tuple[dict[str, Any], int]:
    """답 본문 ``{success, data, error}`` 와 상태 번호."""
    return {"success": error is None, "data": data, "error": error}, status


def draft_structured(row: OrderDraft) -> dict[str, Any]:
    """초안 payload 를 주문 자료(structured_data)로 바꾼다. 초안을 주문으로 올릴 때와 같은 함수를 쓴다."""
    payload = row.payload if isinstance(row.payload, dict) else {}
    data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
    return draft_payload_to_structured(data)


def draft_partner_load_date(row: OrderDraft) -> str:
    """협력사 지방주문 초안의 상차일(PUSH 본문의 ``상차일`` 줄). 아니면 빈 문자열."""
    payload = row.payload if isinstance(row.payload, dict) else {}
    data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
    flags = draft_flags(data)
    if flags.get("regional_construction_type") != PARTNER_CONSTRUCTION_TYPE:
        return ""
    return draft_load_date(data, flags)


def _send_history(row: OrderDraft) -> dict[str, Any]:
    """행의 발송 이력 dict(없으면 빈 dict)."""
    return row.send_history if isinstance(row.send_history, dict) else {}


def last_entry(row: OrderDraft, kind: str) -> dict[str, Any] | None:
    """종류별 마지막 발송 이력 1건(없으면 ``None``)."""
    entry = _send_history(row).get(kind)
    return entry if isinstance(entry, dict) else None


def _actor_name(uid: int | None) -> str | None:
    """발송 시점의 사용자 표시명(이력·채널톡 botName 용)."""
    if uid is None:
        return None
    user = get_db().get(User, uid)
    name = getattr(user, "name", None) if user is not None else None
    return str(name) if name else None


def _parse_sent_at(raw: Any) -> datetime.datetime | None:
    """이력의 ``sent_at`` 문자열을 naive UTC datetime 으로 읽는다(못 읽으면 ``None``)."""
    if not isinstance(raw, str) or not raw.strip():
        return None
    try:
        parsed = datetime.datetime.fromisoformat(raw.strip())
    except ValueError:
        logger.warning("초안 발송 이력의 sent_at 을 읽지 못했다: %r", raw)
        return None
    if parsed.tzinfo is not None:
        return parsed.astimezone(datetime.timezone.utc).replace(tzinfo=None)
    return parsed


def _is_duplicate_send(entry: dict[str, Any] | None) -> bool:
    """직전 성공 발송이 :data:`_DUPLICATE_SEND_WINDOW_SECONDS` 안이면 중복으로 본다."""
    if not entry or entry.get("error"):
        return False
    sent_at = _parse_sent_at(entry.get("sent_at"))
    if sent_at is None:
        return False
    return (now_utc_naive() - sent_at).total_seconds() < _DUPLICATE_SEND_WINDOW_SECONDS


def _audit_draft_send(
    *,
    action: str,
    row: OrderDraft,
    uid: int | None,
    sent: bool,
    error: str | None,
    detail: dict[str, Any] | None = None,
) -> None:
    """초안으로 보낸 것 1건을 감사 기록에 남긴다(고객에게 나간 것은 나중에 찾을 수 있어야 한다).

    보낸 글은 남기지 않는다 — 고객 정보가 들어 있다. 대상은 주문이 아니므로 ``target_type='order_draft'`` + ``OrderDraft.id`` 다.

    Args:
        action: ``ALIMTALK_DRAFT_SENT`` 또는 ``CHANNEL_PUSH_DRAFT_SENT``.
        row: 대상 초안 행.
        uid: 행위자 user id.
        sent: 실제 전송 성공 여부.
        error: 실패 사유 코드(성공이면 ``None``).
        detail: 함께 남길 것(첨부 수·재전송 여부 등).
    """
    log_access(
        describe_action(
            action,
            target_label=f"주문 초안 #{row.id}",
            note=None if sent else f"실패: {error}",
        ),
        uid,
        auto_commit=False,
        action=action,
        target_type="order_draft",
        target_id=int(row.id),
        detail={"draft_key": row.draft_key, "sent": bool(sent), "error": error,
                **(detail or {})},
    )


def _validate_change_note(raw: Any, *, is_resend: bool) -> tuple[str, str | None]:
    """재전송 변경 메모를 PC 채널톡 경로와 같은 규칙(1~500자)으로 검증한다.

    Args:
        raw: 요청 body 의 ``change_note`` 원값.
        is_resend: 이미 발송 이력이 있는지.

    Returns:
        ``(정규화된 메모, 오류코드 | None)`` — 최초 발송이면 메모는 항상 빈 문자열이다.
    """
    note = str(raw or "").strip()
    if not is_resend:
        return "", None
    if len(note) < _MIN_CHANGE_NOTE_LEN:
        return "", "change_note_required"
    if len(note) > _MAX_CHANGE_NOTE_LEN:
        return "", "change_note_too_long"
    return note, None


def _build_push_entry(
    prev: dict[str, Any] | None,
    *,
    result: dict[str, Any],
    is_resend: bool,
    change_note: str,
    sent_by_name: str | None,
    sent_at: str,
) -> dict[str, Any]:
    """실측방으로 보낸 이력 한 건을 주문에 적히는 것과 같은 칸 이름으로 만든다.

    주문으로 올릴 때 이 이력을 그대로 옮겨 적으므로, 칸 이름이 다르면 주문 화면이 이력을 못 읽는다.
    첨부 번호(``attachment_ids``·``max_attachment_id``)는 초안에 아직 없으므로 넣지 않는다.

    Args:
        prev: 직전 이력(재전송 change_log 누적용).
        result: :func:`push_measure_room_for_draft` 결과.
        is_resend: 재전송 여부.
        change_note: 재전송 변경 메모.
        sent_by_name: 발송자 표시명.
        sent_at: 발송 시각 ISO 문자열.

    Returns:
        ``OrderDraft.send_history[channeltalk_push_measure_room]`` 에 적을 dict.
    """
    entry: dict[str, Any] = {
        "pushed": True,
        "message_id": result.get("message_id"),
        "group_id": result.get("group_id"),
        "sent_at": sent_at,
        "is_modified": is_resend,
    }
    if is_resend:
        change_log = list((prev or {}).get("change_log") or [])
        change_log.append({
            "at": sent_at,
            "by": sent_by_name,
            "note": change_note,
            "message_id": result.get("message_id"),
        })
        entry["change_log"] = change_log[-_PUSH_CHANGE_LOG_CAP:]
    return entry


# ---------------------------------------------------------------------------
# 보낸 뒤 이력 · 감사 기록을 남기고 커밋 (알림톡 · 채널톡이 함께 쓴다)
# ---------------------------------------------------------------------------
def _finish_send(
    db: Any,
    *,
    row: OrderDraft,
    uid: int | None,
    kind: str,
    entry: dict[str, Any],
    action: str,
    sent: bool,
    error: str | None,
    audit_detail: dict[str, Any],
    data: dict[str, Any],
) -> tuple[Any, int]:
    """발송 이력과 감사 기록을 남기고 한 번에 커밋한다.

    메시지는 이미 고객에게 나갔으므로 **이력을 못 적으면 실패로 답한다** — 조용히 넘기면
    "보냈는데 기록이 없는" 초안이 되고, 주문으로 올릴 때 넘겨줄 이력도 사라진다.

    Args:
        db: 요청 세션.
        row: 대상 초안 행.
        uid: 행위자 user id.
        kind: 이력 종류 상수.
        entry: 적을 이력 dict.
        action: 감사 action 코드.
        sent: 전송 성공 여부(감사 표기용).
        error: 전송 실패 코드(성공이면 None).
        audit_detail: 감사 detail 추가 항목.
        data: 성공 응답의 ``data``.

    Returns:
        답 본문과 상태 번호.
    """
    try:
        record_draft_send(db, draft_key=row.draft_key, user_id=int(uid), kind=kind, entry=entry)
    except (OrderDraftNotFoundError, ValueError):
        db.rollback()
        logger.exception(
            "초안 발송 이력 기록 실패 — 메시지는 이미 나갔다 (draft_key=%s, kind=%s)",
            row.draft_key, kind,
        )
        return answer_envelope({**data, "history_recorded": False}, "history_not_recorded", 500)

    _audit_draft_send(action=action, row=row, uid=uid, sent=sent, error=error,
                      detail=audit_detail)
    db.commit()
    return answer_envelope(data, error)


# ---------------------------------------------------------------------------
# 보내기
# ---------------------------------------------------------------------------
def _draft_to_send(
    uid: int, body: Any, *, configured: bool
) -> tuple[OrderDraft | None, tuple[dict[str, Any], int] | None]:
    """보낼 내 초안을 줄 잠금까지 잡아 읽는다. 보낼 수 없으면 초안 대신 거절하는 답을 준다."""
    if not configured:
        return None, answer_envelope(None, "not_configured", 503)
    row = load_draft(body.get("draft_key") or "", uid, for_update=True)
    if row is None:
        return None, answer_envelope(None, "draft_not_found", 404)
    return row, None


def send_draft_alimtalk(uid: int, body: Any) -> tuple[dict[str, Any], int]:
    """저장된 초안으로 고객에게 실측 예약 알림톡을 보낸다.

    Args:
        uid: 로그인 사용자 id.
        body: 요청 본문. ``draft_key`` 만 읽는다.
    """
    row, refused = _draft_to_send(uid, body, configured=alimtalk_is_configured())
    if refused is not None:
        return refused
    if _is_duplicate_send(last_entry(row, SEND_KIND_ALIMTALK)):
        return answer_envelope(None, "duplicate_request", 409)

    db = get_db()
    sd = draft_structured(row)
    reason = draft_ineligible_reason(sd)
    if reason is not None:
        # 보내지 않았으므로 이력에는 적지 않는다(주문으로 올릴 때 없던 실패가 따라간다).
        _audit_draft_send(action="ALIMTALK_DRAFT_SENT", row=row, uid=uid,
                          sent=False, error=reason, detail={"template": "measure"})
        db.commit()
        return answer_envelope({"sent": False, "error": reason, "message_id": None,
                          "last": last_entry(row, SEND_KIND_ALIMTALK)}, reason)

    entry, sent = _send_alimtalk(row, sd, uid)
    return _finish_send(
        db, row=row, uid=uid, kind=SEND_KIND_ALIMTALK, entry=entry,
        action="ALIMTALK_DRAFT_SENT", sent=sent["sent"], error=sent["error"],
        audit_detail={"template": "measure"},
        data={**sent, "last": entry},
    )


def _send_alimtalk(row: OrderDraft, sd: dict[str, Any], uid: int) -> tuple[dict[str, Any], dict[str, Any]]:
    """알림톡을 보내고 ``(적을 이력, 보낸 결과)`` 를 준다."""
    dedupe_key = build_draft_dedupe_key(row.draft_key)
    result = send_alimtalk_for_sd(sd, sent_by=uid, dedupe_key=dedupe_key)
    entry = build_draft_history_entry(
        dedupe_key=dedupe_key,
        message_id=result.get("message_id"),
        error=result.get("error"),
        sent_by=uid,
        sent_by_name=_actor_name(uid),
        draft_schedule=build_draft_schedule_signature(sd),
    )
    return entry, {"sent": bool(result.get("sent")), "error": result.get("error"),
                   "message_id": result.get("message_id")}


#: 실측방으로 보내지 못한 까닭 → 상태 번호(PC 에서 손으로 보낼 때와 같은 뜻).
_PUSH_ERROR_STATUS = {
    "not_configured": 503,
    "group_missing": 503,
    "group_retired": 410,
    "send_failed": 502,
    "not_sent": 502,
}


def push_draft_to_measure_room(uid: int, body: Any) -> tuple[dict[str, Any], int]:
    """저장된 초안의 글과 첨부를 채널톡 실측방으로 보낸다.

    Args:
        uid: 로그인 사용자 id.
        body: 요청 본문. ``draft_key`` 와 다시 보낼 때의 ``change_note`` 를 읽는다.
    """
    row, refused = _draft_to_send(uid, body, configured=channel_is_configured())
    if refused is not None:
        return refused

    prev = last_entry(row, SEND_KIND_CHANNEL_MEASURE)
    is_resend = bool(prev and prev.get("pushed"))
    change_note, note_error = _validate_change_note(body.get("change_note"), is_resend=is_resend)
    if note_error is not None:
        return answer_envelope(None, note_error, 400)
    if _is_duplicate_send(prev):
        return answer_envelope(None, "duplicate_request", 409)

    sent_by_name = _actor_name(uid)
    result = push_measure_room_for_draft(
        sd=draft_structured(row),
        files=collect_draft_measure_files(row.payload),
        user_id=uid,
        user_name=sent_by_name,
        change_note=change_note,
        load_date=draft_partner_load_date(row),
    )
    if not result.get("sent"):
        return _push_failed(row, uid, str(result.get("error") or "send_failed"), is_resend=is_resend)

    entry = _build_push_entry(
        prev, result=result, is_resend=is_resend, change_note=change_note,
        sent_by_name=sent_by_name, sent_at=now_utc_naive().isoformat(),
    )
    files_count = result.get("files_count")
    return _finish_send(
        get_db(), row=row, uid=uid, kind=SEND_KIND_CHANNEL_MEASURE, entry=entry,
        action="CHANNEL_PUSH_DRAFT_SENT", sent=True, error=None,
        audit_detail={"push_kind": "measure_room", "is_resend": is_resend, "files_count": files_count},
        data={"sent": True, "error": None, "files_count": files_count, "last": entry},
    )


def _push_failed(row: OrderDraft, uid: int, error: str, *, is_resend: bool) -> tuple[dict[str, Any], int]:
    """못 보낸 것을 감사 기록에만 남긴다. 이력에는 보낸 것만 적는다(PC 와 같다)."""
    _audit_draft_send(action="CHANNEL_PUSH_DRAFT_SENT", row=row, uid=uid,
                      sent=False, error=error,
                      detail={"push_kind": "measure_room", "is_resend": is_resend})
    get_db().commit()
    return answer_envelope({"sent": False, "error": error, "files_count": 0},
                     error, _PUSH_ERROR_STATUS.get(error, 502))
