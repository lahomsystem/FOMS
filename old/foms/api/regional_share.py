"""지방 주문 도면 자동 보내기 — 관리자 물음 응답 API(설계서 2026-12-06-regional-drawing-auto-share).

- ``POST /api/regional-share/<order_id>/send`` — 관리자만. [보낼까요?] · [다시 보내기] 가 부른다.
- ``POST /api/regional-share/<order_id>/dismiss`` — 관리자만. [보내지 않음] 으로 물음을 닫는다.

CSRF · Origin 은 공용 가드(``enforce_csrf_origin``)가 핸들러 전에 본다. 응답은 ``{success, data, error}``.
"""

from __future__ import annotations

import logging
from typing import Any, Optional

from flask import Blueprint, g, jsonify
from sqlalchemy.exc import SQLAlchemyError

from db import get_db
from foms.services.auth.partner_scope import is_partner_order
from foms.services.erp_permissions import _is_admin_user
from foms.services.orders import regional_auto_share as ras
from foms.services.orders import share_bundle_send as bundle_send
from foms.services.orders.revision import lock_order_row
# 감사 = log_access. api → web 새 import 는 레이어 래칫이 막아 drawing_request.py 와 같은 길로 가져온다.
from foms.api.drawing.erp_orders_drawing import log_access
from models import Order

logger = logging.getLogger(__name__)

regional_share_bp = Blueprint("regional_share", __name__)


def _reply(data: Any, error: Optional[str], status: int = 200) -> tuple[Any, int]:
    """표준 응답."""
    response = jsonify({"success": error is None, "data": data, "error": error})
    response.headers["Cache-Control"] = "private, no-store"
    return response, status


def _admin_and_order(order_id: int) -> tuple[Optional[Any], Optional[Order], Optional[tuple[Any, int]]]:
    """(관리자, 주문, None) 또는 (None, None, 거절 응답). 협력사 주문은 409."""
    user = getattr(g, "current_user", None)
    if user is None:
        return None, None, _reply(None, "로그인이 필요합니다.", 401)
    if not _is_admin_user(user):
        return None, None, _reply(None, "관리자만 쓸 수 있습니다.", 403)
    db = get_db()
    # 같은 주문을 두 번 누르거나 두 사람이 누르는 일을 줄이려고 주문 행을 잠근 채 판정한다.
    order = lock_order_row(db, order_id)
    if order is None:
        return None, None, _reply(None, "주문을 찾을 수 없습니다.", 404)
    if is_partner_order(order):
        db.rollback()
        return None, None, _reply(None, "협력사 주문은 여기서 보내지 않습니다.", 409)
    if not bool(getattr(order, "is_regional", False)):
        db.rollback()
        return None, None, _reply(None, "지방 주문만 쓸 수 있습니다.", 409)
    return user, order, None


@regional_share_bp.route("/api/regional-share/<int:order_id>/send", methods=["POST"])
def regional_share_send(order_id: int) -> tuple[Any, int]:
    """[보내기] — 주문 화면의 [도면+계약서 발송] 과 같은 내용을 관리자 이름으로 보낸다."""
    user, order, denied = _admin_and_order(order_id)
    if denied:
        return denied
    actor_id = int(user.id)
    db = get_db()
    started = False
    if ras.waiting_for_fixed_drawing(order):
        db.rollback()
        return _reply(None, "수정 요청한 도면이 아직 고쳐지지 않았습니다. 고친 도면이 넘어오면 보낼 수 있습니다.", 409)
    try:
        state = ras.latest_bundle_state(db, int(order.id))
        asked = ras.has_open_ask(db, int(order.id))
        if not asked and state != "failed":
            db.rollback()
            return _reply(None, "이미 처리됐습니다. 화면을 새로 읽어 주세요.", 409)
        if state == "in_flight":
            db.rollback()
            return _reply(None, "지금 보내는 중입니다. 잠시 뒤 확인해 주세요.", 409)
        started = True
        if asked:
            # 커밋하지 않는다 — 주문 행 잠금을 쥔 채 send 의 in_flight 커밋(또는 이른 실패 기록)과 함께 들어간다.
            # send 가 되돌리고 끝나면 닫기도 되돌아가 물음이 다시 열린 채로 남는다.
            ras.close_ask(db, order, actor_id, commit=False)
        result = bundle_send.send_bundle_alimtalk(int(order.id), actor_user_id=actor_id, trigger="admin_ask", session=db)
    except SQLAlchemyError:
        db.rollback()
        logger.warning("[지방 자동 보내기] 관리자 보내기 DB 오류 order=%s", order_id)
        if started:
            bundle_send.record_failure_after_rollback(db, int(order_id), trigger="admin_ask", error="send_exception")
        return _reply(None, "저장하지 못했습니다. 잠시 뒤 다시 눌러 주세요.", 500)
    if not result.get("ok"):
        db.rollback()  # 커밋 안 된 물음 닫기가 남지 않게 한다(이미 커밋된 기록은 그대로)
    ok = bool(result.get("ok"))
    # 누가 눌렀는지 남긴다(보낸 결과 자체는 발송 함수가 SHARE_LINK_CREATED · SHARE_ALIMTALK_SENT 로 남긴다).
    log_access(
        f"지방 도면 관리자 보내기 order={order_id}", actor_id,  # order 는 발송 뒤 세션에서 떨어질 수 있어 경로 값을 쓴다
        action="REGIONAL_SHARE_SEND", target_type="order", target_id=int(order_id),
        detail={"asked": bool(asked), "ok": ok, "status": result.get("status")},
    )
    data = {"status": result.get("status"), "event_id": result.get("event_id")}
    if result.get("record_error"):
        data["record_error"] = result.get("record_error")
    error = None if ok else str(result.get("error_label") or ras.error_label(result.get("error")))
    return _reply(data, error, 200 if ok else 422)


@regional_share_bp.route("/api/regional-share/<int:order_id>/dismiss", methods=["POST"])
def regional_share_dismiss(order_id: int) -> tuple[Any, int]:
    """[보내지 않음] — 물음을 닫는다."""
    user, order, denied = _admin_and_order(order_id)
    if denied:
        return denied
    try:
        closed = ras.close_ask(get_db(), order, int(user.id))
        log_access(
            f"지방 도면 보내기 물음 닫음 order={order.id}", int(user.id),
            action="REGIONAL_SHARE_DISMISS", target_type="order", target_id=int(order.id),
            detail={"closed": bool(closed)},
        )
    except SQLAlchemyError:
        get_db().rollback()
        logger.warning("[지방 자동 보내기] 물음 닫기 DB 오류 order=%s", order_id)
        return _reply(None, "저장하지 못했습니다. 잠시 뒤 다시 눌러 주세요.", 500)
    return _reply({"closed": closed}, None)
