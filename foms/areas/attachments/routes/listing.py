"""주문의 첨부 목록을 주는 주소."""

from flask import jsonify, request

from foms.areas.attachments.schemas.categories import normalize_attachment_category, parse_attachment_item_index
from foms.areas.attachments.service.events import _current_user
from foms.areas.attachments.service.permissions import can_manage_order_attachments
from foms.areas.attachments.service.shape import serialize_attachment
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.attachment_visibility import include_deleted
from foms.services.construction.done_photos import mark_signatures
from foms.services.drawing_confirm_cleanup import (
    exclude_superseded_drawing_rows,
    is_superseded_drawing_row,
    superseded_drawing_keys,
)
from foms.services.error_logging import log_handled_exception
from foms.services.orders.as_round_images import as_round_images
from foms.services.orders.as_upload_anchor import mark_reception_photos
from foms.services.production.drawing_notes_read import annotate_production_old
from models import Order, OrderAttachment

_TRUTHY = ("1", "true", "yes", "on")


def _annotate_drawing_final_rank(attachments, items, structured_data):
    """도면팀 최종본(``drawing_current_files``) 행에 순번을 싣는다(2026-10-04).

    주문 화면 '도면' 칸이 최종본을 맨 앞에 "최종 N" 으로, 나머지 도면 행(전달을 거치지 않은
    직접 업로드)은 뒤에 둔다. 최종본이 없는 주문은 아무것도 싣지 않는다.
    """
    sd = structured_data if isinstance(structured_data, dict) else {}
    rank_by_key = {}
    for entry in sd.get("drawing_current_files") or []:
        key = str((entry or {}).get("key") or "").strip() if isinstance(entry, dict) else ""
        if key and key not in rank_by_key:
            rank_by_key[key] = len(rank_by_key) + 1
    if not rank_by_key:
        return
    for attachment, item in zip(attachments, items):
        if str(getattr(attachment, "category", "") or "").strip().lower() != "drawing":
            continue
        item["drawing_final_total"] = len(rank_by_key)
        rank = rank_by_key.get(str(getattr(attachment, "storage_key", "") or "").strip())
        if rank:
            item["drawing_final_rank"] = rank


@login_required
def api_order_attachments_list(order_id):
    """주문 첨부 목록(ERP Beta 사진/동영상).

    기본은 살아있는 첨부만 반환한다(전역 tombstone 필터). ``?include_deleted=1`` 은
    휴지통 조회용 opt-in 으로, 첨부 관리 권한(관리자/담당자)이 있을 때만 허용한다.

    교체된 옛 도면 행은 기본으로 뺀다(생산·시공 '도면' 탭·고객 공유와 같은 규칙).
    ``?include_superseded=1`` 은 ERP 내부 첨부 탭용 opt-in(R4) — 옛 도면 행도 돌려주고 각
    항목에 ``is_superseded`` 를 싣는다. 삭제가 아니라 교체라서 목록을 볼 수 있는 사람이면 누구나
    쓸 수 있다(휴지통 같은 관리 권한 불필요).
    """
    try:
        db = get_db()
        order = db.query(Order).filter(Order.id == order_id).first()
        if not order:
            return jsonify({"success": False, "message": "주문을 찾을 수 없습니다."}), 404

        current_user = _current_user()
        want_deleted = (request.args.get("include_deleted") or "").strip().lower() in _TRUTHY
        want_superseded = (request.args.get("include_superseded") or "").strip().lower() in _TRUTHY
        if want_deleted and not can_manage_order_attachments(current_user, order):
            return jsonify({"success": False, "message": "삭제된 첨부를 조회할 권한이 없습니다."}), 403

        raw_filter_category = request.args.get("category")
        filter_category = None
        if raw_filter_category:
            filter_category = normalize_attachment_category(raw_filter_category)
            if not filter_category:
                return jsonify({"success": False, "message": "유효하지 않은 첨부 카테고리입니다."}), 400

        raw_filter_item_index = request.args.get("item_index")
        filter_item_index = None
        has_item_filter = raw_filter_item_index is not None
        if has_item_filter:
            ok, filter_item_index, err = parse_attachment_item_index(raw_filter_item_index)
            if not ok:
                return jsonify({"success": False, "message": err}), 400

        query = db.query(OrderAttachment).filter(OrderAttachment.order_id == order_id)
        if want_deleted:
            query = include_deleted(query)
        elif not want_superseded:
            # 교체된 옛 도면 행은 목록에서 뺀다 — 고객컨펌 완료가 지우지 않게 된 뒤(2026-09-29)
            # 남는 행이다. 생산·시공 대시보드의 '도면' 탭도 이 목록을 쓴다. 파일은 전달 이력
            # 링크로 계속 열린다. 휴지통 조회(opt-in)는 그대로 전부 보여준다.
            query = exclude_superseded_drawing_rows(query, {order_id: order.structured_data})
        if filter_category:
            query = query.filter(OrderAttachment.category == filter_category)
        if has_item_filter:
            if filter_item_index is None:
                query = query.filter(OrderAttachment.item_index.is_(None))
            else:
                query = query.filter(OrderAttachment.item_index == filter_item_index)

        attachments = query.order_by(OrderAttachment.created_at.desc()).all()
        items = [
            serialize_attachment(attachment, order=order, user=current_user)
            for attachment in attachments
        ]
        _annotate_drawing_final_rank(attachments, items, order.structured_data)
        annotate_production_old(db, order, attachments, items)  # '생산 · 바뀌기 전'(펜 기록 §5-3 — 켬 + '생산' 그림만 +1)
        if filter_category == "construction":
            mark_signatures(db, order, items)
        elif filter_category == "as":
            mark_reception_photos(order.structured_data, items)
        if want_superseded:
            old_keys = superseded_drawing_keys(order.structured_data)
            for attachment, item in zip(attachments, items):
                item["is_superseded"] = is_superseded_drawing_row(attachment, old_keys)
                if item["is_superseded"]:
                    # 2b(옛 도면은 행만 휴지통·파일 보존) 전에는 삭제가 7일 뒤 파일 purge 를 예약해
                    # 전달 이력 링크·비교 탭이 쓰는 파일을 지운다. R4 전처럼 화면에서 삭제 길을 닫는다.
                    item["can_delete"] = False
        # 도면팀이 보낸 AS 도면은 첨부가 아니라서 따로 싣는다(읽기만 — 설계서 2026-12-24-as-request-drawer-flow §4).
        return jsonify({"success": True, "attachments": items,
                        "as_rounds": as_round_images(order.structured_data, current_user)})
    except Exception as e:
        log_handled_exception()
        return jsonify({"success": False, "message": str(e)}), 500


NEW_VIEWS = {"attachments.api_order_attachments_list": api_order_attachments_list}
