"""지방 주문 도면 자동 보내기 — 판단 · 관리자 물음 · 관리자 알림 · 대시보드 표시값.

설계서 ``docs/specs/2026-12-06-regional-drawing-auto-share_SPEC.md``. 도면팀이 지방 주문의 도면을 처음 넘기면
고객에게 도면+계약서 알림톡을 저절로 보내고, 처음이 아닌 도면이나 직원이 직접 올린 도면은 관리자에게 보낼지 묻는다.

- 스위치: ``SystemSetting`` ``regional_auto_share``(기본 꺼짐). 꺼지면 저절로 보내기와 물음 만들기가 모두 멈춘다.
- 물음 상태는 주문 JSONB 에 쓰지 않고 ``OrderEvent`` 로만 남긴다(큰 주문이 느려지는 것을 막는다).
- 갈고리(``after_*``)는 모두 **커밋 뒤** 부른다. 예외는 삼키고 기록만 한다 — 넘기기 · 업로드는 이미 끝난 일이다.
"""

from __future__ import annotations

import logging
from typing import Any, Iterable, Mapping, Optional

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from foms.services import kakao_alimtalk as ka
from foms.services.auth.partner_scope import is_partner_order
from foms.services.datetime_kst import format_datetime_kst
from foms.services.erp_permissions import _is_admin_user
from foms.services.error_logging import log_handled_exception
from foms.services.notifications import push_sender
from foms.services.notifications.recipients import fan_out_new_notification
from foms.services.orders.drawing_customer_send import drawing_round_info
from foms.services.orders.revision import lock_order_row
from foms.services.orders.share_bundle_send import (
    TRIGGERS, enqueue_auto_bundle_send, error_label, record_failure_after_rollback,
    send_bundle_alimtalk)
from models import DomainSideEffectOutbox, Notification, Order, OrderEvent, SystemSetting

logger = logging.getLogger(__name__)

SETTING_KEY = "regional_auto_share"
NOTIFICATION_TYPE = "REGIONAL_SHARE_ASK"
EVENT_ASK = "REGIONAL_SHARE_ASK"
EVENT_ASK_CLOSED = "REGIONAL_SHARE_ASK_CLOSED"
EVENT_SHARE = "SHARE_ALIMTALK"

REASON_LABELS = {
    "revision": "고친 도면 나옴",
    "append": "추가 도면 나옴",
    "manual_upload": "직접 올린 도면",
    "resend": "다시 넘긴 도면",
    "hotfix": "바로 반영 도면",
}
#: 도면팀 넘기기 창이 올리는 업로드 요청에 싣는 표지(폼 · JSON 공용). 있으면 직접 올림 물음을 만들지 않는다.
TRANSFER_UPLOAD_FIELD = "drawing_transfer_upload"
_TRUTHY = {"1", "true", "yes", "on"}
TRIGGER_LABELS = {"drawing_transfer": "도면팀 넘김", "admin_ask": "관리자 확인"}
_DIRECT_LABEL = "직접 보냄"

_ASK_MESSAGES = {
    "revision": "수정 요청 뒤 고친 도면이 들어왔습니다. 지방 주문 대시보드에서 보낼지 정해 주세요.",
    "append": "도면이 한 번 더 넘어왔습니다. 지방 주문 대시보드에서 보낼지 정해 주세요.",
    "manual_upload": "도면 칸에 파일이 올라왔습니다. 지방 주문 대시보드에서 보낼지 정해 주세요.",
    "hotfix": "생산 단계에서 도면이 바로 반영됐습니다. 지방 주문 대시보드에서 고객에게 보낼지 정해 주세요.",
    "resend": "넘기기를 취소했다가 도면을 다시 넘겼습니다. 이미 보낸 적이 있어 지방 주문 대시보드에서 보낼지 정해 주세요.",
}


def is_transfer_upload(value: Any) -> bool:
    """도면팀 넘기기 창이 올린 업로드인가(요청의 ``drawing_transfer_upload`` 참값)."""
    if isinstance(value, bool):
        return value
    return str(value or "").strip().lower() in _TRUTHY


# ── 스위치 · 대상 판정 ────────────────────────────────────────────────────

def is_enabled(db: Any) -> bool:
    """스위치가 켜졌나. 줄이 없거나 꼴이 틀리면 꺼짐. 값은 ``{"enabled": true}`` (불리언 자체도 허용)."""
    row = db.get(SystemSetting, SETTING_KEY)
    value = getattr(row, "setting_value", None) if row is not None else None
    if isinstance(value, Mapping):
        return value.get("enabled") is True
    return value is True


def _is_target(db: Any, order: Optional[Order]) -> bool:
    """스위치 켜짐 + 지방 주문 + 협력사 아님."""
    if order is None or not bool(getattr(order, "is_regional", False)) or is_partner_order(order):
        return False
    return is_enabled(db)


def _payload(event: Any) -> Mapping[str, Any]:
    value = getattr(event, "payload", None)
    return value if isinstance(value, Mapping) else {}


def _share_ask_events(db: Any, order_ids: Iterable[int]) -> tuple[list[OrderEvent], list[OrderEvent]]:
    """보냄 · 물음 · 물음 닫음 이벤트를 쿼리 한 번으로 읽어 (보냄, 물음류) 로 가른다(둘 다 최신이 앞)."""
    ids = list(order_ids)
    if not ids:
        return [], []
    rows = (
        db.query(OrderEvent)
        .filter(OrderEvent.order_id.in_(ids), OrderEvent.event_type.in_((EVENT_SHARE, EVENT_ASK, EVENT_ASK_CLOSED)))
        .order_by(OrderEvent.id.desc())
        .all()
    )
    return ([e for e in rows if e.event_type == EVENT_SHARE],
            [e for e in rows if e.event_type != EVENT_SHARE])


def _share_events(db: Any, order_ids: Iterable[int]) -> list[OrderEvent]:
    """SHARE_ALIMTALK 이벤트(최신이 앞)."""
    ids = list(order_ids)
    if not ids:
        return []
    return (
        db.query(OrderEvent)
        .filter(OrderEvent.order_id.in_(ids), OrderEvent.event_type == EVENT_SHARE)
        .order_by(OrderEvent.id.desc())
        .all()
    )


def _ask_events(db: Any, order_ids: Iterable[int]) -> list[OrderEvent]:
    """물음 · 물음 닫음 이벤트(최신이 앞)."""
    ids = list(order_ids)
    if not ids:
        return []
    return (
        db.query(OrderEvent)
        .filter(OrderEvent.order_id.in_(ids), OrderEvent.event_type.in_((EVENT_ASK, EVENT_ASK_CLOSED)))
        .order_by(OrderEvent.id.desc())
        .all()
    )


def _open_ask(ask_events: list[Any], share_events: list[Any]) -> Optional[Any]:
    """한 주문의 열린 물음 — 가장 최근 물음 뒤에 보냄 성공도 닫음도 없는 것. 두 목록은 최신이 앞."""
    latest_ask = next((e for e in ask_events if e.event_type == EVENT_ASK), None)
    if latest_ask is None:
        return None
    if any(e.id > latest_ask.id and e.event_type == EVENT_ASK_CLOSED for e in ask_events):
        return None
    if any(e.id > latest_ask.id and _payload(e).get("status") == "sent" for e in share_events):
        return None
    return latest_ask


def latest_bundle_state(db: Any, order_id: int) -> Optional[str]:
    """가장 최근 도면+계약서(bundle) 발송 이벤트의 상태(``sent`` | ``failed`` | ``in_flight``). 없으면 None."""
    for event in _share_events(db, [order_id]):
        payload = _payload(event)
        if payload.get("kind") == "bundle":
            raw = str(payload.get("status") or "")
            return raw if raw in ("sent", "failed", "in_flight") else None
    return None


def has_open_ask(db: Any, order_id: int) -> bool:
    """열린 물음이 있나."""
    return _open_ask(_ask_events(db, [order_id]), _share_events(db, [order_id])) is not None


# ── 관리자 알림 · 물음 이벤트 ─────────────────────────────────────────────

def _notify_admins(db: Any, order: Order, title: str, message: str) -> None:
    """관리자 전체에게 알림 1건 + 웹푸시(``app_expiry`` 틀). 알림 줄 실패는 올리고, 푸시 예약 실패는 기록만 한다."""
    notification = Notification(
        order_id=int(order.id), notification_type=NOTIFICATION_TYPE, target_type="ROLE", target_role="ADMIN",
        is_urgent=False, title=title[:200], message=message,
    )
    db.add(notification)
    db.flush()
    fan_out_new_notification(db, notification)
    db.commit()
    try:
        push_sender.enqueue_push_for_notification(notification.id, db=db)
    except Exception:  # noqa: BLE001 — 푸시 예약 실패가 알림 줄을 지우지 않는다
        log_handled_exception("regional share push enqueue")


def record_ask(db: Any, order: Order, reason: str, round: int, transfer_count: int) -> bool:
    """관리자에게 "보낼까요?" 를 묻는다. 이미 열린 물음이 있으면 아무것도 하지 않는다(알림도 안 보냄).

    Returns:
        새로 물음을 만들었으면 True.
    """
    order_id = int(order.id)
    # 동시 요청이 같은 물음을 두 번 만들지 않게 주문 행을 잠근 뒤 확인한다(SQLite 는 단일 쓰기라 잠금이 무시된다).
    lock_order_row(db, order_id)
    if has_open_ask(db, order_id):
        db.rollback()  # 잠금을 놓는다
        return False
    title = f"고객에게 다시 보낼까요? · {order.customer_name}({order_id})"
    db.add(OrderEvent(
        order_id=order_id, event_type=EVENT_ASK,
        payload={"reason": reason, "round": int(round), "transfer_count": int(transfer_count)},
    ))
    db.flush()
    _notify_admins(db, order, title, _ASK_MESSAGES.get(reason, _ASK_MESSAGES["revision"]))
    return True


def notify_admin_send_failed(db: Any, order: Order, error_code: Any) -> None:
    """저절로 보내다 실패했음을 관리자에게 알린다."""
    title = f"고객에게 도면을 못 보냈습니다 · {order.customer_name}({int(order.id)}) · {error_label(error_code)}"
    _notify_admins(db, order, title, "지방 주문 대시보드에서 다시 보내 주세요.")


def close_ask(db: Any, order: Order, actor_user_id: Optional[int], *, commit: bool = True) -> bool:
    """열린 물음을 닫는다([보내지 않음]). 열린 물음이 없으면 False.

    ``commit=False`` 면 이벤트를 add + flush 만 한다 — 주문 행 잠금을 쥔 채 뒤 작업과 한 트랜잭션으로 묶을 때 쓴다.
    """
    order_id = int(order.id)
    if not has_open_ask(db, order_id):
        return False
    db.add(OrderEvent(order_id=order_id, event_type=EVENT_ASK_CLOSED, payload={}, created_by_user_id=actor_user_id))
    if commit:
        db.commit()
    else:
        db.flush()
    return True


# ── 갈고리(커밋 뒤) ──────────────────────────────────────────────────────

def _already_sent_this_round(db: Any, order_id: int, round_at: str) -> bool:
    """이 회차에 보냄 성공한 SHARE_ALIMTALK(직접 보냄 포함)가 있나. 회차 표지 없는 옛 줄은 회차 밖으로 본다."""
    for event in _share_events(db, [order_id]):
        payload = _payload(event)
        if payload.get("status") == "sent" and "round_at" in payload and payload.get("round_at") == round_at:
            return True
    return False


def current_transfer_marker(order: Any) -> Optional[str]:
    """지금 유효한 최신 TRANSFER 기록의 넘긴 시각 — 넘길 때마다 달라진다. 넘긴 기록이 없으면 None.

    넘기기를 취소하면 최신 TRANSFER 가 이력에서 지워지므로, 같은 회차로 다시 넘겨도 이 값은 새로 정해진다.
    """
    sd = getattr(order, "structured_data", None)
    history = sd.get("drawing_transfer_history") if isinstance(sd, Mapping) else None
    if not isinstance(history, list):
        return None
    for entry in reversed(history):
        if isinstance(entry, Mapping) and entry.get("action") == "TRANSFER":
            stamp = str(entry.get("transferred_at") or entry.get("at") or "").strip()
            return stamp or None
    return None


def latest_transfer_is_hotfix(order: Any) -> bool:
    """가장 최근 TRANSFER 이력 줄이 생산 단계 '바로 반영'(``hotfix``)인가."""
    sd = getattr(order, "structured_data", None)
    history = sd.get("drawing_transfer_history") if isinstance(sd, Mapping) else None
    if not isinstance(history, list):
        return False
    for entry in reversed(history):
        if isinstance(entry, Mapping) and entry.get("action") == "TRANSFER":
            return entry.get("hotfix") is True
    return False


def _ever_sent_bundle(db: Any, order_id: int) -> bool:
    """이 주문에 보냄 성공한 도면+계약서(bundle) 이벤트가 한 번이라도 있나."""
    return any(
        _payload(e).get("kind") == "bundle" and _payload(e).get("status") == "sent"
        for e in _share_events(db, [order_id])
    )


def after_drawing_transfer(db: Any, order: Optional[Order]) -> None:
    """도면 넘기기 커밋 뒤 — 처음이면 저절로 보내기 예약, 아니면 관리자에게 물음. 예외는 삼킨다."""
    try:
        if not _is_target(db, order):
            return
        info = drawing_round_info(order.structured_data if isinstance(order.structured_data, dict) else {})
        if info.round <= 0:
            return
        first = info.round == 1 and info.transfer_count == 1 and not info.is_append
        if first:
            if _already_sent_this_round(db, int(order.id), info.round_at):
                return
            if latest_transfer_is_hotfix(order):
                # 생산 단계 '바로 반영' — 영업 확인 없이 최종이 되는 도면이라 저절로 보내지 않고 묻는다.
                record_ask(db, order, "hotfix", info.round, info.transfer_count)
                return
            if _ever_sent_bundle(db, int(order.id)):
                # 넘기기를 취소했다가 다시 넘긴 경우 — 이미 보낸 도면이 있으니 저절로 보내지 않고 묻는다.
                record_ask(db, order, "resend", info.round, info.transfer_count)
                return
            marker = current_transfer_marker(order) or info.round_at
            if enqueue_auto_bundle_send(db, order, round=info.round, transfer_count=info.transfer_count,
                                        trigger="drawing_transfer", transfer_marker=marker):
                db.commit()
            return
        reason = "revision" if info.round >= 2 else "append"
        record_ask(db, order, reason, info.round, info.transfer_count)
    except Exception:  # noqa: BLE001 — 끝난 넘기기를 되돌리지 않는다
        try:
            db.rollback()
        except Exception:  # noqa: BLE001
            log_handled_exception("regional auto share rollback")
        log_handled_exception("regional auto share after_drawing_transfer")


def after_drawing_upload(db: Any, order: Optional[Order], attachment_ids: Iterable[int] = ()) -> None:
    """사진 › 도면 칸 업로드 커밋 뒤 — 관리자에게 물음. 여러 장이어도 열린 물음 하나라 한 번만. 예외는 삼킨다."""
    try:
        if not _is_target(db, order):
            return
        info = drawing_round_info(order.structured_data if isinstance(order.structured_data, dict) else {})
        record_ask(db, order, "manual_upload", info.round, info.transfer_count)
    except Exception:  # noqa: BLE001 — 끝난 업로드를 되돌리지 않는다
        try:
            db.rollback()
        except Exception:  # noqa: BLE001
            log_handled_exception("regional auto share rollback")
        log_handled_exception("regional auto share after_drawing_upload")


# ── 대시보드 표시값 ──────────────────────────────────────────────────────

def _phone_tail(order: Any, payload: Optional[Mapping[str, Any]] = None) -> Optional[str]:
    """받는 번호 끝 네 자리 — 이벤트에 남은 값(``phone_tail``)이 먼저, 없으면 주문 번호."""
    saved = str((payload or {}).get("phone_tail") or "").strip()
    if saved:
        return saved
    digits = "".join(ch for ch in str(getattr(order, "phone", "") or "") if ch.isdigit())
    return digits[-4:] if len(digits) >= 4 else None


def _is_haud(order: Any) -> bool:
    sd = order.structured_data if isinstance(getattr(order, "structured_data", None), dict) else {}
    try:
        return ka.resolve_brand(sd) == "HAUD"
    except Exception:  # noqa: BLE001 — 표시값 하나가 대시보드 전체를 죽이면 안 된다
        log_handled_exception("regional share resolve_brand")
        return False


def _trigger(payload: Mapping[str, Any]) -> tuple[bool, str]:
    auto = payload.get("auto")
    trig = str(auto.get("trigger") or "") if isinstance(auto, Mapping) else ""
    return trig == "drawing_transfer", TRIGGER_LABELS.get(trig, _DIRECT_LABEL)


def _status_for(order: Any, shares: list[Any], ask_events: list[Any], is_admin: bool) -> dict[str, Any]:
    """주문 한 건의 표시값. ``shares`` · ``ask_events`` 는 그 주문 것만(최신이 앞)."""
    bundles = [e for e in shares if _payload(e).get("kind") == "bundle"]
    latest = bundles[0] if bundles else None
    state: Optional[str] = None
    if latest is not None:
        raw = str(_payload(latest).get("status") or "")
        state = raw if raw in ("sent", "failed", "in_flight") else None
    sent_events = [e for e in bundles if _payload(e).get("status") == "sent"]
    shown = latest if state else None
    payload = _payload(shown) if shown is not None else {}
    auto, label = _trigger(payload)
    ask_row = _open_ask(ask_events, shares)
    ask = None
    if ask_row is not None:
        first = sent_events[-1] if sent_events else None
        ask_payload = _payload(ask_row)
        ask = {
            "reason_label": REASON_LABELS.get(str(ask_payload.get("reason") or ""), REASON_LABELS["revision"]),
            "round": int(ask_payload.get("round") or 0),
            "first_sent_at": format_datetime_kst(first.created_at, "%m/%d %H:%M") if first is not None else None,
        }
    return {
        "state": state,
        "sent_at": format_datetime_kst(shown.created_at, "%m/%d %H:%M") if shown is not None else None,
        "auto": auto,
        "trigger_label": label,
        "phone_tail": _phone_tail(order, payload) if state else None,
        "haud": _is_haud(order) if state else False,
        "error_label": error_label(payload.get("error")) if state == "failed" else None,
        "ask": ask,
        "can_act": bool(is_admin),
    }


def build_share_status(db: Any, orders: Iterable[Any], current_user: Any) -> dict[int, dict[str, Any]]:
    """주문 묶음의 표시값 사전 ``{order_id: dict}``. 이벤트는 주문 수와 상관없이 쿼리 한 번으로 읽는다."""
    order_list = [o for o in orders if o is not None]
    ids = [int(o.id) for o in order_list]
    shares_by: dict[int, list[Any]] = {}
    asks_by: dict[int, list[Any]] = {}
    shares, asks = _share_ask_events(db, ids)
    for event in shares:
        shares_by.setdefault(int(event.order_id), []).append(event)
    for event in asks:
        asks_by.setdefault(int(event.order_id), []).append(event)
    is_admin = _is_admin_user(current_user)
    return {
        int(o.id): _status_for(o, shares_by.get(int(o.id), []), asks_by.get(int(o.id), []), is_admin)
        for o in order_list
    }


# ── 발송 워커 처리기 ──────────────────────────────────────────────────────

def _notify_failed(session, order_id: int, error_code: str) -> None:
    """관리자에게 못 보냄을 알린다. 알림 쪽이 아직 없거나 터져도 발송 결과는 그대로 둔다."""
    try:
        order = session.get(Order, order_id)
        if order is not None:
            notify_admin_send_failed(session, order, error_code)
    except Exception:  # noqa: BLE001 — 알림 실패가 발송 기록을 깨면 안 된다. 로그로 남긴다.
        logger.exception("[regional-auto-share] 관리자 알림 실패 order=%s error=%s", order_id, error_code)


def handle_regional_auto_share(row: DomainSideEffectOutbox) -> None:
    """sidefx 워커 처리기 — ``REGIONAL_AUTO_SHARE`` 행 하나를 보낸다.

    알림톡은 한 번 나가면 되돌릴 수 없으므로 발송 단계의 실패는 재시도하지 않는다(재시도가 고객에게
    같은 알림톡을 두 번 보낼 수 있다). 실패(``ok`` False)와 예외는 모두 관리자 알림으로 알린다.
    """
    session = Session.object_session(row)
    if session is None:
        raise RuntimeError(f"outbox row {row.id} is not attached to a session")
    payload = row.payload if isinstance(row.payload, dict) else {}
    try:
        order_id = int(payload["order_id"])
    except (KeyError, TypeError, ValueError):
        logger.warning("[regional-auto-share] order_id 없음 (id=%s) — 건너뜀", row.id)
        return
    trigger = str(payload.get("trigger") or "drawing_transfer")
    if trigger not in TRIGGERS or trigger == "manual":
        trigger = "drawing_transfer"
    try:
        if _guard_before_send(session, row, order_id, payload):
            return
        result = send_bundle_alimtalk(order_id, actor_user_id=None, trigger=trigger,
                                      session=session, outbox_id=int(row.id))
    except Exception:  # noqa: BLE001 — 발송 도중 예외는 재시도하지 않고 알린다(이중 발송 방지)
        session.rollback()
        logger.exception("[regional-auto-share] 발송 중 예외 order=%s", order_id)
        record_failure_after_rollback(session, order_id, trigger=trigger, error="send_exception",
                                      outbox_id=int(row.id))
        _notify_failed(session, order_id, "send_exception")
        return
    if result.get("record_error") and result["ok"]:
        logger.warning("[regional-auto-share] 보냈으나 기록 실패 order=%s — 관리자 알림 생략", order_id)
        return
    if not result["ok"]:
        logger.warning("[regional-auto-share] 못 보냄 order=%s status=%s error=%s",
                       order_id, result["status"], result["error"])
        _notify_failed(session, order_id, str(result["error"] or "unknown"))


def _own_events(session, order_id: int, outbox_id: int) -> list[OrderEvent]:
    """이 아웃박스 행으로 남긴 SHARE_ALIMTALK 이벤트(주문 이벤트 수가 적어 파이썬에서 거른다)."""
    events = (session.query(OrderEvent)
              .filter(OrderEvent.order_id == order_id, OrderEvent.event_type == "SHARE_ALIMTALK")
              .order_by(OrderEvent.id).all())
    return [e for e in events if isinstance(e.payload, dict) and e.payload.get("outbox_id") == outbox_id]


def _has_sent_bundle(session, order_id: int) -> bool:
    events = (session.query(OrderEvent)
              .filter(OrderEvent.order_id == order_id, OrderEvent.event_type == "SHARE_ALIMTALK").all())
    return any(isinstance(e.payload, dict) and e.payload.get("kind") == "bundle"
               and e.payload.get("status") == "sent" for e in events)


def _marker_changed(order: Order, payload: dict[str, Any]) -> bool:
    """예약할 때 적은 표지가 지금 값과 다른가. 표지 함수가 아직 없으면 확인하지 않는다."""
    booked = payload.get("transfer_marker")
    if booked is None:
        return False
    return current_transfer_marker(order) != booked


def _guard_before_send(session, row: DomainSideEffectOutbox, order_id: int,
                       payload: dict[str, Any]) -> bool:
    """보내기 직전 다시 확인한다. 보내지 않고 건너뛸 일이면 ``True``.

    건너뛰어도 관리자 실패 알림은 보내지 않는다. 같은 행으로 이미 나갔거나 나가던 중이면
    고객에게 다시 보내지 않는다(나가던 중이던 것은 ``unknown_after_crash`` 실패로 바꾸고 알린다).
    """
    prior = _own_events(session, order_id, int(row.id))
    if any(e.payload.get("status") == "sent" for e in prior):
        logger.info("[regional-auto-share] 이미 보냄 row=%s — 건너뜀", row.id)
        return True
    stuck = [e for e in prior if e.payload.get("status") == "in_flight"]
    if stuck:
        for e in stuck:
            e.payload = {**e.payload, "status": "failed", "error": "unknown_after_crash"}
            flag_modified(e, "payload")
        session.commit()
        logger.error("[regional-auto-share] 발송 중 멈춘 흔적 row=%s order=%s — 다시 보내지 않음",
                     row.id, order_id)
        _notify_failed(session, order_id, "unknown_after_crash")
        return True
    if prior:  # 이 행으로 이미 실패를 남겼다 — 다시 시도하지 않는다
        return True
    order = session.query(Order).filter(Order.id == order_id, Order.active_filter()).one_or_none()
    if (not is_enabled(session) or order is None
            or not bool(getattr(order, "is_regional", False)) or is_partner_order(order)):
        logger.info("[regional-auto-share] 대상 아님·스위치 꺼짐 order=%s — 건너뜀", order_id)
        return True
    if _has_sent_bundle(session, order_id):
        logger.info("[regional-auto-share] 이미 보낸 도면+계약서 있음 order=%s — 건너뜀", order_id)
        return True
    if _marker_changed(order, payload):
        logger.info("[regional-auto-share] 넘기기 표지 바뀜 order=%s — 건너뜀", order_id)
        return True
    return False


__all__ = [
    "TRANSFER_UPLOAD_FIELD", "after_drawing_transfer", "after_drawing_upload", "build_share_status", "close_ask",
    "current_transfer_marker", "error_label", "has_open_ask", "is_enabled", "is_transfer_upload",
    "latest_bundle_state",
    "notify_admin_send_failed", "record_ask",
    "handle_regional_auto_share",
]
