"""쓰다 만 주문을 읽고 저장하고 주문으로 올리는 주소."""

from __future__ import annotations

import os
from typing import Any

from flask import jsonify, request, session

from foms.api.files.routes import build_file_view_url
from foms.areas.order_new.queries.draft_payload import WIZARD_DRAFT_KEY_META, _already_submitted_order_id
from foms.areas.order_new.queries.drafts import delete_draft, get_draft
from foms.areas.order_new.service.create import create_order
from foms.areas.order_new.service.draft_attachments import (
    draft_attachment_folder,
    promote_draft_attachments,
    validate_draft_attachment_upload,
)
from foms.areas.order_new.service.draft_payload import (
    _draft_flags,
    _draft_list_row,
    _draft_load_date,
    _draft_payload_to_structured,
    _enqueue_draft_attachment_cleanup,
    _first_product_name,
    _inherit_draft_send_history,
)
from foms.areas.order_new.service.drafts import (
    OrderDraftConflictError,
    OrderDraftNotFoundError,
    OrderDraftUnchanged,
    draft_to_api_dict,
    format_updated_at,
    list_open_drafts,
    upsert_draft,
    validate_draft_payload,
)
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.audit_message_display import describe_order_action
from foms.services.datetime_kst import get_today_kst, now_kst, now_utc_naive
from foms.services.feature_flags import wizard_new_order_enabled
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.orders.estimate_defaults import (
    ERP_DRAFT_PLACEHOLDER_CUSTOMER,
    ERP_DRAFT_PLACEHOLDER_PHONE,
    ERP_DRAFT_PLACEHOLDER_PRODUCT,
)
from foms.services.orders.status_constants import STATUS
from foms.services.storage import get_storage
from foms.web.auth import log_access, role_required


def _wizard_enabled() -> bool:
    # 렌더 게이트(order_pages.add_order)와 동일 기준: 전역 플래그 OR 모바일 v2 코호트.
    return wizard_new_order_enabled(_user_id())


def _require_wizard() -> tuple[Any, int] | None:
    if not _wizard_enabled():
        return jsonify({"success": False, "error": "WIZARD_DISABLED"}), 403
    return None


def _user_id() -> int | None:
    raw = session.get("user_id")
    return int(raw) if raw is not None else None


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def api_get_order_draft() -> tuple[Any, int]:
    """Return saved draft for recovery toast on re-entry."""
    blocked = _require_wizard()
    if blocked is not None:
        return blocked

    draft_key = (request.args.get("key") or "").strip()
    if not draft_key:
        return jsonify({"success": False, "error": "MISSING_KEY"}), 400

    uid = _user_id()
    if uid is None:
        return jsonify({"success": False, "error": "UNAUTHORIZED"}), 401

    db = get_db()
    row = get_draft(db, uid, draft_key)
    if row is None:
        return jsonify({"success": True, "draft": None}), 200
    return jsonify({"success": True, "draft": draft_to_api_dict(row)}), 200


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def api_list_order_drafts() -> tuple[Any, int]:
    """아직 주문이 되지 않은 내 초안 목록(작성 중인 주문).

    게이트는 초안 라우트 5종과 같다. 남의 초안·이미 주문이 된 초안·만료분은 서비스
    계층에서 걸러진다(:func:`list_open_drafts`).
    """
    blocked = _require_wizard()
    if blocked is not None:
        return blocked

    uid = _user_id()
    if uid is None:
        return jsonify({"success": False, "error": "UNAUTHORIZED"}), 401

    rows = list_open_drafts(get_db(), uid, now=now_utc_naive())
    return jsonify({"success": True, "data": {"drafts": [_draft_list_row(r) for r in rows]}}), 200


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def api_put_order_draft() -> tuple[Any, int]:
    """Idempotent autosave with optional X-If-Match optimistic lock."""
    blocked = _require_wizard()
    if blocked is not None:
        return blocked

    body = request.get_json(silent=True) or {}
    draft_key = str(body.get("draft_key") or body.get("key") or "").strip()
    if not draft_key:
        return jsonify({"success": False, "error": "MISSING_KEY"}), 400

    uid = _user_id()
    if uid is None:
        return jsonify({"success": False, "error": "UNAUTHORIZED"}), 401

    try:
        step = int(body.get("step") or 1)
        payload = validate_draft_payload(body.get("payload") or body)
    except (TypeError, ValueError) as exc:
        return jsonify({"success": False, "error": str(exc)}), 400

    if_match = request.headers.get("X-If-Match")
    order_id = body.get("order_id")
    order_id_int = int(order_id) if order_id is not None and str(order_id).isdigit() else None

    db = get_db()
    try:
        row = upsert_draft(
            db,
            user_id=uid,
            draft_key=draft_key,
            step=step,
            payload=payload,
            if_match=if_match,
            order_id=order_id_int,
            late=bool(request.headers.get("X-Foms-Late")),
        )
        db.commit()
    except OrderDraftUnchanged as exc:
        db.rollback()
        same = {key: exc.current[key] for key in ("updated_at", "step")}
        return jsonify({"success": True, "saved": True, "unchanged": True, **same}), 200
    except OrderDraftNotFoundError:
        db.rollback()
        return jsonify({"success": False, "error": "DRAFT_GONE"}), 410
    except OrderDraftConflictError as exc:
        db.rollback()
        return (
            jsonify(
                {
                    "success": False,
                    "error": "CONFLICT",
                    "current": exc.current,
                }
            ),
            409,
        )
    except ValueError as exc:
        db.rollback()
        return jsonify({"success": False, "error": str(exc)}), 400

    if row is None:
        # 값이 하나도 없는 새 초안 — 행을 만들지 않았다. 실패가 아니므로 화면은 오프라인 큐에
        # 넣지 않고, 4단계 발송의 강제 저장도 성공으로 받는다.
        return jsonify({"success": True, "saved": False, "updated_at": "", "step": step}), 200
    return (
        jsonify(
            {
                "success": True,
                "saved": True,
                "updated_at": format_updated_at(row.updated_at),
                "step": row.step,
            }
        ),
        200,
    )


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def api_delete_order_draft() -> tuple[Any, int]:
    """Discard a wizard draft: clean up its orphaned attachments and hard-delete the row.

    Enqueues a STORAGE_DELETE outbox row per draft-scoped attachment tmp_key, then
    hard-deletes only the draft row (finalized Orders are never touched) — all in one tx.
    """
    blocked = _require_wizard()
    if blocked is not None:
        return blocked

    draft_key = (request.args.get("key") or "").strip()
    if not draft_key:
        return jsonify({"success": False, "error": "MISSING_KEY"}), 400

    uid = _user_id()
    if uid is None:
        return jsonify({"success": False, "error": "UNAUTHORIZED"}), 401

    db = get_db()
    row = get_draft(db, uid, draft_key)
    if row is not None:
        _enqueue_draft_attachment_cleanup(db, uid, draft_key, row)
        delete_draft(db, uid, draft_key)
    db.commit()
    return jsonify({"success": True}), 200


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def api_upload_order_draft_attachment() -> tuple[Any, int]:
    """Upload a wizard draft attachment; returns tmp_key for draft payload."""
    blocked = _require_wizard()
    if blocked is not None:
        return blocked

    draft_key = str(request.form.get("draft_key") or "").strip()
    if not draft_key:
        return jsonify({"success": False, "error": "MISSING_KEY"}), 400

    uid = _user_id()
    if uid is None:
        return jsonify({"success": False, "error": "UNAUTHORIZED"}), 401

    if "file" not in request.files:
        return jsonify({"success": False, "error": "NO_FILE"}), 400
    file = request.files["file"]
    if not file or not file.filename:
        return jsonify({"success": False, "error": "NO_FILE"}), 400

    file.seek(0, os.SEEK_END)
    file_size = file.tell()
    file.seek(0)
    err = validate_draft_attachment_upload(file.filename, file_size)
    if err:
        return jsonify({"success": False, "error": err}), 400

    folder = draft_attachment_folder(uid, draft_key)
    storage = get_storage()
    result = storage.upload_file(file, file.filename, folder)
    if not result.get("success"):
        return (
            jsonify({"success": False, "error": result.get("message") or "UPLOAD_FAILED"}),
            500,
        )

    tmp_key = str(result.get("key") or "").strip()
    if not tmp_key:
        return jsonify({"success": False, "error": "UPLOAD_FAILED"}), 500

    return (
        jsonify(
            {
                "success": True,
                "data": {
                    "tmp_key": tmp_key,
                    "filename": file.filename,
                    "view_url": build_file_view_url(tmp_key),
                },
            }
        ),
        200,
    )


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def api_submit_order_draft() -> tuple[Any, int]:
    """Create ERP order from wizard draft payload and delete draft."""
    blocked = _require_wizard()
    if blocked is not None:
        return blocked

    body = request.get_json(silent=True) or {}
    draft_key = str(body.get("draft_key") or body.get("key") or "").strip()
    if not draft_key:
        return jsonify({"success": False, "error": "MISSING_KEY"}), 400

    uid = _user_id()
    if uid is None:
        return jsonify({"success": False, "error": "UNAUTHORIZED"}), 401

    db = get_db()
    # 행 잠금: 같은 초안의 등록 두 건이 겹치면 뒤 요청은 앞 요청이 끝날 때까지 기다렸다가
    # 아래 중복 확인에서 앞 주문을 찾는다.
    row = get_draft(db, uid, draft_key, for_update=True)
    # 사용자가 step4에서 확인한 현재 클라이언트 상태(body.payload)를 우선 사용한다.
    # debounce된 autosave가 아직 flush되지 않았어도 최신 입력이 유실되지 않도록 보장.
    # body.payload가 없거나 형식이 아니면 서버 저장 draft(row.payload)로 폴백.
    body_payload = body.get("payload")
    if isinstance(body_payload, dict) and isinstance(body_payload.get("data"), dict):
        payload = body_payload
    elif row and isinstance(row.payload, dict):
        payload = row.payload
    else:
        payload = None
    if not isinstance(payload, dict):
        return jsonify({"success": False, "error": "NO_DRAFT"}), 400

    data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
    structured_data = _draft_payload_to_structured(data)
    cust_name = (
        ((structured_data.get("parties") or {}).get("customer") or {}).get("name") or ""
    ).strip()
    cust_phone = (
        ((structured_data.get("parties") or {}).get("customer") or {}).get("phone") or ""
    ).strip()
    addr = (
        (structured_data.get("site") or {}).get("address_full") or ""
    ).strip()
    prod = _first_product_name(structured_data)

    missing: list[str] = []
    if not cust_name or cust_name == ERP_DRAFT_PLACEHOLDER_CUSTOMER:
        missing.append("고객명")
    if not cust_phone or cust_phone == ERP_DRAFT_PLACEHOLDER_PHONE:
        missing.append("전화번호")
    if not addr or addr == "-":
        missing.append("주소")
    if not prod or prod == ERP_DRAFT_PLACEHOLDER_PRODUCT:
        missing.append("제품명")
    if missing:
        return jsonify({"success": False, "error": "VALIDATION", "fields": missing}), 400

    # 지방주문은 구분(하우드/협력사)이 필수 — ERP 저장 경로(PUT /structured)와 동일 semantics.
    submit_flags = _draft_flags(data)
    if submit_flags["regional_order"] and not submit_flags["regional_construction_type"]:
        return (
            jsonify(
                {
                    "success": False,
                    "error": "VALIDATION",
                    "fields": ["지방주문 구분 (하우드/협력사)"],
                }
            ),
            400,
        )

    existing_order_id = _already_submitted_order_id(
        db, draft_key=draft_key, customer_name=cust_name, user_id=uid
    )
    if existing_order_id is not None:
        if row is not None:
            delete_draft(db, uid, draft_key)
            db.commit()
        return jsonify(
            {"success": True, "data": {"order_id": existing_order_id, "already_submitted": True}}
        ), 200
    structured_data.setdefault("meta", {})[WIZARD_DRAFT_KEY_META] = draft_key

    received_date = str(data.get("received_date") or get_today_kst().strftime("%Y-%m-%d"))
    received_time = now_kst().strftime("%H:%M")
    workflow_stage = (
        ((structured_data.get("workflow") or {}).get("stage") or "RECEIVED").strip()
    )
    order_status = workflow_stage if workflow_stage in STATUS else "RECEIVED"

    # 정본 승격: raw Order 조립 대신 ORDER-CREATE-01 create_order 를 경유한다 —
    # version=1·SALES owner 배정·ORDER_CREATED event·quest seed·item identity·server totals·
    # GEOCODE outbox 를 한 tx 에 원자 조립하고(호출자가 commit), postcommit 직접 지오코드는
    # 하지 않는다. self-service wizard 이므로 생성자(uid)가 owner 다.
    # WIZ-SEND-01 D4': 등록 전 초안에서 나간 발송 흔적을 새 주문 sd 에 미리 얹는다.
    # create_order 뒤 ORM 쓰기가 아니라 앞선 dict 병합이어야 REV-99 인벤토리가 안 흔들리고,
    # 초안 행을 삭제(delete_draft)하기 전에 이력을 읽는 순서도 여기서 보장된다.
    structured_data = _inherit_draft_send_history(
        db, draft_key=draft_key, user_id=uid, structured_data=structured_data
    )
    new_order = create_order(
        db,
        actor_user_id=uid,
        owner_user_id=uid,
        order_fields=dict(
            received_date=received_date,
            received_time=received_time,
            customer_name=cust_name,
            phone=cust_phone,
            address=addr,
            product=prod,
            options=None,
            notes=(structured_data.get("notes") or None),
            status=order_status,
            raw_order_text="",
            structured_confidence=None,
            is_regional=submit_flags["regional_order"],
            construction_type=submit_flags["regional_construction_type"] or None,
            # 지방 대시보드 "상차 예정 알림"이 읽는 SSOT 는 이 flat 컬럼이다.
            shipping_scheduled_date=_draft_load_date(data, submit_flags) or None,
        ),
        structured_data=structured_data,
        is_erp_order=True,
    )
    items_in = data.get("items") if isinstance(data.get("items"), list) else []
    promote_draft_attachments(
        db,
        order_id=new_order.id,
        items=items_in,
        user_id=uid,
    )
    delete_draft(db, uid, draft_key)
    submit_context = order_audit_context(new_order)
    log_access(
        describe_order_action(order_id=new_order.id, action="ORDER_DRAFT_SUBMITTED",
                              **submit_context),
        uid,
        auto_commit=False,
        action="ORDER_DRAFT_SUBMITTED", target_type="order", target_id=int(new_order.id),
        detail={"draft_key": draft_key, "items": len(items_in), **submit_context},
    )
    db.commit()
    return jsonify({"success": True, "data": {"order_id": new_order.id}}), 200
