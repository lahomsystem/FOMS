"""Direct-upload endpoints for order attachments."""

from flask import jsonify, request, session
from foms.platform.db_lock_timeout import (
    SAVE_FAILED_MESSAGE,
    is_lock_wait_timeout,
    lock_wait_timeout_payload,
)
from foms.services.orders.regional_auto_share import TRANSFER_UPLOAD_FIELD, after_drawing_upload, is_transfer_upload
from foms.services.error_logging import log_handled_exception

from foms.web.auth import get_user_by_id, login_required
from foms.api.files.blueprint import (
    ASYNC_ATTACHMENT_THUMBNAIL,
    attachments_bp,
)
from foms.api.files.common import (
    allowed_erp_attachment_file,
    get_erp_media_max_size,
    parse_as_kind,
    parse_attachment_item_index,
    bind_as_log_id_for_upload,
    resolve_as_sort_order,
    resolve_attachment_category,
    serialize_attachment,
)
from foms.api.files.order_routes import ATTACHMENT_ADDED, emit_attachment_event
from foms.api.files.routes import build_file_view_url
from foms.services.files.upload_authz import (
    category_upload_allowed,
    parse_upload_folder,
    validate_upload_key,
)
from foms.services.files.drawing_upload_guard import ACK_FIELD as DRAWING_ACK_FIELD, drawing_final_ack_block
from foms.services.files.upload_policy import DIRECT_UPLOAD_ALLOWED_CONTENT_TYPES
from db import get_db
from foms.services.order_attachment_heic import is_heic_filename, schedule_order_attachment_post_upload
from foms.services.production.inspect_photos import is_inspect_photo_key
from foms.services.storage import get_storage
from models import Order, OrderAttachment


def _current_user():
    """세션 user_id 로 현재 사용자 로드(권한 판정용)."""
    uid = session.get("user_id")
    return get_user_by_id(uid) if uid else None


def _drawing_folder_for(folder, requested_category):
    """M10: category=drawing 인데 일반 첨부 폴더를 달라면 도면 폴더로 바꾼다.

    작업실 전달 창·공용 업로드 도우미(옛 캐시 JS 포함)가 ``orders/<id>/attachments`` 에
    category=drawing 으로 세션을 요청한다. 전달 필터는 ``attachments/`` 를 도면으로 보지
    않으므로 key 를 ``orders/<id>/drawing`` 아래로 발급한다. 다른 폴더는 손대지 않는다.
    권한 판정은 바뀐 폴더 기준이다(호출측이 재작성 뒤 ``parse_upload_folder`` 를 부른다).
    """
    if not isinstance(folder, str) or not isinstance(requested_category, str):
        return folder
    if requested_category.strip().lower() != "drawing":
        return folder
    parts = folder.strip().split("/")
    if len(parts) == 3 and parts[0] == "orders" and parts[1].isdigit() and parts[2] == "attachments":
        return f"orders/{parts[1]}/drawing"
    return folder


def _drawing_final_block_for_session(order_id, category, ack):
    """업로드 세션 발급 단계의 도면 최종본 확인(:func:`drawing_final_ack_block`). 주문이 없으면 통과."""
    if category != "drawing" or not order_id:
        return None
    order = get_db().query(Order).filter(Order.id == int(order_id)).first()
    if order is None:
        return None
    return drawing_final_ack_block(_current_user(), order, category, ack)


@attachments_bp.route("/upload/session", methods=["POST"])
@login_required
def api_upload_session():
    """Phase D: Direct R2 업로드용 세션 발급."""
    try:
        data = request.get_json(silent=True) or {}
        filename = data.get("filename")
        size = data.get("size", 0)
        folder = data.get("folder", "")

        if not filename or not isinstance(size, (int, float)) or size <= 0 or not folder:
            return jsonify({"success": False, "message": "filename, size, folder 필수가 필요합니다."}), 400
        if not isinstance(filename, str):
            filename = str(filename)

        folder = _drawing_folder_for(folder, data.get("category"))
        # UPLOAD-01: arbitrary folder 0 — 서버가 folder 를 완전 정규화·화이트리스트 검증한다.
        ok_folder, _order_id, norm_folder, category, folder_err = parse_upload_folder(folder)
        if not ok_folder:
            return jsonify({"success": False, "message": folder_err}), 400
        # UPLOAD-01: VIEWER 403 + 용도별 role/team (AUTH-01 정책 재사용).
        if not category_upload_allowed(_current_user(), category):
            return jsonify({"success": False, "message": "이 업로드를 수행할 권한이 없습니다."}), 403
        # R2 에 올리기 전에 확인한다 — complete 에서야 막으면 올린 파일이 고아로 남는다.
        blocked = _drawing_final_block_for_session(_order_id, category, data.get(DRAWING_ACK_FIELD))
        if blocked:
            return jsonify(blocked[0]), blocked[1]

        storage = get_storage()
        key = storage.generate_direct_upload_key(filename, norm_folder)
        ct = storage._get_content_type(filename)
        if ct not in DIRECT_UPLOAD_ALLOWED_CONTENT_TYPES:
            return jsonify({"success": False, "message": "허용되지 않은 파일 형식입니다."}), 400
        upload_url = storage.generate_presigned_put_url(key, ct, expires_in=900)
        if upload_url is None:
            return jsonify({"success": False, "message": "Direct upload는 R2/S3 환경에서만 사용 가능합니다."}), 400
        if not upload_url:
            return jsonify({"success": False, "message": "Presigned URL 생성 실패"}), 500

        max_size = get_erp_media_max_size(filename)
        if size > max_size:
            size_mb = max_size / (1024 * 1024)
            return jsonify({"success": False, "message": f"파일 크기가 너무 큽니다. 최대 {size_mb:.0f}MB"}), 400

        if not allowed_erp_attachment_file(filename, category):
            return jsonify({"success": False, "message": "허용되지 않은 파일 형식입니다."}), 400

        from datetime import datetime, timedelta, timezone

        expires_at = datetime.now(timezone.utc) + timedelta(seconds=900)
        return jsonify(
            {
                "success": True,
                "upload_url": upload_url,
                "key": key,
                # PUT 은 서명한 Content-Type 과 같아야 한다 — PC 크롬은 HEIC 의 file.type 을 비워 보낸다.
                "content_type": ct,
                "expires_at": expires_at.isoformat().replace("+00:00", "Z"),
            }
        )
    except Exception as e:
        log_handled_exception()
        return jsonify({"success": False, "message": str(e)}), 500


@attachments_bp.route("/upload/session/batch", methods=["POST"])
@login_required
def api_upload_session_batch():
    """Phase D: Direct R2 다중 업로드용 세션 발급."""
    try:
        data = request.get_json(silent=True) or {}
        files = data.get("files", [])
        folder = data.get("folder", "")
        if not files or not isinstance(files, list):
            return jsonify({"success": False, "message": "files 리스트가 필요합니다."}), 400

        folder = _drawing_folder_for(folder, data.get("category"))
        # UPLOAD-01: arbitrary folder 0 — 완전 정규화·화이트리스트 검증.
        ok_folder, _order_id, norm_folder, category, folder_err = parse_upload_folder(folder)
        if not ok_folder:
            return jsonify({"success": False, "message": folder_err}), 400
        # UPLOAD-01: VIEWER 403 + 용도별 role/team (AUTH-01 정책 재사용).
        if not category_upload_allowed(_current_user(), category):
            return jsonify({"success": False, "message": "이 업로드를 수행할 권한이 없습니다."}), 403
        # R2 에 올리기 전에 확인한다 — complete 에서야 막으면 올린 파일이 고아로 남는다.
        blocked = _drawing_final_block_for_session(_order_id, category, data.get(DRAWING_ACK_FIELD))
        if blocked:
            return jsonify(blocked[0]), blocked[1]

        storage = get_storage()
        sessions = []

        from datetime import datetime, timedelta, timezone

        expires_at = datetime.now(timezone.utc) + timedelta(seconds=900)
        expires_at_str = expires_at.isoformat().replace("+00:00", "Z")

        for file_data in files:
            filename = file_data.get("filename")
            size = file_data.get("size", 0)
            raw_client_id = file_data.get("client_id")
            client_id = raw_client_id if isinstance(raw_client_id, str) and len(raw_client_id) <= 128 else None

            if not filename or not isinstance(size, (int, float)) or size <= 0:
                continue
            if size > get_erp_media_max_size(filename):
                continue
            if not allowed_erp_attachment_file(filename, category):
                continue

            key = storage.generate_direct_upload_key(filename, norm_folder)
            ct = storage._get_content_type(filename)
            if ct not in DIRECT_UPLOAD_ALLOWED_CONTENT_TYPES:
                continue
            upload_url = storage.generate_presigned_put_url(key, ct, expires_in=900)
            if not upload_url:
                continue

            session_payload = {
                "filename": filename,
                "upload_url": upload_url,
                "key": key,
                "content_type": ct,
                "expires_at": expires_at_str,
            }
            if client_id:
                session_payload["client_id"] = client_id
            sessions.append(session_payload)

        return jsonify({"success": True, "sessions": sessions})
    except Exception as e:
        log_handled_exception()
        return jsonify({"success": False, "message": str(e)}), 500


@attachments_bp.route("/orders/<int:order_id>/attachments/complete", methods=["POST"])
@login_required
def api_order_attachments_complete(order_id):
    """Phase D: Direct R2 업로드 완료 후 DB 등록."""
    try:
        data = request.get_json(silent=True) or {}
        key = data.get("key")
        filename = data.get("filename")
        category = resolve_attachment_category("", data.get("category", "measurement"))
        ok, item_index, err = parse_attachment_item_index(data.get("item_index"))
        if not ok:
            return jsonify({"success": False, "message": err}), 400

        if not key or not filename:
            return jsonify({"success": False, "message": "key, filename 필수가 필요합니다."}), 400
        if not isinstance(key, str):
            key = str(key)
        if not isinstance(filename, str):
            filename = str(filename)

        # UPLOAD-01: arbitrary folder 0 + 대상 order 일치 — substring 검사가 아닌 완전 정규화.
        ok_key, key_category, key_err = validate_upload_key(key, order_id)
        if not ok_key:
            return jsonify({"success": False, "message": key_err}), 400
        # UPLOAD-01: VIEWER 403 + 용도별 role/team (key 의 실제 저장 위치 기준).
        if not category_upload_allowed(_current_user(), key_category):
            return jsonify({"success": False, "message": "이 업로드를 수행할 권한이 없습니다."}), 403

        storage = get_storage()
        if not storage.object_exists(key):
            return (
                jsonify({"success": False, "message": "업로드된 파일을 찾을 수 없습니다. 먼저 PUT으로 업로드하세요."}),
                404,
            )
        if not allowed_erp_attachment_file(filename, category):
            return jsonify({"success": False, "message": "허용되지 않은 파일 형식입니다."}), 400

        db = get_db()
        order = db.query(Order).filter(Order.id == order_id).first()
        if not order:
            return jsonify({"success": False, "message": "주문을 찾을 수 없습니다."}), 404
        if is_inspect_photo_key(db, key):  # 첨부로 등록하면 첨부 지우기로 검수 사진 파일을 없앨 수 있게 된다
            return jsonify({"success": False, "message": "검수 사진은 첨부로 등록할 수 없습니다."}), 400
        blocked = drawing_final_ack_block(_current_user(), order, key_category, data.get(DRAWING_ACK_FIELD))
        if blocked:
            return jsonify(blocked[0]), blocked[1]

        # AS-FRESH-01: form 업로드와 같은 검증을 direct 경로에도 건다(경로별 결합 갈림 방지).
        ok_log, as_log_id, log_err = bind_as_log_id_for_upload(
            db, order, category, data.get("as_log_id"), _current_user()
        )
        if not ok_log:
            return jsonify({"success": False, "message": log_err}), 400
        ok_sort, sort_order, sort_err = resolve_as_sort_order(
            db, order_id, category, as_log_id, data.get("sort_order")
        )
        if not ok_sort:
            return jsonify({"success": False, "message": sort_err}), 400

        file_type = storage.get_file_type(filename)
        file_size = 0
        used_client_size = False
        client_size = data.get("size")
        max_size = get_erp_media_max_size(filename)
        if client_size is not None:
            try:
                size_value = int(client_size)
                if 0 <= size_value <= max_size:
                    file_size = size_value
                    used_client_size = True
            except (TypeError, ValueError):
                pass
        if not used_client_size and storage.storage_type in ["r2", "s3"]:
            try:
                resp = storage.client.head_object(Bucket=storage.bucket_name, Key=key)
                file_size = resp.get("ContentLength", 0)
            except Exception:
                log_handled_exception("direct_upload head_object size")

        attachment = OrderAttachment(
            order_id=order_id,
            filename=filename,
            file_type=file_type,
            category=category,
            item_index=item_index,
            as_log_id=as_log_id,
            sort_order=sort_order,
            as_kind=parse_as_kind(data.get("as_kind"), category),
            file_size=file_size,
            storage_key=key,
            thumbnail_key=None,
            user_id=session.get("user_id"),
        )
        db.add(attachment)
        # ATTACH-LIFE-01: direct upload 도 업로드 API 와 동일하게 ATTACHMENT_ADDED 를 남긴다.
        emit_attachment_event(db, attachment, ATTACHMENT_ADDED)
        db.commit()
        if category == "drawing":
            # 도면팀 넘기기 창 업로드는 표지로 걸러 낸다. 직접 올린 도면만 관리자에게 묻는다(예외는 삼킴).
            if not is_transfer_upload(data.get(TRANSFER_UPLOAD_FIELD)):
                after_drawing_upload(db, order, [attachment.id])
        # Tier B(첨부): 첨부를 읽는 도메인 family만 무효화(history 제외).
        from foms.services.common.dashboard_cache import (
            ATTACHMENT_DASHBOARD_FAMILIES,
            invalidate_dashboard_families,
        )

        invalidate_dashboard_families(*ATTACHMENT_DASHBOARD_FAMILIES)
        db.refresh(attachment)
        storage_key = getattr(attachment, "storage_key", None)
        thumbnail_key = getattr(attachment, "thumbnail_key", None)
        # HEIC 는 썸네일 설정과 상관없이 JPEG 로 바꾼다(끝나면 썸네일까지) — SPEC 2026-11-04-heic-to-jpeg §2-2.
        if file_type == "image" and storage_key and not thumbnail_key and (
            ASYNC_ATTACHMENT_THUMBNAIL or is_heic_filename(storage_key)
        ):
            schedule_order_attachment_post_upload(attachment.id, storage_key)

        payload = serialize_attachment(
            attachment,
            order=order,
            user=get_user_by_id(session.get("user_id")) if session.get("user_id") else None,
        )
        payload["view_url"] = build_file_view_url(storage_key) if storage_key else ""
        return jsonify({"success": True, "attachment": payload})
    except Exception as e:
        db = get_db()
        try:
            db.rollback()
        except Exception:
            log_handled_exception("direct_upload rollback")
        if is_lock_wait_timeout(e):
            log_handled_exception("direct_upload lock wait timeout")
            return jsonify(lock_wait_timeout_payload()), 503
        log_handled_exception()
        return jsonify({"success": False, "error": SAVE_FAILED_MESSAGE, "message": SAVE_FAILED_MESSAGE}), 500


__all__ = [
    "api_order_attachments_complete",
    "api_upload_session",
    "api_upload_session_batch",
]
