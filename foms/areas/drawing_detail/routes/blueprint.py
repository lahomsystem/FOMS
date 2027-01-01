"""주문에 붙은 도면 한 장을 올리고 읽고 지우는 주소."""

from __future__ import annotations

import hashlib
import logging
from typing import Any, Optional, Tuple

from flask import jsonify, request, session

from foms.areas.drawing_detail.queries.blueprint import find_order
from foms.areas.drawing_detail.service.blueprint import (
    clear_current_blueprint,
    get_current_blueprint,
    set_current_blueprint,
)
from foms.core.auth import get_user_by_id, log_access, login_required
from foms.core.db import get_db
from foms.core.files import get_storage
from foms.core.order_doc import lock_order_row
from foms.services.audit_message_display import describe_order_action
from foms.services.error_logging import log_handled_exception
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.orders.order_mutation_policy import POLICY_REGISTRY, evaluate_policy
from foms.services.orders.revision import execute_order_mutation
from foms.services.orders.upload_ticket import UploadTicketError, UploadTicketForbidden, complete_ticket, issue_ticket

logger = logging.getLogger(__name__)

# 여기서 올리는 것도 도면 파일이지만 서버가 아는 파일 종류(measurement · drawing · construction · as)에는
# 'blueprint' 가 없고, ``resolve_attachment_category`` 는 blueprint 폴더를 이미 measurement 로 본다
# (파일 종류 체계는 그대로 둔다). 직원 누구나 할 수 있는 권한(``STAFF_MUTATION``)과도 맞으므로 올리기 표는
# measurement 로 끊고, 주문에 붙은 도면이라는 사실은 지금 도면 기록과 주문 이력에 남긴다.
_TICKET_CATEGORY = "measurement"
_POLICY = POLICY_REGISTRY["STAFF_MUTATION"]
_GENERIC_ERROR = "요청을 처리하는 중 오류가 발생했습니다."


def _current_user() -> Any:
    """세션 ``user_id`` 로 지금 사용자를 읽는다(권한 판정용)."""
    uid = session.get("user_id")
    return get_user_by_id(uid) if uid else None


def _err(message: str, status: int):
    """``{success,data,error}`` 꼴의 실패 응답을 만든다."""
    return jsonify({"success": False, "data": None, "error": message}), status


def _require_policy() -> Tuple[Optional[Any], Optional[Any]]:
    """이 주소에서도 주문 고치기 권한(``STAFF_MUTATION``)을 다시 본다. ``(user, error_response)`` 를 돌려준다."""
    user = _current_user()
    decision = evaluate_policy(_POLICY, user)
    if not decision.allowed:
        return None, _err(decision.reason, decision.status)
    return user, None


def _ticket_refused(db: Any, refused: UploadTicketError) -> Any:
    """올리기 표를 받아 주지 않을 때 되감고 답한다. 권한이 없으면 403, 올릴 수 없는 파일이면 400 이다."""
    db.rollback()
    return _err(str(refused), 403 if isinstance(refused, UploadTicketForbidden) else 400)


@login_required
def api_upload_blueprint(order_id):
    """주문 도면을 올릴 표를 끊어 준다. 저장 key 는 서버가 정하고, 바로 올릴 수 있는 서명된 PUT 주소를 함께 준다."""
    db = get_db()
    user, denied = _require_policy()
    if denied:
        return denied
    try:
        data = request.get_json(silent=True) or {}
        filename = data.get("filename")
        if not isinstance(filename, str) or not filename.strip():
            return _err("filename이 필요합니다.", 400)
        try:
            file_size = int(data.get("size"))
        except (TypeError, ValueError):
            return _err("size가 필요합니다.", 400)
        if find_order(db, order_id) is None:
            return _err("주문을 찾을 수 없습니다.", 404)

        ticket = issue_ticket(
            db, order_id=order_id, filename=filename, file_size=file_size,
            user=user, category=_TICKET_CATEGORY,
        )
        put_url = get_storage().generate_presigned_put_url(
            ticket.object_key, _content_type(filename))
        db.commit()
        return jsonify({"success": True, "error": None, "data": {
            "ticket_id": ticket.id, "key": ticket.object_key,
            "presigned_put_url": put_url,
            "expires_at": ticket.expires_at.isoformat() if ticket.expires_at else None,
        }})
    except UploadTicketError as refused:
        return _ticket_refused(db, refused)
    except Exception:  # noqa: BLE001 — 무엇이 나도 되감고 기록한 뒤 답한다
        db.rollback()
        log_handled_exception()
        return _err(_GENERIC_ERROR, 500)


@login_required
def api_blueprint_complete(order_id):
    """올리기 표를 확정하고(저장 key 가 정확히 같아야 한다) 그 파일을 지금 도면으로 삼는다."""
    db = get_db()
    user, denied = _require_policy()
    if denied:
        return denied
    try:
        data = request.get_json(silent=True) or {}
        try:
            ticket_id = int(data.get("ticket_id"))
        except (TypeError, ValueError):
            return _err("ticket_id가 필요합니다.", 400)
        key = data.get("key")
        if not isinstance(key, str) or not key.strip():
            return _err("key가 필요합니다.", 400)

        ticket, attachment = complete_ticket(
            db, ticket_id=ticket_id, object_key=key, user=user)
        if ticket.order_id != order_id:  # 올리기 표가 바로 이 주문의 것이어야 한다.
            db.rollback()
            return _err("대상 주문과 일치하지 않는 ticket입니다.", 400)

        # 같은 완료 요청이 다시 오면 올리기 표만 잠긴 채 여기 온다. 주문도 잠그고 읽어야 남의 저장이 남는다.
        order = lock_order_row(db, order_id)
        current = set_current_blueprint(
            db, order, attachment=attachment, actor_user_id=getattr(user, "id", None))
        context = order_audit_context(order)
        log_access(
            describe_order_action(
                order_id=order_id, action="BLUEPRINT_UPLOADED",
                note=getattr(attachment, "filename", None), **context,
            ),
            getattr(user, "id", None),
            auto_commit=False,
            action="BLUEPRINT_UPLOADED", target_type="order", target_id=int(order_id),
            detail={"attachment_id": int(attachment.id), "ticket_id": int(ticket.id),
                    "storage_key": key, **context},
        )
        db.commit()
        return jsonify({"success": True, "error": None, "url": current["view_url"], "data": {
            "url": current["view_url"], "attachment_id": attachment.id, "ticket_id": ticket.id,
        }})
    except UploadTicketError as refused:
        return _ticket_refused(db, refused)
    except Exception:  # noqa: BLE001 — 무엇이 나도 되감고 기록한 뒤 답한다
        db.rollback()
        log_handled_exception()
        return _err(_GENERIC_ERROR, 500)


@login_required
def api_get_blueprint(order_id):
    """지금 도면의 그림 주소를 읽는다. 지금 도면 기록이 있으면 그것을, 없으면 옛 주소 칸을 쓴다."""
    try:
        db = get_db()
        order = find_order(db, order_id)
        if not order:
            return _err("주문을 찾을 수 없습니다.", 404)
        current = get_current_blueprint(order)
        url = (current or {}).get("view_url") or (order.blueprint_image_url or None)
        return jsonify({"success": True, "url": url})
    except Exception:  # noqa: BLE001 — 무엇이 나도 500 으로 답한다
        log_handled_exception()
        return _err(_GENERIC_ERROR, 500)


@login_required
def api_delete_blueprint(order_id):
    """지금 도면 기록을 지우고, 예전 파일을 저장소에서 지우는 일(``STORAGE_DELETE``)을 예약한다."""
    db = get_db()
    user, denied = _require_policy()
    if denied:
        return denied
    try:
        order = find_order(db, order_id)
        if not order:
            return _err("주문을 찾을 수 없습니다.", 404)
        if get_current_blueprint(order) is None and not order.blueprint_image_url:
            return jsonify({"success": True, "error": None, "data": {"removed": False}})

        uid = getattr(user, "id", None)
        scope = hashlib.sha256(f"blueprint-delete:{order_id}".encode()).hexdigest()

        def _mutate(sess, locked):
            clear_current_blueprint(sess, locked[0], actor_user_id=uid)
            return {locked[0].id: [f"ORDER_DETAIL:{order_id}"]}

        result = execute_order_mutation(
            db, actor_user_id=uid, policy_id="STAFF_MUTATION", order_ids=[order_id],
            scope_hash=scope, request_hash=scope, mutation=_mutate,
        )
        delete_context = order_audit_context(order)
        log_access(
            describe_order_action(order_id=order_id, action="BLUEPRINT_DELETED", **delete_context),
            uid,
            auto_commit=False,
            action="BLUEPRINT_DELETED", target_type="order", target_id=int(order_id),
            detail=delete_context,
        )
        db.commit()
        resp = jsonify({"success": True, "error": None, "data": {
            "removed": True, "mutation_receipt": result.read_receipt_id}})
        for k, v in result.headers.items():
            resp.headers[k] = v
        return resp
    except Exception:  # noqa: BLE001 — 무엇이 나도 되감고 500 으로 답한다
        db.rollback()
        log_handled_exception()
        return _err(_GENERIC_ERROR, 500)


def _content_type(filename: str) -> str:
    """확장자에 맞는 그림 Content-Type 을 돌려준다(PUT 주소 서명용, 모르면 octet-stream)."""
    ext = filename.rsplit(".", 1)[1].lower() if "." in filename else ""
    return {
        "jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png",
        "gif": "image/gif", "webp": "image/webp",
    }.get(ext, "application/octet-stream")
