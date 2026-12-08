"""컨펌 전 도면 한 장 빼기 (설계서 2026-12-08-drawing-remove-one-before-confirm).

``POST /api/orders/<id>/drawing/files/remove`` ``{key, reason}`` — 도면을 영업에 넘긴 뒤(``TRANSFERRED``) 또는 수정 요청을 받은
뒤(``RETURNED``)에만. 계산은 :mod:`foms.services.orders.drawing_remove_one` 이 하고, 이 라우트는 권한 · If-Match · 한 트랜잭션 ·
저장소 정리 예약 · 기록 · 알림을 맡는다. REV-00 :func:`execute_order_mutation`(DRAWING_REMOVE_ONE 정책 + If-Match + 버전 +
멱등 + OrderEvent).

저장소: 빠진 도면 **자기 파일은 지우지 않는다** — 전달 이력(TRANSFER 줄)이 같은 key 를 아직 가리킨다. 함께 지우는 마법사 대기 그림 ·
도면 탭 첨부는 이력이 가리키지 않는 것(재전달 전 새로 그린 것)일 때만 삭제를 예약한다.
"""
from __future__ import annotations

import copy
import hashlib
import json
import logging

from flask import Blueprint, g, jsonify, request
from sqlalchemy.orm.attributes import flag_modified

from db import get_db
from foms.api.drawing.erp_orders_drawing import log_access
from foms.api.drawing.wizard import _enqueue_attachment_delete, _enqueue_pending_export_delete
from foms.api.notifications import invalidate_badge_cache_for_user_ids
from foms.services.audit_message_display import describe_order_action
from foms.services.common.dashboard_cache import (
    DASHBOARD_FAMILY_CONSTRUCTION,
    DASHBOARD_FAMILY_DRAWING,
    DASHBOARD_FAMILY_PRODUCTION,
    invalidate_order_dashboard_families,
)
from foms.services.datetime_kst import now_utc_naive
from foms.services.notifications.drawing_file_removed import (
    NOTIFICATION_TYPE as REMOVED_NOTIFICATION_TYPE,
    apply_drawing_file_removed_alert,
    build_message,
    finalize_drawing_file_removed_alert,
    send_drawing_room_message,
)
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.orders.drawing_key_safety import history_referenced_keys
from foms.services.orders.drawing_remove_one import (
    DRAWING_REMOVE_ONE_POLICY_ID,
    DrawingRemoveError,
    MSG_NOT_MY_ORDER,
    apply_remove_one,
    clean_reason,
)
from foms.services.orders.order_mutation_policy import POLICY_REGISTRY, evaluate_policy, user_can_read_order
from foms.services.orders.revision import RevisionError, execute_order_mutation
from models import Order, OrderAttachment, OrderEvent

logger = logging.getLogger(__name__)

erp_orders_drawing_remove_bp = Blueprint('erp_orders_drawing_remove', __name__, url_prefix='/api/orders')


def _hashes(order_id: int, key: str, reason: str) -> tuple[str, str]:
    scope = hashlib.sha256(f"DRAWING_REMOVE_ONE:{order_id}:{key}".encode()).hexdigest()
    body = json.dumps({"key": key, "reason": reason}, sort_keys=True, ensure_ascii=False)
    return scope, hashlib.sha256(body.encode()).hexdigest()


def _release_wizard_storage(sess, order_id: int, result: dict, protected: frozenset, user_id: int) -> None:
    """함께 지운 마법사 대기 그림 · 도면 탭 첨부의 저장소 삭제를 예약한다(``protected`` 에 든 key 는 건드리지 않는다)."""
    entry = result.get("pending_entry")
    if isinstance(entry, dict) and str(entry.get("key") or "").strip() not in protected:
        _enqueue_pending_export_delete(sess, order_id, entry, user_id)
    sheet = result.get("sheet")
    attachment_id = sheet.get("attachment_id") if isinstance(sheet, dict) else None
    if isinstance(attachment_id, int) and not isinstance(attachment_id, bool) and attachment_id > 0:
        att = sess.query(OrderAttachment).filter(
            OrderAttachment.id == attachment_id, OrderAttachment.order_id == order_id).first()
        if att is not None and (att.storage_key or "").strip() not in protected:
            _enqueue_attachment_delete(sess, order_id, att, sheet, user_id)


@erp_orders_drawing_remove_bp.route('/<int:order_id>/drawing/files/remove', methods=['POST'])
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
        except Exception:  # noqa: BLE001 - 알림 실패가 빼기를 막으면 안 된다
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
    except Exception as exc:  # noqa: BLE001 - 롤백 후 500
        db.rollback()
        logger.exception("[DRAWING_REMOVE_ONE] order %s: %s", order_id, exc)
        return jsonify({"success": False, "data": None, "error": "도면을 빼지 못했어요."}), 500

    # 커밋 뒤 — 푸시 · 배지 · 실시간, 채널톡 도면방 · 담당자 방. 어느 하나가 실패해도 빼기 결과는 그대로다.
    try:
        finalize_drawing_file_removed_alert(
            db, captured.get("notifications"), invalidate_badges=invalidate_badge_cache_for_user_ids)
    except Exception:  # noqa: BLE001
        logger.warning("[DRAWING_FILE_REMOVED] finalize failed", exc_info=True)
    order = db.get(Order, order_id)
    if order is not None:
        try:
            send_drawing_room_message(db, order, captured.get("customer_message") or "")
        except Exception:  # noqa: BLE001
            logger.warning("[DRAWING_FILE_REMOVED] room message failed", exc_info=True)
        invalidate_order_dashboard_families(
            order, extra=(DASHBOARD_FAMILY_DRAWING, DASHBOARD_FAMILY_PRODUCTION, DASHBOARD_FAMILY_CONSTRUCTION))
    result = captured.get("result") or {}
    data = {"removed_key": key, "filename": result.get("filename"), "remaining_keys": result.get("remaining_keys") or []}
    return jsonify({"success": True, "data": data, "error": None})
