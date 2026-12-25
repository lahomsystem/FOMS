"""확정 도면 한 장 빼기의 주소."""

from __future__ import annotations

import copy
import logging

from flask import g, jsonify, request
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.drawing_base.service.file_removed import (
    NOTIFICATION_TYPE as REMOVED_NOTIFICATION_TYPE,
)
from foms.areas.drawing_base.service.file_removed import (
    apply_drawing_file_removed_alert,
    build_message,
    finalize_drawing_file_removed_alert,
    send_drawing_room_message,
)
from foms.areas.drawing_base.service.key_safety import history_referenced_keys
from foms.areas.drawing_confirm.queries.remove import _release_wizard_storage
from foms.areas.drawing_confirm.service.remove import _hashes
from foms.areas.drawing_confirm.service.remove_one import (
    DRAWING_REMOVE_ONE_POLICY_ID,
    MSG_NOT_MY_ORDER,
    DrawingRemoveError,
    apply_remove_one,
    clean_reason,
)
from foms.core.auth import log_access
from foms.core.db import get_db
from foms.core.notify import invalidate_badge_cache_for_user_ids
from foms.services.audit_message_display import describe_order_action
from foms.services.common.dashboard_cache import (
    DASHBOARD_FAMILY_CONSTRUCTION,
    DASHBOARD_FAMILY_DRAWING,
    DASHBOARD_FAMILY_PRODUCTION,
    invalidate_order_dashboard_families,
)
from foms.services.datetime_kst import now_utc_naive
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.orders.order_mutation_policy import POLICY_REGISTRY, evaluate_policy, user_can_read_order
from foms.services.orders.revision import RevisionError, execute_order_mutation
from models import Order, OrderEvent

logger = logging.getLogger(__name__)


def api_drawing_remove_one(order_id: int):
    """도면 한 장을 지금 도면 목록에서 빼 '뺀 도면'으로 옮긴다. 실패하면 아무것도 바꾸지 않는다."""
    user = getattr(g, "current_user", None)
    if user is None:
        return jsonify({"success": False, "data": None, "error": "로그인이 필요해요."}), 401
    decision = evaluate_policy(POLICY_REGISTRY[DRAWING_REMOVE_ONE_POLICY_ID], user)
    if not decision.allowed:
        return jsonify({"success": False, "data": None, "error": decision.reason, "code": decision.code}), decision.status

    payload = request.get_json(silent=True) or {}
    key = str(payload.get("key") or "").strip()
    reason = clean_reason(payload.get("reason"))
    if_match = (request.headers.get("If-Match") or "").strip().strip('"')
    expected = {order_id: int(if_match)} if if_match.isdigit() else None
    idem = (request.headers.get("Idempotency-Key") or "").strip() or None
    scope_hash, request_hash = _hashes(order_id, key, reason)
    actor_name = (getattr(user, "name", None) or getattr(user, "username", "") or "")
    captured: dict = {}

    def _mutate(sess, locked):
        order = locked[0]
        # 프리랜서 영업은 자기 주문에서만 뺀다 — 정책(팀)만으로는 남의 주문도 통과한다.
        if not user_can_read_order(user, order):
            raise DrawingRemoveError(MSG_NOT_MY_ORDER, status=403, code="DRAWING_REMOVE_NOT_MY_ORDER")
        sd = copy.deepcopy(order.structured_data if isinstance(order.structured_data, dict) else {})
        # 이력이 가리키는 key(빠진 도면 자기 파일 포함)는 저장소에서 지우지 않는다 — 바꾸기 전 사본으로 잰다.
        protected = history_referenced_keys(sd)
        at_iso = now_utc_naive().isoformat()
        result = apply_remove_one(sd, key, reason, actor_user_id=user.id, actor_name=actor_name, at_iso=at_iso)
        _release_wizard_storage(sess, order.id, result, protected, user.id)
        order.structured_data = sd
        flag_modified(order, "structured_data")
        event_payload = {"key": key, "filename": result["filename"], "reason": reason,
                         "sheet_id": result["sheet_id"], "remaining_keys": result["remaining_keys"]}
        sess.add(OrderEvent(order_id=order.id, event_type=REMOVED_NOTIFICATION_TYPE, payload=event_payload,
                            created_by_user_id=user.id))
        context = order_audit_context(order)
        log_access(describe_order_action(order_id=order.id, action=REMOVED_NOTIFICATION_TYPE,
                                         note=f"{result['filename']} · {reason}", **context),
                   user.id, auto_commit=False, action=REMOVED_NOTIFICATION_TYPE, target_type="order",
                   target_id=int(order.id), detail={**event_payload, **context}, db=sess)
        captured["result"] = result
        captured["customer_message"] = build_message(
            str(context.get("customer_name") or "").strip(), result["filename"], reason, actor_name)
        try:
            captured["notifications"] = apply_drawing_file_removed_alert(
                sess, order, filename=result["filename"], reason=reason, actor_user_id=user.id, actor_name=actor_name)
        except Exception:  # noqa: BLE001 — 알림 실패가 빼기를 막으면 안 된다
            logger.warning("[DRAWING_FILE_REMOVED] alert rows failed", exc_info=True)
            captured["notifications"] = []
        return {order.id: [f"ORDER_DETAIL:{order.id}", "ORDERS_INDEX"]}

    db = get_db()
    try:
        execute_order_mutation(
            db, actor_user_id=user.id, policy_id=DRAWING_REMOVE_ONE_POLICY_ID, order_ids=[order_id],
            expected_versions=expected, idempotency_key=idem,
            scope_hash=scope_hash, request_hash=request_hash, mutation=_mutate,
        )
        db.commit()
    except DrawingRemoveError as exc:
        db.rollback()
        return jsonify({"success": False, "data": None, "error": str(exc), "code": exc.code}), exc.status
    except RevisionError as rev:
        db.rollback()
        return jsonify({"success": False, "data": None, "error": str(rev), "code": rev.error_code}), rev.status_code
    except Exception as exc:  # noqa: BLE001 — 롤백 후 500
        db.rollback()
        logger.exception("[DRAWING_REMOVE_ONE] order %s: %s", order_id, exc)
        return jsonify({"success": False, "data": None, "error": "도면을 빼지 못했어요."}), 500

    # 커밋 뒤 — 푸시 · 배지 · 실시간, 채널톡 도면방 · 담당자 방. 어느 하나가 실패해도 빼기 결과는 그대로다.
    try:
        finalize_drawing_file_removed_alert(
            db, captured.get("notifications"), invalidate_badges=invalidate_badge_cache_for_user_ids)
    except Exception:  # noqa: BLE001 — 알림 보내기 실패는 빼기 결과와 무관
        logger.warning("[DRAWING_FILE_REMOVED] finalize failed", exc_info=True)
    order = db.get(Order, order_id)
    if order is not None:
        try:
            send_drawing_room_message(db, order, captured.get("customer_message") or "")
        except Exception:  # noqa: BLE001 — 채널톡 실패는 빼기 결과와 무관
            logger.warning("[DRAWING_FILE_REMOVED] room message failed", exc_info=True)
        invalidate_order_dashboard_families(
            order, extra=(DASHBOARD_FAMILY_DRAWING, DASHBOARD_FAMILY_PRODUCTION, DASHBOARD_FAMILY_CONSTRUCTION))
    result = captured.get("result") or {}
    data = {"removed_key": key, "filename": result.get("filename"), "remaining_keys": result.get("remaining_keys") or []}
    return jsonify({"success": True, "data": data, "error": None})
