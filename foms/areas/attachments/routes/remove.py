"""첨부를 지우고 되살리는 주소."""

from flask import jsonify

from foms.areas.attachments.service.events import (
    ATTACHMENT_DELETED,
    ATTACHMENT_RESTORED,
    _actor_user_id,
    _current_user,
    _invalidate_attachment_caches,
    emit_attachment_event,
)
from foms.areas.attachments.service.permissions import can_delete_order_attachment
from foms.areas.attachments.service.purge import (
    _attachment_object_keys,
    _attachment_purge_rows,
    _enqueue_attachment_purge,
    _last_delete_retained_file,
)
from foms.areas.attachments.service.shape import serialize_attachment
from foms.areas.attachments.service.storage_delete import SKIPPED_STILL_REFERENCED
from foms.core.auth import login_required
from foms.core.clock import now_utc_naive
from foms.core.db import get_db
from foms.core.files import get_storage
from foms.services.attachment_visibility import include_deleted
from foms.services.error_logging import log_handled_exception
from foms.services.orders.drawing_key_safety import RETAIN_DRAWING_HISTORY, drawing_keys_in_use, split_deletable_keys
from models import Order, OrderAttachment


@login_required
def api_order_attachments_delete(order_id, attachment_id):
    """주문 첨부 삭제(ERP Beta) — tombstone + 이벤트 + 지연 blob 삭제 예약.

    row 를 지우지 않고 ``deleted_at``/``deleted_by_user_id`` 만 세운다(전역 필터가 이후 모든
    ORM SELECT 에서 제외). R2 blob 은 동기 삭제하지 않고 :data:`ATTACHMENT_PURGE_GRACE` 뒤
    ``STORAGE_DELETE`` outbox 로 예약하므로 그 사이에는 복구 API 로 되살릴 수 있다.
    """
    try:
        db = get_db()
        attachment = (
            db.query(OrderAttachment)
            .filter(OrderAttachment.id == attachment_id, OrderAttachment.order_id == order_id)
            .first()
        )
        if not attachment:
            return jsonify({"success": False, "message": "첨부파일을 찾을 수 없습니다."}), 404

        order = db.query(Order).filter(Order.id == order_id).first()
        current_user = _current_user()
        if not can_delete_order_attachment(current_user, order, attachment):
            return (
                jsonify(
                    {
                        "success": False,
                        "message": "첨부파일 삭제 권한이 없습니다. (관리자, 해당 주문 담당자, 업로드한 본인, 도면 칸은 도면팀만 가능)",
                    }
                ),
                403,
            )

        sd = order.structured_data if order is not None and isinstance(order.structured_data, dict) else {}
        storage_key = (attachment.storage_key or "").strip()
        current_keys = {
            (f.get("key") or "").strip()
            for f in (sd.get("drawing_current_files") or []) if isinstance(f, dict)
        }
        if storage_key and storage_key in current_keys:
            # 뚫기 게이트가 아니다(관리자도 같은 답) — 교체·전달 취소가 올바른 길이다.
            return jsonify({
                "success": False,
                "code": "DRAWING_IN_USE",
                "error": "DRAWING_IN_USE",
                "message": "지금 전달된 도면이라 첨부 탭에서 지울 수 없습니다. "
                           "한 장만 빼려면 도면 카드의 [빼기]를 쓰세요. "
                           "모두 거두려면 도면 작업실에서 전달을 취소해 주세요.",
            }), 409

        # 공통 판정: 이력에만 남은 교체된 옛 도면·참고사진 등은 행만 휴지통으로, 파일은 남긴다.
        reasons: dict[str, str] = {}
        purge_keys, _retained = split_deletable_keys(
            db, order_id, sd, _attachment_object_keys(attachment),
            scope="any", exclude_attachment_ids=[attachment.id], reasons_out=reasons,
        )
        file_retained = bool(storage_key) and storage_key not in purge_keys
        now = now_utc_naive()
        extra: dict = {"deleted_at": now.isoformat()}
        if file_retained:
            extra["file_retained"] = True
            extra["retained_reason"] = (
                RETAIN_DRAWING_HISTORY if storage_key in drawing_keys_in_use(sd)
                else reasons.get(storage_key, RETAIN_DRAWING_HISTORY)
            )
        attachment.deleted_at = now
        attachment.deleted_by_user_id = _actor_user_id()
        event = emit_attachment_event(db, attachment, ATTACHMENT_DELETED, extra=extra)
        if not file_retained:
            _enqueue_attachment_purge(db, attachment, event.id, now=now, only_keys=purge_keys)
        db.commit()
        _invalidate_attachment_caches()
        return jsonify({"success": True})
    except Exception as e:
        db = get_db()
        try:
            db.rollback()
        except Exception:
            log_handled_exception("order_routes rollback")
        log_handled_exception()
        return jsonify({"success": False, "message": str(e)}), 500


@login_required
def api_order_attachments_restore(order_id, attachment_id):
    """삭제(tombstone)된 주문 첨부 복구 — 삭제 API 의 대칭.

    유예가 남아 blob 삭제가 아직 ``PENDING`` 인 동안에만 복구할 수 있다. 복구는 예약된
    ``STORAGE_DELETE`` outbox 행을 제거하고 tombstone 을 해제한 뒤
    ``ATTACHMENT_RESTORED`` 이벤트를 남긴다. worker 가 이미 집어간(=blob 이 사라졌거나
    사라지는 중인) 첨부는 되살리면 깨진 링크가 되므로 409 로 거절한다.
    """
    try:
        db = get_db()
        attachment = include_deleted(
            db.query(OrderAttachment).filter(
                OrderAttachment.id == attachment_id,
                OrderAttachment.order_id == order_id,
            )
        ).first()
        if not attachment or attachment.deleted_at is None:
            return jsonify({"success": False, "message": "삭제된 첨부파일을 찾을 수 없습니다."}), 404

        order = db.query(Order).filter(Order.id == order_id).first()
        current_user = _current_user()
        if not can_delete_order_attachment(current_user, order, attachment):
            return (
                jsonify(
                    {
                        "success": False,
                        "message": "첨부파일 복구 권한이 없습니다. (관리자, 해당 주문 담당자, 업로드한 본인, 도면 칸은 도면팀만 가능)",
                    }
                ),
                403,
            )

        purge_rows = _attachment_purge_rows(db, attachment)
        # 유예 안에 같은 key 가 다시 쓰여 핸들러가 모든 예약을 건너뛰었으면(DONE 이지만 안 지움)
        # 파일은 남아 있다 — 파일 보존 휴지통 행과 같이 저장소를 확인해 되살린다.
        purge_all_skipped = bool(purge_rows) and all(
            row.status == "DONE"
            and isinstance(row.payload, dict)
            and row.payload.get(SKIPPED_STILL_REFERENCED)
            for row in purge_rows
        )
        if purge_all_skipped or (not purge_rows and _last_delete_retained_file(db, attachment)):
            # 파일을 남긴 휴지통 행(교체된 옛 도면 등) — 예약이 없는 것이 정상이다.
            # 파일이 실제로 있을 때만 되살린다(읽기 1회). 없으면 사실대로 거절.
            if not attachment.storage_key or not get_storage().object_exists(attachment.storage_key):
                return jsonify({
                    "success": False,
                    "message": "파일이 저장소에 없어 복구할 수 없습니다.",
                }), 409
        elif not purge_rows or any(row.status != "PENDING" for row in purge_rows):
            return (
                jsonify(
                    {
                        "success": False,
                        "message": "유예 기간이 지나 스토리지 파일이 이미 삭제되었습니다. 복구할 수 없습니다.",
                    }
                ),
                409,
            )

        for row in purge_rows:
            db.delete(row)  # 예약 취소 — dedupe 키도 함께 풀려 재삭제가 가능해진다.
        attachment.deleted_at = None
        attachment.deleted_by_user_id = None
        emit_attachment_event(db, attachment, ATTACHMENT_RESTORED)
        db.commit()
        _invalidate_attachment_caches()
        db.refresh(attachment)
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
        log_handled_exception()
        return jsonify({"success": False, "message": str(e)}), 500


NEW_VIEWS = {
    "attachments.api_order_attachments_delete": api_order_attachments_delete,
    "attachments.api_order_attachments_restore": api_order_attachments_restore,
}
