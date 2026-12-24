"""Order attachment CRUD routes.

ATTACH-LIFE-01(T4): 첨부 삭제는 **hard delete + R2 즉시삭제**가 아니라 tombstone
(``deleted_at``) + :class:`~models.OrderEvent` + ``STORAGE_DELETE`` outbox 지연삭제다.
업로드/메타수정/삭제/복구 4 경로가 모두 ``ATTACHMENT_*`` 이벤트를 남긴다(이전에는 기록 0).
"""

import datetime
import logging
import os
from typing import Any, Optional

from foms.services.orders.regional_auto_share import TRANSFER_UPLOAD_FIELD, after_drawing_upload, is_transfer_upload
from foms.services.construction.done_photos import mark_signatures
from foms.services.orders.as_drawing import drawing_starter_may_upload_as_photo
from foms.services.orders.as_round_images import as_round_images
from foms.services.orders.as_upload_anchor import lock_as_upload_anchor, mark_reception_photos
from foms.services.error_logging import log_handled_exception

from flask import has_request_context, jsonify, request, session

from foms.web.auth import get_user_by_id, log_access, login_required
from foms.services.audit_message_display import describe_order_action
from foms.services.orders.audit_order_context import order_audit_context
from foms.api.files.blueprint import (
    ASYNC_ATTACHMENT_THUMBNAIL,
    attachments_bp,
)
from foms.platform.db_lock_timeout import (
    SAVE_FAILED_MESSAGE,
    is_lock_wait_timeout,
    lock_wait_timeout_payload,
)
from foms.api.files.common import (
    DRAWING_ATTACHMENT_EXTRA_EXTENSIONS,
    allowed_erp_attachment_file,
    get_erp_media_max_size,
    normalize_attachment_category,
    parse_as_kind,
    parse_attachment_item_index,
    bind_as_log_id_for_upload,
    resolve_as_sort_order,
    serialize_attachment,
)
from db import get_db
from foms.services.attachment_visibility import include_deleted
from foms.services.datetime_kst import now_utc_naive
from foms.services.drawing_confirm_cleanup import (
    exclude_superseded_drawing_rows,
    is_superseded_drawing_row,
    superseded_drawing_keys,
)
from foms.services.files.upload_authz import category_upload_allowed
from foms.services.production.drawing_notes_read import annotate_production_old
from foms.services.files.drawing_upload_guard import ACK_FIELD as DRAWING_ACK_FIELD, drawing_final_ack_block
from foms.services.orders.drawing_key_safety import (
    RETAIN_DRAWING_HISTORY,
    drawing_keys_in_use,
    split_deletable_keys,
)
from foms.services.files.purge_policy import ATTACHMENT_PURGE_GRACE
from foms.services.files.heic_convert import jpeg_if_heic
from foms.services.files.upload_policy import ERP_MEDIA_ALLOWED_EXTENSIONS
from foms.services.order_attachment_thumbnail import (
    schedule_order_attachment_thumbnail_generation,
)
from foms.services.order_attachment_permissions import (
    can_delete_order_attachment,
    can_manage_order_attachments,
    can_modify_order_attachment,
    can_reorder_order_attachments,
    user_may_reorder_attachments,
)
from foms.services.sidefx_outbox import enqueue_side_effect
from foms.services.storage import get_storage
from foms.services.storage_delete_handler import SKIPPED_STILL_REFERENCED
from models import DomainSideEffectOutbox, Order, OrderAttachment, OrderEvent

logger = logging.getLogger(__name__)

#: 첨부 수명주기 이벤트 타입(라벨은 foms/services/order_event_display.py 소유).
ATTACHMENT_ADDED = "ATTACHMENT_ADDED"
ATTACHMENT_DELETED = "ATTACHMENT_DELETED"
ATTACHMENT_META_UPDATED = "ATTACHMENT_META_UPDATED"
ATTACHMENT_RESTORED = "ATTACHMENT_RESTORED"

#: SIDEFX outbox effect_type(공용 handler: foms/services/storage_delete_handler.py).
STORAGE_DELETE = "STORAGE_DELETE"


_TRUTHY = ("1", "true", "yes", "on")


def _current_user():
    """Load the logged-in user from session."""
    current_user_id = session.get("user_id")
    return get_user_by_id(current_user_id) if current_user_id else None


def _actor_user_id() -> Optional[int]:
    """이벤트 actor(로그인 사용자 id). 요청 밖(스크립트/워커)에서는 None."""
    if not has_request_context():
        return None
    return session.get("user_id")


def emit_attachment_event(
    db: Any,
    attachment: OrderAttachment,
    event_type: str,
    *,
    extra: Optional[dict] = None,
) -> OrderEvent:
    """첨부 수명주기 :class:`~models.OrderEvent` 1건을 남기고 id 를 확보한다.

    Args:
        db: 호출자가 소유한 세션(커밋 미수행 — flush 만 한다).
        attachment: 대상 첨부(신규 업로드면 이 함수의 flush 로 id 가 채워진다).
        event_type: ``ATTACHMENT_ADDED``/``DELETED``/``META_UPDATED``/``RESTORED``.
        extra: payload 에 덧붙일 키(예: item_index from/to).

    Returns:
        flush 되어 ``id`` 가 채워진 :class:`~models.OrderEvent`.
    """
    db.flush()  # 신규 첨부의 id 확보(payload·outbox FK source 가 id 를 요구한다)
    payload = {
        "attachment_id": attachment.id,
        "storage_key": attachment.storage_key,
        "thumbnail_key": attachment.thumbnail_key,
        "filename": attachment.filename,
        "category": attachment.category,
    }
    if extra:
        payload.update(extra)
    event = OrderEvent(
        order_id=attachment.order_id,
        event_type=event_type,
        payload=payload,
        created_by_user_id=_actor_user_id(),
        created_at=now_utc_naive(),
    )
    db.add(event)
    db.flush()
    _audit_attachment_event(db, attachment, event_type)
    return event


#: 첨부 수명주기 이벤트 → 감사 행위 코드. ``META_UPDATED`` 는 매핑하지 않는다 —
#: 항목 재배치는 ``order_events`` 로 충분하고 보안 원장까지 도배할 가치가 없다
#: (스펙 §3-3 "물어볼 수 있는 행위만 기록").
_ATTACHMENT_AUDIT_ACTIONS = {
    ATTACHMENT_ADDED: "FILE_UPLOADED",
    ATTACHMENT_DELETED: "FILE_DELETED",
    ATTACHMENT_RESTORED: "FILE_RESTORED",
}


def _audit_attachment_event(db: Any, attachment: OrderAttachment, event_type: str) -> None:
    """첨부 업로드/삭제/복구를 구조화 감사로 남긴다(AUDIT-LOG P4 C1).

    ``order_events`` 는 주문 타임라인이고 ``security_logs`` 는 "누가 무엇을 했는가"의
    원장이다. 파일은 사고 시 가장 먼저 묻는 대상이라 양쪽에 남긴다. 호출자의 트랜잭션에
    실으므로(``auto_commit=False``) 업로드가 롤백되면 감사 행도 함께 사라진다.

    :param db: 호출자가 소유한 세션.
    :param attachment: 대상 첨부.
    :param event_type: 첨부 수명주기 이벤트 타입.
    """
    action = _ATTACHMENT_AUDIT_ACTIONS.get(event_type)
    if not action:
        return
    order = db.get(Order, attachment.order_id)
    context = order_audit_context(order)
    log_access(
        describe_order_action(
            order_id=attachment.order_id, action=action,
            note=attachment.filename, **context,
        ),
        _actor_user_id(),
        auto_commit=False,
        action=action, target_type="order", target_id=int(attachment.order_id),
        detail={"attachment_id": attachment.id, "filename": attachment.filename,
                "category": attachment.category, "storage_key": attachment.storage_key,
                **context},
    )


def _attachment_object_keys(attachment: OrderAttachment) -> list[str]:
    """첨부가 소유한 스토리지 object key(본체·썸네일) 중 비어있지 않은 것만."""
    return [
        key
        for key in (
            getattr(attachment, "storage_key", None),
            getattr(attachment, "thumbnail_key", None),
        )
        if key
    ]


def _delete_dedupe_key(attachment_id: int, object_key: str) -> str:
    """object key 1개당 STORAGE_DELETE outbox dedupe 키(복구 시 정확 일치 조회에도 쓴다)."""
    return f"attachment:{attachment_id}:{object_key}"


def _enqueue_attachment_purge(
    db: Any, attachment: OrderAttachment, event_id: int, *, now: datetime.datetime,
    only_keys: Optional[set] = None,
) -> None:
    """첨부 blob 삭제를 유예 후 ``STORAGE_DELETE`` outbox 로 예약한다(동기 R2 삭제 금지).

    공용 handler 가 행 1개당 ``payload['object_key']`` 하나를 지우므로 본체·썸네일을
    **행 2개**로 나눠 예약한다(handler 무수정). ``source_domain="ORDER_EVENT"`` 로 신규
    도메인을 만들지 않는다(one-of CHECK 준수).

    Args:
        db: 호출자 세션(커밋 미수행).
        attachment: tombstone 된 첨부.
        event_id: source 로 삼을 ``ATTACHMENT_DELETED`` 이벤트 id.
        now: 기준 시각(유예 계산 기준).
        only_keys: 주면 그 안의 key 만 예약한다(공통 판정이 지워도 된다고 한 것).
    """
    available_at = now + ATTACHMENT_PURGE_GRACE
    for object_key in _attachment_object_keys(attachment):
        if only_keys is not None and object_key not in only_keys:
            continue
        enqueue_side_effect(
            db,
            source_domain="ORDER_EVENT",
            source_id=event_id,
            effect_type=STORAGE_DELETE,
            payload={
                "object_key": object_key,
                "order_id": attachment.order_id,
                "attachment_id": attachment.id,
            },
            dedupe_key=_delete_dedupe_key(attachment.id, object_key),
            available_at=available_at,
            now=now,
        )


def _attachment_purge_rows(db: Any, attachment: OrderAttachment) -> list:
    """이 첨부가 예약한 ``STORAGE_DELETE`` outbox 행을 dedupe_key 정확 일치로 조회한다."""
    keys = [
        _delete_dedupe_key(attachment.id, object_key)
        for object_key in _attachment_object_keys(attachment)
    ]
    if not keys:
        return []
    return (
        db.query(DomainSideEffectOutbox)
        .filter(
            DomainSideEffectOutbox.effect_type == STORAGE_DELETE,
            DomainSideEffectOutbox.dedupe_key.in_(keys),
        )
        .all()
    )


def _last_delete_retained_file(db: Any, attachment: OrderAttachment) -> bool:
    """이 첨부의 마지막 ``ATTACHMENT_DELETED`` 이벤트가 ``file_retained: true`` 인지.

    주문의 삭제 이벤트를 id 역순으로 읽어 이 attachment_id 의 첫 것을 본다(payload JSON 을
    방언마다 다르게 거르지 않으려고 파이썬에서 고른다 — 주문당 삭제 이벤트는 적다).
    """
    events = (
        db.query(OrderEvent)
        .filter(
            OrderEvent.order_id == attachment.order_id,
            OrderEvent.event_type == ATTACHMENT_DELETED,
        )
        .order_by(OrderEvent.id.desc())
        .all()
    )
    for event in events:
        payload = event.payload if isinstance(event.payload, dict) else {}
        if payload.get("attachment_id") == attachment.id:
            return bool(payload.get("file_retained"))
    return False


def _invalidate_attachment_caches() -> None:
    """첨부를 읽는 대시보드 family 캐시만 무효화한다(history 제외 — Tier B)."""
    from foms.services.common.dashboard_cache import (
        ATTACHMENT_DASHBOARD_FAMILIES,
        invalidate_dashboard_families,
    )

    invalidate_dashboard_families(*ATTACHMENT_DASHBOARD_FAMILIES)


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


@attachments_bp.route("/orders/<int:order_id>/attachments", methods=["GET"])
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


def _discard_uploaded_files(storage: Any, keys: list) -> None:
    """DB 에 적지 못한 올린 파일을 지운다. 지우기가 실패해도 기록만 남기고 넘어간다."""
    for key in keys:
        if not key:
            continue
        try:
            storage.delete_file(key)
        except Exception:
            log_handled_exception(f"order_routes 올린 파일 지우기 실패: {key}")


@attachments_bp.route("/orders/<int:order_id>/attachments", methods=["POST"])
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
        if not category_upload_allowed(_current_user(), category):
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
            _current_user(), order.structured_data if isinstance(order.structured_data, dict) else {},
            request.form.get("as_log_id"),
        ):
            return jsonify({"success": False, "message": "이 업로드를 수행할 권한이 없습니다."}), 403
        blocked = drawing_final_ack_block(_current_user(), order, category, request.form.get(DRAWING_ACK_FIELD))
        if blocked:
            return jsonify(blocked[0]), blocked[1]

        # AS-FRESH-01: 어느 AS 기록의 파일인지(선택). 주문 로드 후에 검증한다 —
        # 항목 존재 확인이 structured_data 를 필요로 한다.
        ok_log, as_log_id, log_err = bind_as_log_id_for_upload(
            db, order, category, request.form.get("as_log_id"), _current_user()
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
        thumbnail_key = None
        try:
            if file_type == "image" and hasattr(storage, "_generate_thumbnail") and not ASYNC_ATTACHMENT_THUMBNAIL:
                unique_filename = storage_key.rsplit("/", 1)[-1] if storage_key else None
                if unique_filename:
                    file.seek(0)
                    storage._generate_thumbnail(file, unique_filename, folder, "image", storage_key=storage_key)
                    thumbnail_key = f"{folder}/thumb_{unique_filename}"
        except Exception:
            thumbnail_key = None

        # 새 트랜잭션: 주문과 순서 번호를 다시 읽어 적는다. 적다가 실패하면 올린 파일을 지운다.
        try:
            order = db.query(Order).filter(Order.id == order_id).first()  # perf-ok: 요청 하나에 한 번 다시 읽음(반복문 아님)
            if not order:
                _discard_uploaded_files(storage, [storage_key, thumbnail_key])
                return jsonify({"success": False, "message": "주문을 찾을 수 없습니다."}), 404
            if category == "as":
                # 첫 commit 으로 풀린 주문 단위 잠금을 다시 잡은 뒤 번호를 센다(같은 키 — 두 장이 같은 번호를 받지 않게).
                lock_as_upload_anchor(db, order_id)
            ok_sort, sort_order, sort_err = resolve_as_sort_order(
                db, order_id, category, as_log_id, request.form.get("sort_order")
            )
            if not ok_sort:
                _discard_uploaded_files(storage, [storage_key, thumbnail_key])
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
                thumbnail_key=thumbnail_key,
                user_id=session.get("user_id"),
            )
            db.add(attachment)
            emit_attachment_event(db, attachment, ATTACHMENT_ADDED)
            db.commit()
        except Exception:
            try:
                db.rollback()
            except Exception:
                log_handled_exception("order_routes rollback")
            _discard_uploaded_files(storage, [storage_key, thumbnail_key])
            raise
        if category == "drawing":
            # 도면팀 넘기기 창 업로드는 표지로 걸러 낸다. 직접 올린 도면만 관리자에게 묻는다(예외는 삼킴).
            if not is_transfer_upload(request.form.get(TRANSFER_UPLOAD_FIELD)):
                after_drawing_upload(db, order, [attachment.id])
        _invalidate_attachment_caches()
        db.refresh(attachment)
        if ASYNC_ATTACHMENT_THUMBNAIL and file_type == "image" and storage_key and not thumbnail_key:
            schedule_order_attachment_thumbnail_generation(attachment.id, storage_key)

        current_user = _current_user()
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


@attachments_bp.route("/orders/<int:order_id>/attachments/<int:attachment_id>", methods=["PATCH"])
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


@attachments_bp.route("/orders/<int:order_id>/attachments/reorder", methods=["POST"])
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


@attachments_bp.route("/orders/<int:order_id>/attachments/<int:attachment_id>", methods=["DELETE"])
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


@attachments_bp.route(
    "/orders/<int:order_id>/attachments/<int:attachment_id>/restore", methods=["POST"]
)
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


__all__ = [
    "ATTACHMENT_ADDED",
    "ATTACHMENT_DELETED",
    "ATTACHMENT_META_UPDATED",
    "ATTACHMENT_RESTORED",
    "ATTACHMENT_PURGE_GRACE",
    "api_order_attachments_delete",
    "api_order_attachments_list",
    "api_order_attachments_patch",
    "api_order_attachments_restore",
    "api_order_attachments_upload",
    "emit_attachment_event",
]
