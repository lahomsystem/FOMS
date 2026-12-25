"""서버를 거쳐 첨부를 올리는 주소."""

import logging
import os
from typing import Any

from flask import jsonify, request, session

from foms.areas.attachments.routes.common import signed_in_user
from foms.areas.attachments.schemas.categories import (
    DRAWING_ATTACHMENT_EXTRA_EXTENSIONS,
    allowed_erp_attachment_file,
    normalize_attachment_category,
    parse_as_kind,
    parse_attachment_item_index,
)
from foms.areas.attachments.schemas.upload_keys import category_upload_allowed
from foms.areas.attachments.schemas.upload_policy import ERP_MEDIA_ALLOWED_EXTENSIONS
from foms.areas.attachments.service.events import (
    ATTACHMENT_ADDED,
    emit_attachment_event,
    invalidate_attachment_caches,
)
from foms.areas.attachments.service.shape import (
    bind_as_log_id_for_upload,
    get_erp_media_max_size,
    resolve_as_sort_order,
    serialize_attachment,
)
from foms.areas.attachments.service.thumbnail import schedule_order_attachment_thumbnail_generation
from foms.areas.files.service.heic import jpeg_if_heic
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.core.files import get_storage
from foms.platform.db_lock_timeout import SAVE_FAILED_MESSAGE, is_lock_wait_timeout, lock_wait_timeout_payload
from foms.services.error_logging import log_handled_exception
from foms.services.files.drawing_upload_guard import ACK_FIELD as DRAWING_ACK_FIELD, drawing_final_ack_block
from foms.services.orders.as_drawing import drawing_starter_may_upload_as_photo
from foms.services.orders.as_upload_anchor import lock_as_upload_anchor
from foms.services.orders.regional_auto_share import TRANSFER_UPLOAD_FIELD, after_drawing_upload, is_transfer_upload
from models import Order, OrderAttachment

logger = logging.getLogger("foms.api.files.order_routes")


def _discard_uploaded_files(storage: Any, keys: list) -> None:
    """DB 에 적지 못한 올린 파일을 지운다. 지우기가 실패해도 기록만 남기고 넘어간다."""
    for key in keys:
        if not key:
            continue
        try:
            storage.delete_file(key)
        except Exception:
            log_handled_exception(f"order_routes 올린 파일 지우기 실패: {key}")


@login_required
def api_order_attachments_upload(order_id):
    """주문 첨부 업로드(ERP Beta 사진/동영상)."""
    try:
        if "file" not in request.files:
            return jsonify({"success": False, "message": "파일이 없습니다."}), 400
        file = request.files["file"]
        if not file or file.filename == "":
            return jsonify({"success": False, "message": "파일명이 없습니다."}), 400
        # 아이폰 원본(HEIC)은 JPEG 로 바꿔 받는다 — 협력사 업로드와 같은 공용 변환(SPEC 2026-11-04-heic-to-jpeg §2-2).
        file, heic_error = jpeg_if_heic(file)
        if heic_error:
            return jsonify({"success": False, "message": heic_error}), 400

        category = normalize_attachment_category(request.form.get("category", "measurement"))
        if not category:
            return jsonify({"success": False, "message": "유효하지 않은 첨부 카테고리입니다."}), 400
        # UPLOAD-01: VIEWER 403 + 용도별 role/team (direct 경로와 동일 방어). folder 는 서버 생성.
        # 완료 주문 AS 도면(사용자 2026-11-11 "AS 도면 시작 창에서만"): 도면팀의 AS 사진은 주문을 읽은 뒤
        # 본인이 접수까지 하고 연 차수인지 보고 따로 판정한다 — 그 밖은 지금처럼 403.
        as_starter_check = False
        if not category_upload_allowed(signed_in_user(), category):
            if category != "as":
                return jsonify({"success": False, "message": "이 업로드를 수행할 권한이 없습니다."}), 403
            as_starter_check = True
        ok, item_index, err = parse_attachment_item_index(request.form.get("item_index"))
        if not ok:
            return jsonify({"success": False, "message": err}), 400

        if not allowed_erp_attachment_file(file.filename, category):
            allowed_exts = set(ERP_MEDIA_ALLOWED_EXTENSIONS)
            if category == "drawing":
                allowed_exts |= DRAWING_ATTACHMENT_EXTRA_EXTENSIONS
            allowed_exts_str = ", ".join(sorted(allowed_exts))
            return jsonify({"success": False, "message": f"허용되지 않은 파일 형식입니다. 지원 형식: {allowed_exts_str}"}), 400

        file.seek(0, os.SEEK_END)
        file_size = file.tell()
        file.seek(0)
        max_size = get_erp_media_max_size(file.filename)
        if file_size > max_size:
            size_mb = max_size / (1024 * 1024)
            return jsonify({"success": False, "message": f"파일 크기가 너무 큽니다. 최대 {size_mb:.0f}MB까지 업로드 가능합니다."}), 400

        db = get_db()
        order = db.query(Order).filter(Order.id == order_id).first()
        if not order:
            return jsonify({"success": False, "message": "주문을 찾을 수 없습니다."}), 404
        if as_starter_check and not drawing_starter_may_upload_as_photo(
            signed_in_user(), order.structured_data if isinstance(order.structured_data, dict) else {},
            request.form.get("as_log_id"),
        ):
            return jsonify({"success": False, "message": "이 업로드를 수행할 권한이 없습니다."}), 403
        blocked = drawing_final_ack_block(signed_in_user(), order, category, request.form.get(DRAWING_ACK_FIELD))
        if blocked:
            return jsonify(blocked[0]), blocked[1]

        # AS-FRESH-01: 어느 AS 기록의 파일인지(선택). 주문 로드 후에 검증한다 —
        # 항목 존재 확인이 structured_data 를 필요로 한다.
        ok_log, as_log_id, log_err = bind_as_log_id_for_upload(
            db, order, category, request.form.get("as_log_id"), signed_in_user()
        )
        if not ok_log:
            return jsonify({"success": False, "message": log_err}), 400
        ok_sort, _sort_probe, sort_err = resolve_as_sort_order(
            db, order_id, category, as_log_id, request.form.get("sort_order")
        )
        if not ok_sort:
            return jsonify({"success": False, "message": sort_err}), 400

        storage = get_storage()
        filename = file.filename
        # 올리기 전에 형식부터 가른다 — 올린 뒤에 걸러 내면 R2 에 주인 없는 파일이 남는다.
        file_type = storage.get_file_type(filename)
        if category == "drawing":
            if file_type not in ["image", "video", "file"]:
                return jsonify({"success": False, "message": "지원되지 않는 도면 파일 형식입니다."}), 400
        elif file_type not in ["image", "video"]:
            return jsonify({"success": False, "message": "이미지/동영상만 업로드 가능합니다."}), 400

        # 연결 놓기: 읽기 · 검증을 끝낸 트랜잭션을 닫고 R2 를 부른다(AS 앵커 기록도 여기서 확정).
        # 주문 · 순서 번호는 올린 뒤 새 트랜잭션에서 다시 읽는다.
        db.commit()

        # M10: 도면은 도면 폴더에 둔다 — 전달 필터(drawing_transfer._is_drawing_key)가
        # attachments/ 를 도면으로 보지 않아 전달 창에서 올린 도면이 전달에서 빠졌다.
        # 썸네일도 같은 folder 를 쓴다.
        folder = f"orders/{order_id}/drawing" if category == "drawing" else f"orders/{order_id}/attachments"
        result = storage.upload_file(file, filename, folder)
        if not result.get("success"):
            return jsonify({"success": False, "message": "파일 업로드 실패: " + result.get("message", "알 수 없는 오류")}), 500

        storage_key = result.get("key")

        # 새 트랜잭션: 주문과 순서 번호를 다시 읽어 적는다. 적다가 실패하면 올린 파일을 지운다.
        try:
            order = db.query(Order).filter(Order.id == order_id).first()  # perf-ok: 요청 하나에 한 번 다시 읽음(반복문 아님)
            if not order:
                _discard_uploaded_files(storage, [storage_key])
                return jsonify({"success": False, "message": "주문을 찾을 수 없습니다."}), 404
            if category == "as":
                # 첫 commit 으로 풀린 주문 단위 잠금을 다시 잡은 뒤 번호를 센다(같은 키 — 두 장이 같은 번호를 받지 않게).
                lock_as_upload_anchor(db, order_id)
            ok_sort, sort_order, sort_err = resolve_as_sort_order(
                db, order_id, category, as_log_id, request.form.get("sort_order")
            )
            if not ok_sort:
                _discard_uploaded_files(storage, [storage_key])
                return jsonify({"success": False, "message": sort_err}), 400
            attachment = OrderAttachment(
                order_id=order_id,
                filename=filename,
                file_type=file_type,
                category=category,
                item_index=item_index,
                as_log_id=as_log_id,
                sort_order=sort_order,
                as_kind=parse_as_kind(request.form.get("as_kind"), category),
                file_size=file_size,
                storage_key=storage_key,
                user_id=session.get("user_id"),
            )
            db.add(attachment)
            emit_attachment_event(db, attachment, ATTACHMENT_ADDED, actor_id=session.get("user_id"))
            db.commit()
        except Exception:
            try:
                db.rollback()
            except Exception:
                log_handled_exception("order_routes rollback")
            _discard_uploaded_files(storage, [storage_key])
            raise
        if category == "drawing":
            # 도면팀 넘기기 창 업로드는 표지로 걸러 낸다. 직접 올린 도면만 관리자에게 묻는다(예외는 삼킴).
            if not is_transfer_upload(request.form.get(TRANSFER_UPLOAD_FIELD)):
                after_drawing_upload(db, order, [attachment.id])
        invalidate_attachment_caches()
        db.refresh(attachment)
        if file_type == "image" and storage_key:
            schedule_order_attachment_thumbnail_generation(attachment.id, storage_key)

        current_user = signed_in_user()
        return jsonify(
            {
                "success": True,
                "attachment": serialize_attachment(attachment, order=order, user=current_user),
            }
        )
    except Exception as e:
        db = get_db()
        try:
            db.rollback()
        except Exception:
            log_handled_exception("order_routes rollback")
        if is_lock_wait_timeout(e):
            logger.warning("order attachment upload lock wait timeout (order_id=%s)", order_id, exc_info=True)
            return jsonify(lock_wait_timeout_payload()), 503
        log_handled_exception()
        # error 칸도 채운다 — 업로드 프런트는 error 가 있는 본문만 화면에 살린다.
        return jsonify({"success": False, "error": SAVE_FAILED_MESSAGE, "message": SAVE_FAILED_MESSAGE}), 500


NEW_VIEWS = {"attachments.api_order_attachments_upload": api_order_attachments_upload}
