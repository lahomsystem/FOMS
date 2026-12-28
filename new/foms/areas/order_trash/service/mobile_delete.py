"""휴대폰에서 주문을 지우고 되살린다."""

from __future__ import annotations

import datetime
import logging
import uuid
from collections.abc import Callable
from typing import Any, NamedTuple

from foms.areas.order_rules.service.draft_guard import (
    DRAFT_NOT_RESTORABLE_CODE,
    DRAFT_NOT_RESTORABLE_MESSAGE,
    is_unrestorable_trashed_draft,
)
from foms.areas.order_rules.service.mutation import RevisionError
from foms.areas.order_rules.service.policy_request import user_can
from foms.areas.order_trash.queries.orders import find_live_order, find_trashed_order
from foms.areas.order_trash.service.mobile_delete_guard import (
    GUARD_BLOCKED,
    GUARD_WARN,
    POLICY_ID,
    UNDO_WINDOW_SECONDS,
    stage_guard_for_order,
)
from foms.areas.order_trash.service.soft_delete import restore_order, soft_delete_order
from foms.core.cache import invalidate_dashboard_caches_after_delete_transition
from foms.core.db import get_db
from foms.services.audit_message_display import describe_field_change
from foms.services.audit_writer import normalize_security_detail
from foms.services.notifications.production_change import (
    apply_production_change_alert,
    finalize_production_change_alert,
)
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.orders.change_reason import (
    REASON_OTHER,
    normalize_reason,
    reason_label,
    record_action_reason,
)
from models import Order, SecurityLog

logger = logging.getLogger("foms.api.orders.mobile_delete")

#: 화면에서 고를 수 있는 삭제 이유. 집계가 갈라지지 않게 이미 있는 이유 코드만 쓴다.
MOBILE_REASON_CODES = ("customer_request", "input_correction", REASON_OTHER)

#: (답 본문, 상태 번호)
Answer = tuple[dict[str, Any], int]


class _Ask(NamedTuple):
    """화면이 보낸 삭제 요청."""

    reason_code: str
    reason_note: str
    expected_version: int | None


class _Deleter(NamedTuple):
    """지우는 사람."""

    user_id: Any
    name: str


def _fail(code: str, message: str, status: int, **extra: Any) -> Answer:
    payload: dict[str, Any] = {"success": False, "code": code, "error": message, "message": message}
    payload.update(extra)
    return payload, status


def _invalidate_caches(reason: str) -> None:
    try:
        invalidate_dashboard_caches_after_delete_transition(reason)
    except Exception:
        logger.warning("post %s dashboard cache invalidate failed", reason, exc_info=True)


def _audit(db: Any, *, user_id: Any, message: str, action: str, order_id: int, detail: dict) -> None:
    """감사 줄을 주문과 한 번에 저장되게 싣는다. 주문 변경이 되감기면 감사 줄도 함께 되감긴다."""
    db.add(SecurityLog(
        user_id=user_id, message=message, action=action, target_type="order",
        target_id=int(order_id), detail=normalize_security_detail(detail),
    ))


def _read_ask(data: Any) -> _Ask:
    """요청 본문에서 이유와 판 번호를 꺼낸다. 판 번호가 숫자가 아니면 안 보낸 것으로 본다."""
    reason_code = str(data.get("reason_code") or "").strip()
    reason_note = str(data.get("reason_note") or "").strip()
    try:
        expected_version = int(data["mutation_version"]) if data.get("mutation_version") is not None else None
    except (TypeError, ValueError):
        expected_version = None
    return _Ask(reason_code, reason_note, expected_version)


def _refusal(guard: dict[str, str], ask: _Ask) -> Answer | None:
    """지울 수 없는 단계이거나 이유가 모자라면 거절하는 답, 지워도 되면 None."""
    if guard["level"] == GUARD_BLOCKED:
        return _fail("MOBILE_DELETE_BLOCKED", guard["label"], 409, guard=guard)
    if not ask.reason_code:
        if guard["level"] == GUARD_WARN:
            return _fail("REASON_REQUIRED", "진행 중인 주문은 삭제 이유를 골라야 해요.", 400, guard=guard)
        return None
    if ask.reason_code not in MOBILE_REASON_CODES:
        return _fail("REASON_INVALID", "삭제 이유가 올바르지 않아요.", 400)
    if ask.reason_code == REASON_OTHER and not ask.reason_note:
        return _fail("REASON_NOTE_REQUIRED", "직접 입력 이유를 적어주세요.", 400)
    try:
        normalize_reason(ask.reason_code, ask.reason_note)
    except ValueError as exc:
        return _fail("REASON_INVALID", str(exc), 400)
    return None


def _tell_production(db: Any, order: Order, deleter: _Deleter) -> tuple[Any, bool]:
    """생산팀에 취소 알림을 싣는다. ``(알림, 새로 만들었는지)`` 를 주고, 실패해도 삭제는 이어 간다."""
    try:
        return apply_production_change_alert(
            db, order, "cancelled", "", actor_user_id=deleter.user_id, actor_name=deleter.name,
        )
    except Exception:
        logger.warning("production change alert (mobile delete) failed", exc_info=True)
        return None, False


def _delete_with_records(
    db: Any, order_id: int, ask: _Ask, deleter: _Deleter, *, guard_level: str, customer_name: Any,
) -> tuple[Any, Any]:
    """주문을 휴지통으로 보내고 이유와 감사 줄을 싣는다. 커밋은 부르는 쪽이 한다.

    Returns:
        ``(삭제 결과, 지운 주문)``. 그 사이 다른 사람이 먼저 지웠으면 삭제 결과가 None 이다.
    """
    change_set = str(uuid.uuid4())
    result = soft_delete_order(
        db,
        order_id=order_id,
        actor_user_id=deleter.user_id,
        reason=reason_label(ask.reason_code) if ask.reason_code else None,
        expected_version=ask.expected_version,
    )
    order = db.get(Order, order_id)
    previous_status = getattr(order, "status", None)
    code, note = record_action_reason(
        db, order_id=order_id, change_set_id=change_set,
        code=ask.reason_code, note=ask.reason_note, actor_user_id=deleter.user_id,
    )
    audit_ctx = order_audit_context(order)
    _audit(
        db, user_id=deleter.user_id,
        message=describe_field_change(
            order_id=order_id, field="status", before=previous_status,
            after="DELETED", has_before=True, **audit_ctx,
        ) + f" · 사유: {reason_label(code)} · 담당자: {deleter.name}",
        action="ORDER_SOFT_DELETED", order_id=order_id,
        detail={
            "change_set": change_set, "reason_code": code, "reason_note": note,
            "surface": "mobile", "guard": guard_level, "customer_name": customer_name,
            **audit_ctx,
        },
    )
    return result, order


def _deleted_answer(order_id: int, result: Any, order: Any, customer_name: Any) -> Answer:
    """지운 뒤의 판 번호와 되돌릴 수 있는 시간을 담은 답."""
    new_version = getattr(result, "mutation_version", None) if result is not None else None
    if new_version is None:
        new_version = int(getattr(order, "mutation_version", None) or 1)
    undo_until = (
        datetime.datetime.now(datetime.timezone.utc)
        + datetime.timedelta(seconds=UNDO_WINDOW_SECONDS)
    ).isoformat()
    return {
        "success": True,
        "data": {
            "order_id": int(order_id),
            "mutation_version": int(new_version),
            "undo_until": undo_until,
            "undo_seconds": UNDO_WINDOW_SECONDS,
            "customer_name": customer_name,
        },
    }, 200


def mobile_delete_order_response(
    order_id: int, actor_user_id: Any, actor_user: Any, read_payload: Callable[[], Any],
) -> Answer:
    """휴대폰에서 고른 주문을 휴지통으로 보낸다. 요청 본문은 권한을 본 뒤에 읽는다."""
    if not user_can(POLICY_ID, actor_user):
        return _fail("FORBIDDEN", "주문 삭제 권한이 없어요.", 403)
    ask = _read_ask(read_payload())

    db = get_db()
    order = find_live_order(db, order_id)
    if order is None:
        return _fail("NOT_FOUND", "주문을 찾을 수 없거나 이미 삭제되었어요.", 404)
    guard = stage_guard_for_order(order)
    refused = _refusal(guard, ask)
    if refused is not None:
        return refused

    customer_name = order.customer_name
    deleter = _Deleter(actor_user_id, getattr(actor_user, "name", None) or "Unknown user")
    alert, alert_is_new = _tell_production(db, order, deleter)
    try:
        result, order = _delete_with_records(
            db, order_id, ask, deleter, guard_level=guard["level"], customer_name=customer_name)
        db.commit()
    except RevisionError as exc:
        db.rollback()
        return _fail(exc.error_code, "다른 곳에서 바뀐 주문이에요. 새로고침 후 다시 해주세요.", exc.status_code)
    except Exception:
        db.rollback()
        logger.exception("mobile delete failed order=%s", order_id)
        return _fail("INTERNAL_ERROR", "삭제 중 오류가 났어요. 잠시 후 다시 해주세요.", 500)

    _invalidate_caches("order_delete")
    try:
        finalize_production_change_alert(db, alert, created_new=alert_is_new)
    except Exception:
        logger.warning("production change finalize (mobile delete) failed", exc_info=True)
    return _deleted_answer(order_id, result, order, customer_name)


def mobile_restore_order_response(order_id: int, actor_user_id: Any, actor_user: Any) -> Answer:
    """방금 휴대폰에서 지운 주문을 되살린다."""
    if not user_can(POLICY_ID, actor_user):
        return _fail("FORBIDDEN", "주문 복원 권한이 없어요.", 403)

    db = get_db()
    order = find_trashed_order(db, order_id)
    if order is None:
        return _fail("NOT_FOUND", "휴지통에 없는 주문이에요.", 404)
    # 작성하다 만 주문은 PC 휴지통에서도 여기서도 되살리지 않는다.
    if is_unrestorable_trashed_draft(order):
        return _fail(DRAFT_NOT_RESTORABLE_CODE, DRAFT_NOT_RESTORABLE_MESSAGE, 409)

    if (order.status or "") == "DELETED":
        # PC 에서 여러 건을 지우거나 밤 작업이 지운 주문은 상태까지 DELETED 로 바뀌어 있다. 여기서 되살리면
        # 그 상태가 남아 어느 화면에도 안 보인다. 휴대폰 삭제는 상태를 바꾸지 않으니 휴대폰에서 지운 주문이 아니다.
        return _fail("LEGACY_DELETED", "PC 휴지통에서 복원해 주세요.", 409)

    try:
        restore_order(db, order_id=order_id, actor_user_id=actor_user_id)
        _audit(
            db, user_id=actor_user_id,
            message=f"주문 #{order_id} ({order.customer_name}) 모바일 되돌리기 복원",
            action="ORDER_RESTORED", order_id=order_id,
            detail={"surface": "mobile", "undo": True},
        )
        db.commit()
    except RevisionError as exc:
        db.rollback()
        return _fail(exc.error_code, str(exc), exc.status_code)
    except Exception:
        db.rollback()
        logger.exception("mobile restore failed order=%s", order_id)
        return _fail("INTERNAL_ERROR", "되돌리기 중 오류가 났어요.", 500)

    _invalidate_caches("order_restore")
    db.expire(order)
    return {
        "success": True,
        "data": {"order_id": int(order_id), "mutation_version": int(order.mutation_version or 1)},
    }, 200
