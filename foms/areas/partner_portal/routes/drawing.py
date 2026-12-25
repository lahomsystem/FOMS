"""협력사가 도면을 승인하고 받고 수정을 요청하는 주소."""

from __future__ import annotations

import os

from flask import g, jsonify, request

from foms.api.files.common import get_erp_media_max_size
from foms.api.notifications import invalidate_badge_cache_for_user_ids, resolve_notification_recipient_user_ids
from foms.api.partner import _fail, _own_order
from foms.areas.partner_portal.routes.channel_push import auto_drawing_push
from foms.areas.partner_portal.service.drawing_confirm import (
    PartnerConfirmError,
    approve_partner_drawing,
    confirm_partner_drawing_receipt,
)
from foms.areas.partner_portal.service.revision import PartnerRevisionError, REVISION_FOLDER, request_partner_revision
from foms.core.db import get_db
from foms.services.auth.partner_scope import partner_required
from foms.services.common.dashboard_cache import (
    DASHBOARD_FAMILY_DRAWING,
    DASHBOARD_FAMILY_ORDERS,
    invalidate_dashboard_families,
)
from foms.services.error_logging import log_handled_exception
from foms.services.files.heic_convert import jpeg_if_heic
from foms.services.notifications.push_sender import enqueue_push_for_notification
from foms.services.notifications.realtime_notifications import emit_erp_notification_to_users
from foms.services.orders.drawing_gate_followups import invalidate_after_drawing_revision
from foms.services.orders.order_transition_service import TransitionError
from foms.services.orders.revision import RevisionError
from foms.services.storage import get_storage
from models import Order


@partner_required
def approve_drawing(order_id: int):
    """"이대로 만들어 주세요" — 고객컨펌 승인 → 생산(:func:`approve_partner_drawing`)."""
    db = get_db()
    payload = request.get_json(silent=True) or {}
    key = str(payload.get("idempotency_key") or request.headers.get("Idempotency-Key") or "")[:64] or None
    try:
        approve_partner_drawing(db, g.current_user, order_id, idempotency_key=key, options=payload.get("options"))
        db.commit()
    except PartnerConfirmError as exc:
        db.rollback()
        return _fail(str(exc), exc.status)
    except (TransitionError, RevisionError):
        db.rollback()
        log_handled_exception("partner approve drawing transition")
        return _fail("지금은 처리할 수 없습니다. 화면을 새로고침한 뒤 다시 시도해 주세요.", 409)
    invalidate_dashboard_families(DASHBOARD_FAMILY_ORDERS)
    # 승인 뒤 발주방에 한 번 자동으로 보낸다(사용자 결정 2026-10-29) — 실패해도 승인은 그대로, 다시 보내기는 버튼.
    push_note = auto_drawing_push(db, g.current_user, order_id)
    return jsonify({"success": True, "data": {"order_id": order_id, "push_note": push_note}, "error": None})


@partner_required
def confirm_drawing_receipt(order_id: int):
    """보낸 도면 확인(받음) — 고객컨펌으로. 본문 ``final_drawing_keys``(선택)는 진행할 도면만(설계서 2026-11-09)."""
    db = get_db()
    try:
        confirm_partner_drawing_receipt(db, g.current_user, order_id, request.get_json(silent=True))
        db.commit()
    except PartnerConfirmError as exc:
        db.rollback()
        return _fail(str(exc), exc.status)
    except (TransitionError, RevisionError):
        db.rollback()
        log_handled_exception("partner drawing receipt transition")
        return _fail("지금은 처리할 수 없습니다. 화면을 새로고침한 뒤 다시 시도해 주세요.", 409)
    # 도면 상태 · 단계(DRAWING→CONFIRM)가 바뀐다 — 직원 고객컨펌 완료와 같은 범위의 목록을 비운다.
    invalidate_dashboard_families(DASHBOARD_FAMILY_ORDERS, DASHBOARD_FAMILY_DRAWING)
    return jsonify({"success": True, "data": {"order_id": order_id}, "error": None})


MAX_PHOTOS = 10
_PHOTO_EXTS = frozenset({"jpg", "jpeg", "png", "webp", "heic", "gif"})


def _upload_photos(order_id: int, folder: str) -> list[dict]:
    """요청의 ``photos`` 를 검사해 서버에서 올린다. 반환 ``[{key, filename, file_type, size}]``.

    Raises:
        PartnerRevisionError: 형식·크기·개수 위반(400) — 호출자가 메시지를 그대로 보여 준다.
    """
    files = [f for f in request.files.getlist("photos") if f and f.filename]
    if len(files) > MAX_PHOTOS:
        raise PartnerRevisionError(f"사진은 {MAX_PHOTOS}장까지 올릴 수 있습니다.", 400)
    storage = get_storage()
    out = []
    for f in files:
        f, heic_error = jpeg_if_heic(f)  # 수정 요청 · AS 사진도 HEIC 는 JPEG 로(SPEC 2026-11-04-heic-to-jpeg §2-3)
        if heic_error:
            raise PartnerRevisionError(heic_error, 400)
        ext = f.filename.rsplit(".", 1)[-1].lower() if "." in f.filename else ""
        if ext not in _PHOTO_EXTS:
            raise PartnerRevisionError("사진(jpg · png · webp)만 올릴 수 있습니다.", 400)
        f.seek(0, os.SEEK_END)
        size = f.tell()
        f.seek(0)
        if size > get_erp_media_max_size(f.filename):
            raise PartnerRevisionError("사진이 너무 큽니다.", 400)
        result = storage.upload_file(f, f.filename, f"orders/{order_id}/{folder}")
        if not result.get("success"):
            raise PartnerRevisionError("사진을 올리지 못했습니다. 잠시 뒤 다시 시도해 주세요.", 502)
        out.append({"key": result.get("key"), "filename": f.filename,
                    "file_type": storage.get_file_type(f.filename), "size": size})
    return out


@partner_required
def request_revision(order_id: int):
    """도면 수정 요청(multipart: ``note``, ``photos``) — 직원 수정 요청과 같은 효과."""
    db = get_db()
    if _own_order(db, order_id) is None:
        return _fail("주문을 찾을 수 없습니다.", 404)
    try:
        photos = _upload_photos(order_id, REVISION_FOLDER)
        notification = request_partner_revision(
            db, g.current_user, order_id, request.form.get("note"),
            [{"key": p["key"], "filename": p["filename"]} for p in photos],
        )
        db.commit()
    except PartnerRevisionError as exc:
        db.rollback()
        return _fail(str(exc), exc.status)
    except RevisionError:
        db.rollback()
        log_handled_exception("partner revision request")
        return _fail("지금은 처리할 수 없습니다. 화면을 새로고침한 뒤 다시 시도해 주세요.", 409)
    # 커밋 뒤: 직원 수정 요청과 같은 알림 경로(웹 푸시 · 배지 · 도면팀 확인 창).
    enqueue_push_for_notification(notification.id, db=db)
    recipients = resolve_notification_recipient_user_ids(
        db, target_team="DRAWING", target_manager_name=None, include_admin=True)
    invalidate_badge_cache_for_user_ids(recipients)
    order = db.query(Order).filter(Order.id == order_id).first()
    invalidate_after_drawing_revision(order)
    emit_erp_notification_to_users(recipients, {
        "notification_id": notification.id,
        "order_id": order_id,
        "notification_type": "DRAWING_REVISION",
        "title": notification.title,
        "message": notification.message,
        "created_by_name": notification.created_by_name,
        "interrupt": True,
    })
    return jsonify({"success": True, "data": {"order_id": order_id}, "error": None})
