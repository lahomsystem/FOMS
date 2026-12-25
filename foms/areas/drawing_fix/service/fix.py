"""도면 고치기의 규칙."""

from __future__ import annotations

import copy
from typing import Any, Optional

from sqlalchemy.orm.attributes import flag_modified

from foms.api.drawing.erp_orders_drawing import log_access
from foms.api.notifications import invalidate_badge_cache_for_user_ids
from foms.areas.drawing_base.service.fix import REQUEST_OPEN, request_checked
from foms.areas.drawing_fix.service.marks import (
    FIX_FORBIDDEN,
    FIX_STARTED_EVENT,
    FIX_STOPPED_EVENT,
    FixRefusal,
    fixing_rows,
    numbers_note,
    refusal_for,
    resolve_targets,
    start_fixing,
    stop_fixing,
)
from foms.areas.drawing_fix.service.requests import (
    CHECK_EVENT,
    REJECT_EVENT,
    REJECT_NOTE_REQUIRED,
    REQUEST_CLOSED,
    REQUEST_NOT_FOUND,
    RequestRefusal,
    STATE_REJECTED,
    check_request,
    clean_note,
    find_request,
    left_numbers,
    numbers_label,
    reject_message,
    reject_request,
)
from foms.areas.drawing_fix.service.transfer import can_fix_production_drawing
from foms.services.audit_message_display import describe_order_action
from foms.services.datetime_kst import now_utc_naive
from foms.services.erp_display import _ensure_dict
from foms.services.notifications.drawing_factory_request_push import REJECTED_TITLE, REJECTED_TYPE
from foms.services.notifications.push_sender import enqueue_push_for_notification
from foms.services.notifications.realtime_notifications import emit_erp_notification_to_users
from foms.services.notifications.recipients import fan_out_new_notification
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.orders.revision import execute_single_order_write, lock_order_row
from foms.services.production import floor_alarm
from models import Notification, OrderEvent, User

#: REV-00 영수증 정책 id(시작 · 취소를 다른 도면 일과 섞지 않게 따로 둔다). 앞문 정책은 매니페스트의 ``DRAWING_TEAM``.
FIX_START_POLICY_ID = "DRAWING_FIX_START"
FIX_STOP_POLICY_ID = "DRAWING_FIX_STOP"
REJECT_POLICY_ID = "DRAWING_FIX_REJECT"
CHECK_POLICY_ID = "DRAWING_FIX_CHECK"


def _actor_name(user: Any) -> str:
    return getattr(user, "name", None) or getattr(user, "username", None) or ""


def _record(db: Any, order: Any, user: Any, rows: list[dict[str, Any]], *, starting: bool) -> None:
    """이벤트 1 + 감사 1(같은 tx) — '바뀐 것' 줄은 이벤트 ``numbers`` · ``by_name`` 을 읽는다."""
    event_type = FIX_STARTED_EVENT if starting else FIX_STOPPED_EVENT
    payload = {"numbers": [r["no"] for r in rows], "idents": [r["ident"] for r in rows], "by_name": _actor_name(user)}
    db.add(OrderEvent(order_id=order.id, event_type=event_type, created_by_user_id=user.id, payload=payload))
    context = order_audit_context(order)
    log_access(describe_order_action(order_id=order.id, action=event_type, note=numbers_note(rows), **context), user.id,
               auto_commit=False, action=event_type, target_type="order", target_id=int(order.id),
               detail={**payload, **context}, db=db)  # 호출자 세션 — get_db() 를 새로 붙이지 않게


def _write(db: Any, user: Any, order_id: int, payload: Any, *, starting: bool) -> dict[str, Any]:
    """잠근 주문 위에서 판정 → 쓰기(바뀐 장이 없으면 쓰지 않음). 커밋 · 되감기는 부르는 쪽.

    Raises:
        FixRefusal: 권한 · 단계 · 지금 도면에 없는 장.
        LookupError: 주문 없음 · 지움 · ERP 아님.
    """
    order = lock_order_row(db, order_id)
    if order is None or order.status == "DELETED" or order.deleted_at is not None or not order.is_erp_order:
        raise LookupError(order_id)
    refusal = refusal_for(user, order, starting=starting)
    if refusal is not None:
        raise refusal
    sd = copy.deepcopy(_ensure_dict(order.structured_data))
    picked = resolve_targets(sd, payload.get("targets") if isinstance(payload, dict) else None)
    at = now_utc_naive().replace(microsecond=0).isoformat() + "Z"
    if starting:
        rows = start_fixing(sd, picked, by_user_id=user.id, by_name=_actor_name(user), at=at)
    else:
        rows = stop_fixing(sd, picked, by_name=_actor_name(user), at=at)
    if not rows:
        return {"changed": False, "fixing": fixing_rows(sd), "order": order}

    def _assign(locked: Any) -> None:
        locked.structured_data = sd
        flag_modified(locked, "structured_data")

    execute_single_order_write(db, order_id=order_id, actor_user_id=user.id,
                               policy_id=FIX_START_POLICY_ID if starting else FIX_STOP_POLICY_ID, payload=payload, write=_assign)
    _record(db, order, user, rows, starting=starting)
    floor_alarm.note(db, "drawing_revising" if starting else "fix_stopped", order_id, user, numbers=[r["no"] for r in rows])
    return {"changed": True, "fixing": fixing_rows(sd), "order": order}


# --------------------------------------------------------------------------- #
# 공장 요청 [요청 반려] · [반영 완료](N4 · N5, D4)
# --------------------------------------------------------------------------- #
def _customer(order: Any) -> str:
    sd = _ensure_dict(order.structured_data)
    name = ((sd.get("parties") or {}).get("customer") or {}).get("name") or getattr(order, "customer_name", None) or ""
    return str(name).strip()


def _record_request(db: Any, order: Any, user: Any, req: dict[str, Any], numbers: list[int], *, rejecting: bool) -> None:
    """이벤트 1 + 감사 1(같은 tx) — 반려 줄은 '바뀐 것'이 이벤트 ``numbers`` · ``note`` · ``by_name`` 을 읽는다."""
    event_type = REJECT_EVENT if rejecting else CHECK_EVENT
    payload = {"request_id": req.get("id"), "numbers": numbers, "idents": list(req.get("targets") or []),
               "by_name": _actor_name(user)}
    payload.update({"note": req.get("reject_note") or ""} if rejecting else {"checked": bool(req.get("checked"))})
    db.add(OrderEvent(order_id=order.id, event_type=event_type, created_by_user_id=user.id, payload=payload))
    context = order_audit_context(order)
    log_access(describe_order_action(order_id=order.id, action=event_type, note=numbers_label(numbers), **context), user.id,
               auto_commit=False, action=event_type, target_type="order", target_id=int(order.id),
               detail={**payload, **context}, db=db)


def _reject_notification(db: Any, order: Any, user: Any, req: dict[str, Any], numbers: list[int]) -> Any:
    """요청한 사람 한 명에게 반려 알림 줄(종 — 받는 사람 state 까지, 같은 tx).

    만들지 않는 경우(None): 요청한 사람 번호가 없음 · 반려한 사람이 요청한 사람 본인(제가 닫은 일을 저에게 알리지 않는다) · 요청한 사람
    계정이 없거나 꺼짐(받을 사람이 없다). 공장 '바뀐 것' 줄(이벤트)은 어느 경우든 그대로 남는다.
    """
    uid = req.get("by_user_id")
    if not isinstance(uid, int) or isinstance(uid, bool) or uid == getattr(user, "id", None):
        return None
    requester = db.get(User, uid)
    if requester is None or not requester.is_active:
        return None
    notification = Notification(order_id=order.id, notification_type=REJECTED_TYPE, target_type="USER", target_user_id=uid,
                                title=REJECTED_TITLE,
                                message=reject_message(int(order.id), _customer(order), numbers, req.get("reject_note") or ""),
                                created_by_user_id=user.id, created_by_name=_actor_name(user))
    db.add(notification)
    db.flush()
    fan_out_new_notification(db, notification, actor_user_id=user.id)
    return notification


def _apply_request(sd: dict[str, Any], req: dict[str, Any], payload: Any, user: Any, *, note: str,
                   rejecting: bool) -> Optional[list[int]]:
    """사본 안 요청 한 건을 반려 · 반영 완료로 고친다 — 이미 그 상태면 None(쓰지 않음). 닫힌 요청이면 409 ``REQUEST_CLOSED``."""
    at = now_utc_naive().replace(microsecond=0).isoformat() + "Z"
    if rejecting:
        if req.get("state") == STATE_REJECTED:
            return None
        if req.get("state") != REQUEST_OPEN:
            raise RequestRefusal(409, REQUEST_CLOSED)
        return reject_request(sd, req, note=note, user_id=user.id, by_name=_actor_name(user), at=at)
    checked = isinstance(payload, dict) and payload.get("checked") is True
    if request_checked(req) == checked:
        return None
    if req.get("state") != REQUEST_OPEN:
        raise RequestRefusal(409, REQUEST_CLOSED)
    check_request(req, checked, by_name=_actor_name(user), at=at)
    return left_numbers(sd, req)


def _request_write(db: Any, user: Any, order_id: int, rid: str, payload: Any, *, rejecting: bool) -> dict[str, Any]:
    """잠근 주문 위에서 판정 → 쓰기(이미 그 상태면 쓰지 않음). 커밋 · 되감기는 부르는 쪽.

    Raises:
        FixRefusal: 권한(403). RequestRefusal: 사유 · 없는 요청 · 닫힌 요청. LookupError: 주문 없음.
    """
    order = lock_order_row(db, order_id)
    if order is None or order.status == "DELETED" or order.deleted_at is not None or not order.is_erp_order:
        raise LookupError(order_id)
    if not can_fix_production_drawing(user, order):
        raise FixRefusal(403, FIX_FORBIDDEN)
    note = clean_note(payload.get("note")) if rejecting and isinstance(payload, dict) else ""
    if rejecting and not note:
        raise RequestRefusal(400, REJECT_NOTE_REQUIRED)
    sd = copy.deepcopy(_ensure_dict(order.structured_data))
    req = find_request(sd, rid)
    if req is None:
        raise RequestRefusal(404, REQUEST_NOT_FOUND)
    numbers = _apply_request(sd, req, payload, user, note=note, rejecting=rejecting)
    if numbers is None:
        return {"changed": False, "request": req, "order": order, "notification": None}

    def _assign(locked: Any) -> None:
        locked.structured_data = sd
        flag_modified(locked, "structured_data")

    execute_single_order_write(db, order_id=order_id, actor_user_id=user.id,
                               policy_id=REJECT_POLICY_ID if rejecting else CHECK_POLICY_ID, payload=payload, write=_assign)
    _record_request(db, order, user, req, numbers, rejecting=rejecting)
    notification = _reject_notification(db, order, user, req, numbers) if rejecting else None
    if rejecting:  # 반영 완료 체크는 막힘이 그대로라 알람이 없다(설계서 2026-11-28 §1-2 #20)
        floor_alarm.note(db, "fix_rejected", order_id, user, numbers=numbers, request_user_id=req.get("by_user_id"), reason=note)
    return {"changed": True, "request": req, "order": order, "notification": notification}


def _announce_reject(db: Any, order: Any, user: Any, notification: Any) -> None:
    """커밋 뒤 — 요청한 사람 폰 알림 enqueue · 종 배지 · 종 새로 읽기(확인 창 등급은 없다)."""
    enqueue_push_for_notification(notification.id, db=db)
    recipients = {int(notification.target_user_id)}
    invalidate_badge_cache_for_user_ids(recipients)
    emit_erp_notification_to_users(recipients, {
        "notification_id": notification.id, "order_id": int(order.id), "notification_type": REJECTED_TYPE,
        "title": notification.title, "message": notification.message, "created_by_name": _actor_name(user),
        "customer_name": _customer(order),
    })
