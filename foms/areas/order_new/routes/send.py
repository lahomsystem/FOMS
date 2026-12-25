"""알림톡 · 채널톡을 미리 보고 보내는 주소."""

from __future__ import annotations

from typing import Any

from flask import request

from foms.areas.order_new.queries.send import _load_draft
from foms.areas.order_new.service.drafts import SEND_KIND_ALIMTALK, SEND_KIND_CHANNEL_MEASURE
from foms.areas.order_new.service.send import (
    _SEND_ROLES,
    _actor_name,
    _audit_draft_send,
    _build_push_entry,
    _draft_partner_load_date,
    _draft_structured,
    _envelope,
    _finish_send,
    _is_duplicate_send,
    _last_entry,
    _require_wizard,
    _user_id,
    _validate_change_note,
)
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.channel_client import is_configured as channel_is_configured
from foms.services.channel_draft_push import collect_draft_measure_files, push_measure_room_for_draft
from foms.services.channel_measure_message import build_measure_push_text
from foms.services.datetime_kst import now_utc_naive
from foms.services.kakao_alimtalk import (
    build_draft_dedupe_key,
    build_draft_history_entry,
    build_draft_schedule_signature,
    draft_ineligible_reason,
    is_configured as alimtalk_is_configured,
    render_preview,
    send_alimtalk_for_sd,
)
from foms.web.auth import role_required


# ---------------------------------------------------------------------------
# 알림톡(실측 예약 안내)
# ---------------------------------------------------------------------------
@login_required
@role_required(_SEND_ROLES)
def api_draft_alimtalk_preview() -> tuple[Any, int]:
    """초안 알림톡 미리보기(서버 렌더 + 자격 판정 + 마지막 이력).

    Returns:
        ``data = {'text', 'eligible', 'ineligible_reason', 'last', 'configured'}``.
        미자격이어도 사유 확인용으로 ``text`` 를 함께 준다(주문 경로와 같은 계약).
    """
    blocked = _require_wizard()
    if blocked is not None:
        return blocked
    uid = _user_id()
    if uid is None:
        return _envelope(None, "unauthorized", 401)

    row = _load_draft(request.args.get("draft_key") or "", uid)
    if row is None:
        return _envelope(None, "draft_not_found", 404)

    sd = _draft_structured(row)
    reason = draft_ineligible_reason(sd)
    return _envelope({
        "text": render_preview(sd),
        "eligible": reason is None,
        "ineligible_reason": reason,
        "last": _last_entry(row, SEND_KIND_ALIMTALK),
        "configured": alimtalk_is_configured(),
    }, None)


@login_required
@role_required(_SEND_ROLES)
def api_draft_alimtalk_send() -> tuple[Any, int]:
    """초안 알림톡 발송(요청 body 는 ``draft_key`` 만 읽는다).

    Returns:
        ``data = {'sent', 'error', 'message_id', 'last'}``. 전송 실패(벤더 오류·미자격)는
        200 + ``error`` 코드다. 서버 미설정 503, 초안 없음 404, 중복 요청 409.
    """
    blocked = _require_wizard()
    if blocked is not None:
        return blocked
    uid = _user_id()
    if uid is None:
        return _envelope(None, "unauthorized", 401)

    body = request.get_json(silent=True) or {}
    if not alimtalk_is_configured():
        return _envelope(None, "not_configured", 503)

    db = get_db()
    row = _load_draft(body.get("draft_key") or "", uid, for_update=True)
    if row is None:
        return _envelope(None, "draft_not_found", 404)
    if _is_duplicate_send(_last_entry(row, SEND_KIND_ALIMTALK)):
        return _envelope(None, "duplicate_request", 409)

    sd = _draft_structured(row)
    reason = draft_ineligible_reason(sd)
    if reason is not None:
        # 발송 시도가 없었으므로 이력에는 남기지 않는다(승계 시 가짜 실패 이력이 된다).
        _audit_draft_send(action="ALIMTALK_DRAFT_SENT", row=row, uid=uid,
                          sent=False, error=reason, detail={"template": "measure"})
        db.commit()
        return _envelope({"sent": False, "error": reason, "message_id": None,
                          "last": _last_entry(row, SEND_KIND_ALIMTALK)}, reason)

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
    return _finish_send(
        db, row=row, uid=uid, kind=SEND_KIND_ALIMTALK, entry=entry,
        action="ALIMTALK_DRAFT_SENT",
        sent=bool(result.get("sent")), error=result.get("error"),
        audit_detail={"template": "measure"},
        data={"sent": bool(result.get("sent")), "error": result.get("error"),
              "message_id": result.get("message_id"), "last": entry},
    )


# ---------------------------------------------------------------------------
# 실측방 채널톡 PUSH
# ---------------------------------------------------------------------------
@login_required
@role_required(_SEND_ROLES)
def api_draft_channel_push_preview() -> tuple[Any, int]:
    """초안 실측 PUSH 미리보기(서버 조립 본문 + 첨부 수 + 마지막 이력).

    Returns:
        ``data = {'text', 'files_count', 'last', 'configured'}``.
    """
    blocked = _require_wizard()
    if blocked is not None:
        return blocked
    uid = _user_id()
    if uid is None:
        return _envelope(None, "unauthorized", 401)

    row = _load_draft(request.args.get("draft_key") or "", uid)
    if row is None:
        return _envelope(None, "draft_not_found", 404)

    return _envelope({
        "text": build_measure_push_text(_draft_structured(row), load_date=_draft_partner_load_date(row)),
        "files_count": len(collect_draft_measure_files(row.payload)),
        "last": _last_entry(row, SEND_KIND_CHANNEL_MEASURE),
        "configured": channel_is_configured(),
    }, None)


#: 실측 PUSH 실패 코드 → HTTP 상태(PC 수동 푸쉬 응답 규약과 같은 뜻).
_PUSH_ERROR_STATUS = {
    "not_configured": 503,
    "group_missing": 503,
    "group_retired": 410,
    "send_failed": 502,
    "not_sent": 502,
}


@login_required
@role_required(_SEND_ROLES)
def api_draft_channel_push_send() -> tuple[Any, int]:
    """초안 실측 PUSH 발송(본문·첨부 모두 서버가 저장된 초안으로 재조립).

    Returns:
        성공 시 ``data = {'sent', 'files_count', 'last'}``. 실패는
        :data:`_PUSH_ERROR_STATUS` 의 상태 코드 + ``error``. 초안 없음 404,
        재전송 메모 누락 400, 중복 요청 409.
    """
    blocked = _require_wizard()
    if blocked is not None:
        return blocked
    uid = _user_id()
    if uid is None:
        return _envelope(None, "unauthorized", 401)

    body = request.get_json(silent=True) or {}
    if not channel_is_configured():
        return _envelope(None, "not_configured", 503)

    db = get_db()
    row = _load_draft(body.get("draft_key") or "", uid, for_update=True)
    if row is None:
        return _envelope(None, "draft_not_found", 404)

    prev = _last_entry(row, SEND_KIND_CHANNEL_MEASURE)
    is_resend = bool(prev and prev.get("pushed"))
    change_note, note_error = _validate_change_note(body.get("change_note"), is_resend=is_resend)
    if note_error is not None:
        return _envelope(None, note_error, 400)
    if _is_duplicate_send(prev):
        return _envelope(None, "duplicate_request", 409)

    sent_by_name = _actor_name(uid)
    result = push_measure_room_for_draft(
        sd=_draft_structured(row),
        files=collect_draft_measure_files(row.payload),
        user_id=uid,
        user_name=sent_by_name,
        change_note=change_note,
        load_date=_draft_partner_load_date(row),
    )
    if not result.get("sent"):
        error = str(result.get("error") or "send_failed")
        # 전송이 안 됐으므로 이력은 남기지 않는다(PC 경로와 같다 — 이력은 전송 성공의 기록).
        _audit_draft_send(action="CHANNEL_PUSH_DRAFT_SENT", row=row, uid=uid,
                          sent=False, error=error,
                          detail={"push_kind": "measure_room", "is_resend": is_resend})
        db.commit()
        return _envelope({"sent": False, "error": error, "files_count": 0},
                         error, _PUSH_ERROR_STATUS.get(error, 502))

    entry = _build_push_entry(
        prev, result=result, is_resend=is_resend, change_note=change_note,
        sent_by_name=sent_by_name, sent_at=now_utc_naive().isoformat(),
    )
    return _finish_send(
        db, row=row, uid=uid, kind=SEND_KIND_CHANNEL_MEASURE, entry=entry,
        action="CHANNEL_PUSH_DRAFT_SENT", sent=True, error=None,
        audit_detail={"push_kind": "measure_room", "is_resend": is_resend,
                      "files_count": result.get("files_count")},
        data={"sent": True, "error": None, "files_count": result.get("files_count"),
              "last": entry},
    )
