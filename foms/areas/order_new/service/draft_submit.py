"""쓰다 만 주문을 진짜 주문으로 올린다."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from foms.areas.order_new.queries.draft_payload import (
    WIZARD_DRAFT_KEY_META,
    already_submitted_order_id,
)
from foms.areas.order_new.queries.drafts import delete_draft, get_draft
from foms.areas.order_new.service.create import create_order
from foms.areas.order_new.service.draft_attachments import promote_draft_attachments
from foms.areas.order_new.service.draft_payload import (
    draft_flags,
    draft_load_date,
    draft_payload_to_structured,
    first_product_name,
    inherit_draft_send_history,
)
from foms.areas.order_new.service.draft_save import Answer
from foms.areas.order_rules.service.status_constants import STATUS
from foms.core.auth import log_access
from foms.core.clock import get_today_kst, now_kst
from foms.core.db import get_db
from foms.services.audit_message_display import describe_order_action
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.orders.estimate_defaults import (
    ERP_DRAFT_PLACEHOLDER_CUSTOMER,
    ERP_DRAFT_PLACEHOLDER_PHONE,
    ERP_DRAFT_PLACEHOLDER_PRODUCT,
)
from models import Order, OrderDraft


def submit_draft(user_id: int, draft_key: str, sent_payload: Any) -> Answer:
    """초안으로 주문을 만들고 초안을 지운다. 같은 초안을 다시 올리면 먼저 만든 주문 번호를 준다."""
    db = get_db()
    # 줄 잠금: 같은 초안의 등록 두 건이 겹치면 뒤 요청은 앞 요청이 끝날 때까지 기다렸다가
    # 아래 중복 확인에서 앞 주문을 찾는다.
    row = get_draft(db, user_id, draft_key, for_update=True)
    payload = _latest_payload(sent_payload, row)
    if payload is None:
        return {"success": False, "error": "NO_DRAFT"}, 400
    data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
    structured_data = draft_payload_to_structured(data)
    basics = _order_basics(structured_data)
    missing = _missing_fields(basics, data)
    if missing:
        return {"success": False, "error": "VALIDATION", "fields": missing}, 400

    existing_order_id = already_submitted_order_id(
        db, draft_key=draft_key, customer_name=basics["customer_name"], user_id=user_id
    )
    if existing_order_id is not None:
        if row is not None:
            delete_draft(db, user_id, draft_key)
            db.commit()
        return {"success": True, "data": {"order_id": existing_order_id, "already_submitted": True}}, 200

    structured_data.setdefault("meta", {})[WIZARD_DRAFT_KEY_META] = draft_key
    order = _create_from_draft(db, user_id, draft_key, data, basics, structured_data)
    db.commit()
    return {"success": True, "data": {"order_id": order.id}}, 200


def _latest_payload(sent_payload: Any, row: OrderDraft | None) -> dict[str, Any] | None:
    """화면이 보낸 것을 먼저 쓰고, 없으면 저장된 초안을 쓴다. 자동 저장이 늦어도 마지막 입력을 잃지 않는다."""
    if isinstance(sent_payload, dict) and isinstance(sent_payload.get("data"), dict):
        return sent_payload
    if row and isinstance(row.payload, dict):
        return row.payload
    return None


def _order_basics(structured_data: dict[str, Any]) -> dict[str, str]:
    """주문에 꼭 있어야 하는 고객명 · 전화번호 · 주소 · 제품명."""
    customer = (structured_data.get("parties") or {}).get("customer") or {}
    return {
        "customer_name": (customer.get("name") or "").strip(),
        "phone": (customer.get("phone") or "").strip(),
        "address": ((structured_data.get("site") or {}).get("address_full") or "").strip(),
        "product": first_product_name(structured_data),
    }


_REQUIRED = (
    ("customer_name", "고객명", ERP_DRAFT_PLACEHOLDER_CUSTOMER),
    ("phone", "전화번호", ERP_DRAFT_PLACEHOLDER_PHONE),
    ("address", "주소", "-"),
    ("product", "제품명", ERP_DRAFT_PLACEHOLDER_PRODUCT),
)


def _missing_fields(basics: dict[str, str], data: dict[str, Any]) -> list[str]:
    """비었거나 임시 값 그대로인 칸의 이름. 지방주문의 구분은 나머지가 다 찬 뒤에 본다."""
    missing = [label for field, label, placeholder in _REQUIRED if basics[field] in ("", placeholder)]
    if missing:
        return missing
    flags = draft_flags(data)
    if flags["regional_order"] and not flags["regional_construction_type"]:
        return ["지방주문 구분 (하우드/협력사)"]
    return []


def _create_from_draft(
    db: Session, user_id: int, draft_key: str, data: dict[str, Any], basics: dict[str, str],
    structured_data: dict[str, Any],
) -> Order:
    """주문 · 첨부 · 기록을 만들고 초안을 지운다. 저장은 부른 쪽이 한 번에 한다."""
    order_fields = _order_fields(data, basics, structured_data)
    # 등록 전에 보낸 안내의 흔적은 초안을 지우기 전에 읽어, 주문을 만들기 전에 얹는다.
    structured_data = inherit_draft_send_history(
        db, draft_key=draft_key, user_id=user_id, structured_data=structured_data
    )
    order = create_order(
        db,
        actor_user_id=user_id,
        owner_user_id=user_id,
        order_fields=order_fields,
        structured_data=structured_data,
        is_erp_order=True,
    )
    items = data.get("items") if isinstance(data.get("items"), list) else []
    promote_draft_attachments(db, order_id=order.id, items=items, user_id=user_id)
    delete_draft(db, user_id, draft_key)
    context = order_audit_context(order)
    log_access(
        describe_order_action(order_id=order.id, action="ORDER_DRAFT_SUBMITTED", **context),
        user_id,
        auto_commit=False,
        action="ORDER_DRAFT_SUBMITTED",
        target_type="order",
        target_id=int(order.id),
        detail={"draft_key": draft_key, "items": len(items), **context},
    )
    return order


def _order_fields(data: dict[str, Any], basics: dict[str, str], structured_data: dict[str, Any]) -> dict[str, Any]:
    """주문 표의 칸에 적을 값."""
    flags = draft_flags(data)
    stage = ((structured_data.get("workflow") or {}).get("stage") or "RECEIVED").strip()
    return {
        "received_date": str(data.get("received_date") or get_today_kst().strftime("%Y-%m-%d")),
        "received_time": now_kst().strftime("%H:%M"),
        **basics,
        "options": None,
        "notes": structured_data.get("notes") or None,
        "status": stage if stage in STATUS else "RECEIVED",
        "raw_order_text": "",
        "structured_confidence": None,
        "is_regional": flags["regional_order"],
        "construction_type": flags["regional_construction_type"] or None,
        # 지방 화면의 '상차 예정 알림'은 이 칸을 읽는다.
        "shipping_scheduled_date": draft_load_date(data, flags) or None,
    }
