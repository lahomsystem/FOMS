"""주문을 올리기 전에 고객에게 보낼 알림을 준비하고 보낸 것을 적는다."""

from __future__ import annotations

import datetime
import logging
from typing import Any

from flask import jsonify, session

from foms.areas.order_new.service.draft_payload import _draft_flags, _draft_load_date, _draft_payload_to_structured
from foms.areas.order_new.service.drafts import OrderDraftNotFoundError, record_draft_send
from foms.core.auth import log_access
from foms.core.db import get_db
from foms.services.audit_message_display import describe_action
from foms.services.datetime_kst import now_utc_naive
from foms.services.feature_flags import wizard_new_order_enabled
from foms.services.orders.construction_type import PARTNER_CONSTRUCTION_TYPE
from models import OrderDraft, User

logger = logging.getLogger(__name__)

#: 초안 발송 권한. ``erp_order_draft`` · PC 수동 발송과 같은 집합(VIEWER 제외).
_SEND_ROLES = ["ADMIN", "MANAGER", "STAFF"]

#: 재전송 변경 메모 길이 규칙 — PC 채널톡 수동 푸쉬와 같은 값
#: (``channel_integration._MIN_CHANGE_NOTE_LEN`` / ``_MAX_CHANGE_NOTE_LEN``).
_MIN_CHANGE_NOTE_LEN = 1
_MAX_CHANGE_NOTE_LEN = 500

#: 재전송 변경 이력 보존 개수 — PC ``_PUSH_CHANGE_LOG_CAP`` 과 같은 값.
_PUSH_CHANGE_LOG_CAP = 20

#: 같은 초안·같은 종류의 발송이 이 시간(초) 안에 또 들어오면 중복 요청으로 본다.
#: 전송 자체는 행 잠금으로 직렬화되지만, 직렬화만으로는 두 번 나가는 것을 못 막는다
#: (뒤 요청이 앞 요청을 기다렸다가 그대로 또 보낸다). 사람의 의도적 재발송은 이력을
#: 확인하고 누르므로 이 창을 넘고, 더블클릭·재시도 폭주는 이 안에서 걸린다.
_DUPLICATE_SEND_WINDOW_SECONDS = 10


# ---------------------------------------------------------------------------
# 공통 헬퍼
# ---------------------------------------------------------------------------
def _user_id() -> int | None:
    """세션의 로그인 사용자 id(없으면 ``None``)."""
    raw = session.get("user_id")
    return int(raw) if raw is not None else None


def _require_wizard() -> tuple[Any, int] | None:
    """마법사 게이트(``erp_order_draft._require_wizard`` 와 동일 기준)."""
    if not wizard_new_order_enabled(_user_id()):
        return jsonify({"success": False, "data": None, "error": "WIZARD_DISABLED"}), 403
    return None


def _envelope(data: Any, error: str | None, status: int = 200) -> tuple[Any, int]:
    """프로젝트 표준 응답 ``{success, data, error}``."""
    return jsonify({"success": error is None, "data": data, "error": error}), status


def _draft_structured(row: OrderDraft) -> dict[str, Any]:
    """초안 payload 를 정식 structured_data 로 변환한다(제출 경로와 같은 변환기)."""
    payload = row.payload if isinstance(row.payload, dict) else {}
    data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
    return _draft_payload_to_structured(data)


def _draft_partner_load_date(row: OrderDraft) -> str:
    """협력사 지방주문 초안의 상차일(PUSH 본문의 ``상차일`` 줄). 아니면 빈 문자열."""
    payload = row.payload if isinstance(row.payload, dict) else {}
    data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
    flags = _draft_flags(data)
    if flags.get("regional_construction_type") != PARTNER_CONSTRUCTION_TYPE:
        return ""
    return _draft_load_date(data, flags)


def _send_history(row: OrderDraft) -> dict[str, Any]:
    """행의 발송 이력 dict(없으면 빈 dict)."""
    return row.send_history if isinstance(row.send_history, dict) else {}


def _last_entry(row: OrderDraft, kind: str) -> dict[str, Any] | None:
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
    """초안 발송 1건을 구조화 감사로 남긴다(고객에게 나간 것은 추적 가능해야 한다).

    본문은 남기지 않는다 — 치환 텍스트·변환 텍스트에는 고객 정보가 섞인다(원장 PII 최소화).
    대상은 주문이 아니므로 ``target_type='order_draft'`` + ``OrderDraft.id`` 다.

    Args:
        action: ``ALIMTALK_DRAFT_SENT`` 또는 ``CHANNEL_PUSH_DRAFT_SENT``.
        row: 대상 초안 행.
        uid: 행위자 user id.
        sent: 실제 전송 성공 여부.
        error: 실패 사유 코드(성공이면 ``None``).
        detail: 추가 구조화 정보(첨부 수·재전송 여부 등).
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
    """실측방 PUSH 이력 entry 를 **주문 정본과 같은 키**로 조립한다.

    키 집합은 ``channel_integration._record_push_metadata`` 가 쓰는 것과 같다 — 승계가
    무변환 복사이므로 여기서 이름이 갈리면 등록 후 화면이 이력을 못 읽는다. 첨부 id 축
    (``attachment_ids``·``max_attachment_id``)은 초안에 ``OrderAttachment`` 행이 아직
    없으므로 넣지 않는다(등록 시 새 id 로 처음 계산되는 것이 옳다).

    Args:
        prev: 직전 이력(재전송 change_log 누적용).
        result: :func:`push_measure_room_for_draft` 결과.
        is_resend: 재전송 여부.
        change_note: 재전송 변경 메모.
        sent_by_name: 발송자 표시명.
        sent_at: 발송 시각 ISO 문자열.

    Returns:
        ``OrderDraft.send_history[channeltalk_push_measure_room]`` 에 굳힐 dict.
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
# 이력 기록 + 감사 + 커밋 (두 발송 경로 공통 꼬리)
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
    """발송 이력을 굳히고 감사를 남긴 뒤 한 트랜잭션으로 커밋한다.

    메시지는 이미 고객에게 나갔으므로 **이력 기록 실패를 삼키지 않는다** — 조용히 넘기면
    "보냈는데 기록이 없는" 초안이 되고, 등록 시 승계할 것도 사라진다.

    Args:
        db: 요청 세션.
        row: 대상 초안 행.
        uid: 행위자 user id.
        kind: 이력 종류 상수.
        entry: 굳힐 이력 dict.
        action: 감사 action 코드.
        sent: 전송 성공 여부(감사 표기용).
        error: 전송 실패 코드(성공이면 None).
        audit_detail: 감사 detail 추가 항목.
        data: 성공 응답의 ``data``.

    Returns:
        표준 envelope 응답.
    """
    try:
        record_draft_send(db, draft_key=row.draft_key, user_id=int(uid), kind=kind, entry=entry)
    except (OrderDraftNotFoundError, ValueError):
        db.rollback()
        logger.exception(
            "초안 발송 이력 기록 실패 — 메시지는 이미 나갔다 (draft_key=%s, kind=%s)",
            row.draft_key, kind,
        )
        return _envelope({**data, "history_recorded": False}, "history_not_recorded", 500)

    _audit_draft_send(action=action, row=row, uid=uid, sent=sent, error=error,
                      detail=audit_detail)
    db.commit()
    return _envelope(data, error)
