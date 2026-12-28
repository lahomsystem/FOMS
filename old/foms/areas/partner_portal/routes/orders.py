"""협력사가 주문을 넣고 고치는 주소."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any

from flask import Response, g, jsonify, request, session

from foms.api.files.common import DRAWING_ATTACHMENT_EXTRA_EXTENSIONS, get_erp_media_max_size
from foms.api.files.order_routes import ATTACHMENT_ADDED, ATTACHMENT_META_UPDATED, emit_attachment_event
from foms.areas.partner_admin.service.logo import partner_org_of, read_partner_logo
from foms.areas.partner_portal.routes.gate import fail, own_order, refresh_team_badges
from foms.areas.partner_portal.service.info_edit import update_partner_info
from foms.areas.partner_portal.service.items_edit import (
    EDIT_CLOSED_MESSAGE,
    PartnerItemsError,
    partner_edit_open,
    update_partner_items,
)
from foms.areas.partner_portal.service.manager import (
    PartnerManagerError,
    change_partner_order_manager,
    set_partner_user_phone,
)
from foms.areas.partner_portal.service.measure_ready import order_drawing_missing
from foms.areas.partner_portal.service.orders import PartnerOrderError, create_partner_order
from foms.areas.partner_portal.service.uploads import item_index_for_upload
from foms.core.db import get_db
from foms.core.files import get_storage
from foms.core.jobs import enqueue_geocode_order_address
from foms.services.audit_writer import normalize_security_detail
from foms.services.auth.partner_scope import partner_required
from foms.services.common.dashboard_cache import (
    ATTACHMENT_DASHBOARD_FAMILIES,
    DASHBOARD_FAMILY_DRAWING,
    DASHBOARD_FAMILY_ORDERS,
    invalidate_dashboard_families,
)
from foms.services.error_logging import log_handled_exception
from foms.services.files.heic_convert import jpeg_if_heic
from foms.services.files.upload_policy import ERP_MEDIA_ALLOWED_EXTENSIONS
from foms.services.order_attachment_permissions import is_partner_original_key
from foms.services.order_attachment_thumbnail import schedule_order_attachment_thumbnail_generation
from foms.services.orders.item_identity import resolve_active_item_id
from foms.services.orders.revision import RevisionError
from models import Order, OrderAttachment, PartnerOrg, SecurityLog

# kind → (첨부 분류, 폴더 이름, 허용 확장자). 폴더 이름은 원본 보존 판정
# (order_attachment_permissions.PARTNER_ORIGINAL_FOLDERS)과 같아야 한다.
_KINDS = {
    "photo": ("measurement", "partner_measurement", frozenset(ERP_MEDIA_ALLOWED_EXTENSIONS)),
    "draft": (
        "drawing",
        "partner_draft",
        frozenset(ERP_MEDIA_ALLOWED_EXTENSIONS) | frozenset(DRAWING_ATTACHMENT_EXTRA_EXTENSIONS),
    ),
}


@partner_required
def create_order():
    """협력사 주문 등록. 본문 JSON — :func:`create_partner_order` 참조."""
    db = get_db()
    user = g.current_user
    org = db.query(PartnerOrg).filter(PartnerOrg.id == user.partner_org_id).first()
    try:
        order = create_partner_order(db, user, org, request.get_json(silent=True))
        db.commit()
    except PartnerOrderError as exc:
        db.rollback()
        return fail(str(exc), 400)
    # 받는 사람(도면팀 · CS 팀)의 벨 배지와 도면 작업실 목록을 바로 갱신한다 — 저장하면 바로 도면 단계다.
    invalidate_dashboard_families(DASHBOARD_FAMILY_ORDERS, DASHBOARD_FAMILY_DRAWING)
    refresh_team_badges(db, ("DRAWING", "CS"))
    item_count = len((order.structured_data or {}).get("items") or [])
    # 실측 예정(MEASURE)이면 빠진 것을 같이 돌려준다 — 화면이 "도면 요청 전에 넣을 것"으로 보인다.
    return jsonify({"success": True, "data": {"order_id": order.id, "item_count": item_count, "stage": order.erp_stage_code,
                    "missing": order_drawing_missing(order)}, "error": None})


class _UploadRefused(Exception):
    """받을 수 없는 파일. ``str(exc)`` 는 협력사에게 그대로 보인다."""


@dataclass(frozen=True)
class _Upload:
    """검사를 마친 파일 하나."""

    file: Any
    size: int
    category: str
    folder_name: str
    item_index: int | None


def _read_upload(order: Order) -> _Upload:
    """요청의 파일을 검사한다.

    Raises:
        _UploadRefused: 종류 · 품목 번호 · 형식 · 크기가 맞지 않는다.
    """
    kind = _KINDS.get((request.form.get("kind") or "").strip())
    if kind is None:
        raise _UploadRefused("파일 종류(사진/초안 도면)를 골라 주세요.")
    category, folder_name, allowed_exts = kind
    item_index, item_error = item_index_for_upload(order, request.form.get("item_index"), category)
    if item_error:
        raise _UploadRefused(item_error)
    file = request.files.get("file")
    if not file or not file.filename:
        raise _UploadRefused("파일이 없습니다.")
    file, heic_error = jpeg_if_heic(file)  # 아이폰 원본(HEIC)은 JPEG 로 바꿔 받는다
    if heic_error:
        raise _UploadRefused(heic_error)
    ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if ext not in allowed_exts:
        raise _UploadRefused(f"올릴 수 없는 파일 형식입니다. 가능: {', '.join(sorted(allowed_exts))}")
    file.seek(0, os.SEEK_END)
    file_size = file.tell()
    file.seek(0)
    max_size = get_erp_media_max_size(file.filename)
    if file_size > max_size:
        raise _UploadRefused(f"파일이 너무 큽니다. 최대 {max_size // (1024 * 1024)}MB 입니다.")
    return _Upload(file, file_size, category, folder_name, item_index)


def _add_attachment(db, order: Order, upload: _Upload, storage_key: str | None, file_type: str) -> OrderAttachment:
    """올린 파일의 첨부 줄과 첨부 기록을 남긴다(호출자가 commit)."""
    attachment = OrderAttachment(
        order_id=order.id,
        filename=upload.file.filename,
        file_type=file_type,
        category=upload.category,
        item_index=upload.item_index,
        item_id=resolve_active_item_id(db, order.id, upload.item_index),
        file_size=upload.size,
        storage_key=storage_key,
        thumbnail_key=None,
        user_id=session.get("user_id"),
    )
    db.add(attachment)
    emit_attachment_event(db, attachment, ATTACHMENT_ADDED)
    return attachment


@partner_required
def upload_file(order_id: int):
    """파일 1개 올리기(multipart: ``file``, ``kind`` = photo | draft)."""
    db = get_db()
    order = own_order(db, order_id)
    if order is None:
        return fail("주문을 찾을 수 없습니다.", 404)
    if not partner_edit_open(order):
        return fail(EDIT_CLOSED_MESSAGE, 409)
    try:
        upload = _read_upload(order)
    except _UploadRefused as exc:
        return fail(str(exc), 400)
    storage = get_storage()
    result = storage.upload_file(upload.file, upload.file.filename, f"orders/{order.id}/{upload.folder_name}")
    if not result.get("success"):
        return fail("파일을 올리지 못했습니다. 잠시 뒤 다시 시도해 주세요.", 502)
    storage_key = result.get("key")
    file_type = storage.get_file_type(upload.file.filename)
    try:
        attachment = _add_attachment(db, order, upload, storage_key, file_type)
        db.commit()
    except Exception:  # noqa: BLE001 — 첨부 줄을 못 남기면 까닭이 무엇이든 되돌리고 다시 올리게 한다
        db.rollback()
        log_handled_exception("partner upload attachment row")
        return fail("파일 기록을 남기지 못했습니다. 다시 시도해 주세요.", 500)
    invalidate_dashboard_families(*ATTACHMENT_DASHBOARD_FAMILIES)
    if file_type == "image" and storage_key:
        schedule_order_attachment_thumbnail_generation(attachment.id, storage_key)
    return jsonify({
        "success": True,
        "data": {"attachment_id": attachment.id, "filename": attachment.filename, "kind": upload.folder_name},
        "error": None,
    })


@partner_required
def link_attachment(order_id: int, attachment_id: int):
    """보낸 실측 사진을 제품에 연결 · 해제(JSON ``item_index``: 번호 | null) — 우리 첨부 PATCH 와 같은 일(§17 5-3).

    접수 확인 중만(밖이면 409), 다른 회사 404, 협력사가 보낸 실측 사진만(우리 직원 파일 · 초안 도면 400).
    """
    db = get_db()
    order = own_order(db, order_id)
    if order is None:
        return fail("주문을 찾을 수 없습니다.", 404)
    if not partner_edit_open(order):
        return fail(EDIT_CLOSED_MESSAGE, 409)
    attachment = db.query(OrderAttachment).filter(OrderAttachment.id == attachment_id,
                                                  OrderAttachment.order_id == order.id).first()
    if attachment is None:
        return fail("사진을 찾을 수 없습니다.", 404)
    if not is_partner_original_key(attachment.storage_key) or attachment.category != "measurement":
        return fail("보내 주신 실측 사진만 제품에 연결할 수 있습니다.", 400)
    payload = request.get_json(silent=True) or {}
    if "item_index" not in payload:
        return fail("item_index 가 필요합니다.", 400)
    raw = payload.get("item_index")
    item_index, item_error = item_index_for_upload(order, None if raw is None else str(raw), "measurement")
    if item_error:
        return fail(item_error, 400)
    previous = attachment.item_index
    attachment.item_index = item_index
    attachment.item_id = resolve_active_item_id(db, order.id, item_index)
    if previous != item_index:
        emit_attachment_event(db, attachment, ATTACHMENT_META_UPDATED,
                              extra={"field": "item_index", "from": previous, "to": item_index})
    db.commit()
    invalidate_dashboard_families(*ATTACHMENT_DASHBOARD_FAMILIES)
    return jsonify({"success": True, "data": {"attachment_id": attachment.id, "item_index": item_index}, "error": None})


@partner_required
def change_manager(order_id: int):
    """담당 바꾸기(JSON ``user_id``) — 같은 회사 사용 중인 직원만."""
    db = get_db()
    try:
        change_partner_order_manager(db, g.current_user, order_id, (request.get_json(silent=True) or {}).get("user_id"))
        db.commit()
    except PartnerManagerError as exc:
        db.rollback()
        return fail(str(exc), exc.status)
    invalidate_dashboard_families(DASHBOARD_FAMILY_ORDERS)
    return jsonify({"success": True, "data": {"order_id": order_id}, "error": None})


def _edit_refused(exc: PartnerItemsError | RevisionError):
    """품목 · 정보 고치기가 막혔을 때의 답."""
    if isinstance(exc, PartnerItemsError):
        return fail(str(exc), exc.status)
    return fail("다른 사람이 먼저 고쳤습니다. 화면을 새로고침해 주세요.", 409)


@partner_required
def update_items(order_id: int):
    """접수 확인 중 품목 고치기(JSON ``items``) — :func:`update_partner_items` 참조."""
    db = get_db()
    try:
        items = update_partner_items(db, g.current_user, order_id, request.get_json(silent=True))
        db.commit()
    except (PartnerItemsError, RevisionError) as exc:
        db.rollback()
        return _edit_refused(exc)
    invalidate_dashboard_families(DASHBOARD_FAMILY_ORDERS, DASHBOARD_FAMILY_DRAWING)
    refresh_team_badges(db, ("CS", "DRAWING"))
    uids = [it.get("uid") for it in items]
    return jsonify({"success": True, "data": {"order_id": order_id, "item_count": len(items), "uids": uids},
                    "error": None})


@partner_required
def update_info(order_id: int):
    """보낸 주문의 고객 · 주소 · 실측 · 희망 시공일 고치기(JSON) — :func:`update_partner_info` 참조(§18)."""
    db = get_db()
    try:
        result = update_partner_info(db, g.current_user, order_id, request.get_json(silent=True))
        db.commit()
    except (PartnerItemsError, RevisionError) as exc:
        db.rollback()
        return _edit_refused(exc)
    if result["address_changed"]:
        enqueue_geocode_order_address(order_id)
    invalidate_dashboard_families(DASHBOARD_FAMILY_ORDERS, DASHBOARD_FAMILY_DRAWING)
    refresh_team_badges(db, ("CS", "DRAWING", "SHIPMENT"))
    return jsonify({"success": True, "data": {"order_id": order_id, **result}, "error": None})


@partner_required
def update_my_phone():
    """내 연락처(JSON ``contact_phone``) — 내가 담당인 진행 중 주문의 도면 담당 연락처도 바뀐다."""
    db = get_db()
    user = g.current_user
    try:
        changed = set_partner_user_phone(db, user, (request.get_json(silent=True) or {}).get("contact_phone"),
                                         actor_user_id=user.id)
        db.add(SecurityLog(
            user_id=user.id, message=f"협력사 직원 연락처 변경: {user.username}", action="PARTNER_USER_PHONE_CHANGED",
            target_type="user", target_id=user.id,
            detail=normalize_security_detail({"partner_org_id": user.partner_org_id, "orders_updated": changed}),
        ))
        db.commit()
    except PartnerManagerError as exc:
        db.rollback()
        return fail(str(exc), exc.status)
    if changed:
        invalidate_dashboard_families(DASHBOARD_FAMILY_ORDERS)
    return jsonify({"success": True, "data": {"contact_phone": user.contact_phone, "orders_updated": changed},
                    "error": None})


def order_logo(order_id: int):
    """협력사 주문 도면에 넣을 협력사 로고 — **우리 직원용**(도면 마법사가 같은 출처로 읽는다).

    도면 PNG 는 html2canvas 로 만들어져 R2 서명 URL(다른 출처) 이미지는 빠진다. 그래서 앱이 바이트를
    직접 내준다. 협력사 세션은 문지기 허용 목록 밖이라 여기 오지 못한다. key 는 DB 값만 쓴다.
    """
    user = getattr(g, "current_user", None)
    if user is None or getattr(user, "is_active", None) is False:
        return fail("로그인이 필요합니다.", 401)
    db = get_db()
    order = db.query(Order).filter(Order.id == order_id).first()
    org = partner_org_of(db, order) if order is not None else None
    found = read_partner_logo(get_storage(), org)
    if found is None:
        return fail("로고가 없습니다.", 404)
    data, mimetype = found
    response = Response(data, mimetype=mimetype)
    response.headers["Cache-Control"] = "private, max-age=600"
    return response
