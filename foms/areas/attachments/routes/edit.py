"""첨부의 이름 · 종류 · 차례를 고치는 주소."""

from flask import jsonify, request

from foms.areas.attachments.schemas.categories import parse_attachment_item_index
from foms.areas.attachments.service.events import (
    ATTACHMENT_META_UPDATED,
    _current_user,
    _invalidate_attachment_caches,
    emit_attachment_event,
)
from foms.areas.attachments.service.permissions import (
    can_modify_order_attachment,
    can_reorder_order_attachments,
    user_may_reorder_attachments,
)
from foms.areas.attachments.service.shape import serialize_attachment
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.error_logging import log_handled_exception
from models import Order, OrderAttachment


def _parse_patch_as_kind(raw) -> tuple:
    """PATCH 의 as_kind 값. 'drawing' → 'drawing', null · '' · 'photo' → None(사진), 그 밖은 오류.

    Returns:
        ``(ok, 값|None, 오류문구|None)``.
    """
    if raw is None:
        return True, None, None
    text = str(raw).strip().lower() if isinstance(raw, str) else None
    if text == "drawing":
        return True, "drawing", None
    if text in ("", "photo"):
        return True, None, None
    return False, None, "as_kind 는 'drawing' 또는 null(사진) 이어야 합니다."


@login_required
def api_order_attachments_patch(order_id, attachment_id):
    """주문 첨부 메타 수정(제품 항목 연결/해제 · AS 첨부 사진/도면 바꾸기)."""
    try:
        payload = request.get_json(silent=True) or {}
        has_kind = "as_kind" in payload
        if "item_index" not in payload and not has_kind:
            return jsonify({"success": False, "message": "item_index 필드가 필요합니다."}), 400
        item_index = None
        has_item = "item_index" in payload
        if has_item:
            ok, item_index, err = parse_attachment_item_index(payload.get("item_index"))
            if not ok:
                return jsonify({"success": False, "message": err}), 400
        new_kind = None
        if has_kind:
            ok, new_kind, err = _parse_patch_as_kind(payload.get("as_kind"))
            if not ok:
                return jsonify({"success": False, "message": err}), 400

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
        # 사진/도면 바꾸기만이면 첨부 순서 바꾸기 권한자(사무실)도 된다 — 남이 올린 AS 첨부 정리(ASKIND-01)
        kind_only_by_office = has_kind and not has_item and can_reorder_order_attachments(current_user, order)
        if not kind_only_by_office and not can_modify_order_attachment(current_user, order, attachment):
            return (
                jsonify(
                    {
                        "success": False,
                        "message": "첨부파일 수정 권한이 없습니다. (관리자, 해당 주문 담당자, 또는 업로드한 본인만 가능)",
                    }
                ),
                403,
            )
        if has_kind and attachment.category != "as":
            return jsonify({"success": False, "message": "AS 첨부만 사진/도면을 바꿀 수 있습니다."}), 400
        if has_item:
            previous_item_index = getattr(attachment, "item_index", None)
            setattr(attachment, "item_index", item_index)
            if previous_item_index != item_index:
                # no-op PATCH 는 이벤트를 만들지 않는다(타임라인 노이즈 0).
                emit_attachment_event(
                    db,
                    attachment,
                    ATTACHMENT_META_UPDATED,
                    extra={"field": "item_index", "from": previous_item_index, "to": item_index},
                )
        if has_kind:
            previous_kind = attachment.as_kind
            attachment.as_kind = new_kind
            if previous_kind != new_kind:
                emit_attachment_event(
                    db,
                    attachment,
                    ATTACHMENT_META_UPDATED,
                    extra={"field": "as_kind", "from": previous_kind, "to": new_kind},
                )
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


def _parse_reorder_as_log_id(payload: dict) -> tuple:
    """reorder 요청의 as_log_id 필드. 생략 금지, JSON null 은 미결합 그룹.

    Returns:
        ``(ok, group_id|None, 오류문구|None)``.
    """
    if not isinstance(payload, dict) or "as_log_id" not in payload:
        return False, None, "as_log_id 필드가 필요합니다."
    raw = payload.get("as_log_id")
    if raw is None:
        return True, None, None
    if not isinstance(raw, str) or not raw.strip():
        return False, None, "as_log_id 가 올바르지 않습니다."
    group_id = raw.strip()
    if len(group_id) > 64:
        return False, None, "as_log_id 가 올바르지 않습니다."
    return True, group_id, None


def _parse_reorder_ids(raw) -> tuple:
    """reorder 요청의 ids 배열(중복 없는 int).

    Returns:
        ``(ids|None, 오류문구|None)``.
    """
    if not isinstance(raw, list):
        return None, "ids 는 배열이어야 합니다."
    ids: list[int] = []
    for item in raw:
        if isinstance(item, bool) or not isinstance(item, int):
            return None, "ids 는 첨부 id(정수) 배열이어야 합니다."
        if item in ids:
            return None, "ids 에 중복이 있습니다."
        ids.append(item)
    return ids, None


@login_required
def api_order_attachments_reorder(order_id):
    """같은 AS 기록 그룹의 첨부 순서를 저장한다 (AS-SORT-01).

    ``ids`` 는 그 그룹의 살아 있는 AS 첨부 전부의 순열이어야 한다. 빠진 id·다른
    그룹·다른 주문은 400. ADMIN·MANAGER·CS(라홈/하우드)·주문 담당자가 아니면
    파일별 수정 권한(업로더)을 전건 통과해야 하며, 하나라도 거부면 403(부분 저장 없음).
    """
    try:
        payload = request.get_json(silent=True) or {}
        ok_log, group_id, log_err = _parse_reorder_as_log_id(payload)
        if not ok_log:
            return jsonify({"success": False, "message": log_err}), 400
        ids, id_err = _parse_reorder_ids(payload.get("ids"))
        if id_err:
            return jsonify({"success": False, "message": id_err}), 400

        db = get_db()
        order = db.query(Order).filter(Order.id == order_id).first()
        if not order:
            return jsonify({"success": False, "message": "주문을 찾을 수 없습니다."}), 404

        query = db.query(OrderAttachment).filter(
            OrderAttachment.order_id == order_id,
            OrderAttachment.category == "as",
        )
        if group_id is None:
            query = query.filter(OrderAttachment.as_log_id.is_(None))
        else:
            query = query.filter(OrderAttachment.as_log_id == group_id)
        live = query.all()
        live_by_id = {att.id: att for att in live}
        if set(ids) != set(live_by_id):
            return jsonify({
                "success": False,
                "message": "이 기록의 첨부 목록과 일치하지 않습니다.",
            }), 400

        current_user = _current_user()
        if not user_may_reorder_attachments(current_user, order, live):
            return jsonify({
                "success": False,
                "message": "첨부파일 순서 변경 권한이 없습니다.",
            }), 403

        for index, att_id in enumerate(ids):
            live_by_id[att_id].sort_order = index
        if ids:
            emit_attachment_event(
                db,
                live_by_id[ids[0]],
                ATTACHMENT_META_UPDATED,
                extra={"field": "sort_order", "ids": ids, "as_log_id": group_id},
            )
        db.commit()
        _invalidate_attachment_caches()
        ordered = [live_by_id[att_id] for att_id in ids]
        return jsonify({
            "success": True,
            "attachments": [
                serialize_attachment(att, order=order, user=current_user)
                for att in ordered
            ],
        })
    except Exception as e:
        db = get_db()
        try:
            db.rollback()
        except Exception:
            log_handled_exception("order_routes reorder rollback")
        log_handled_exception()
        return jsonify({"success": False, "message": str(e)}), 500


NEW_VIEWS = {
    "attachments.api_order_attachments_patch": api_order_attachments_patch,
    "attachments.api_order_attachments_reorder": api_order_attachments_reorder,
}
