"""주문을 복사해 새 주문을 만든다."""

from __future__ import annotations

import copy
import datetime
from typing import Any, Optional, Sequence

from sqlalchemy.orm import Session

from foms.areas.order_list.queries.chosen_orders import lock_orders_to_copy
from foms.areas.order_new.service.create import create_order, resolve_order_owner
from foms.areas.order_rules.service.order_flags import is_erp_order_record
from foms.services.datetime_kst import now_kst, now_utc_naive
from foms.services.orders.estimate_defaults import (
    ERP_DRAFT_PLACEHOLDER_CUSTOMER,
    ERP_DRAFT_PLACEHOLDER_PHONE,
    ERP_DRAFT_PLACEHOLDER_PRODUCT,
)
from models import Order, User

# 오류는 본체가 하나여야 옛 코드의 except 로도 잡힌다. 그래서 옛 모듈의 클래스를 불러 쓴다.
from foms.services.order_copy import OrderCopyError

#: 고객 · 발주사 · 주문한 사람 · 담당 뱃지에서 옮기는 칸. 협력사 직원 표식(``partner_user_id`` 등)은 없다.
_PARTY_COPY_KEYS: dict[str, tuple[str, ...]] = {
    "customer": ("name", "phone", "phone2"),
    "orderer": ("name",),
    "buyer": ("name", "phone"),
    "manager": ("name", "names", "phone"),
}

#: 주소(특이사항 포함).
_SITE_COPY_KEYS = ("address_full", "address_main", "address_detail", "address_note", "zip_code")

#: 제품 본문(규격 · 색 · 옵션 · 수량 · 가격 · 규격으로 셈한 값). 날짜 · 첨부 · 취소 · 제품 번호 · 네이버 금액은 없다 —
#: 날짜가 넘어가면 새 주문에 일정 줄이 생겨 출고판에 옛 날짜로 뜬다.
_ITEM_COPY_KEYS = (
    "product_name", "name",
    "spec", "spec_rows", "spec_width", "spec_depth", "spec_height",
    "width", "depth", "height",
    "internal", "color", "option_detail", "handle", "misc", "options",
    "quantity", "price", "raw_price", "extra_input",
    "pricing",
)

#: 전화 · 주소 특이사항. 실측 · 시공 메모는 그 주문의 작업 기록이라 없다.
_NOTES_COPY_KEYS = ("phone_note", "address_note")

#: 둘째 공장에서 만드는 주문이라는 표시. 긴급 · 해피콜 · 견적 수정 표시는 그 주문의 사정이라 없다.
_FLAGS_COPY_KEYS = ("factory2",)

#: 값(할인 · 자유입력)만. 예약금 · 결제 확인 · 현금영수증은 없다.
_PAYMENT_COPY_KEYS = ("discount", "discounts", "free_input")


def _ensure_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _first_product_name(structured_data: dict[str, Any]) -> str:
    """이름이 적힌 첫 제품의 이름. 없으면 빈 글자."""
    items = structured_data.get("items")
    if not isinstance(items, list):
        return ""
    names = ((item.get("product_name") or item.get("name") or "").strip() for item in items if isinstance(item, dict))
    return next((name for name in names if name), "")


def _flat_customer_name(order: Order, structured_data: dict[str, Any]) -> str:
    customer = _ensure_dict(_ensure_dict(structured_data.get("parties")).get("customer"))
    name = (customer.get("name") or getattr(order, "customer_name", "") or "").strip()
    return name or ERP_DRAFT_PLACEHOLDER_CUSTOMER


def _flat_phone(order: Order, structured_data: dict[str, Any]) -> str:
    customer = _ensure_dict(_ensure_dict(structured_data.get("parties")).get("customer"))
    phone = (customer.get("phone") or getattr(order, "phone", "") or "").strip()
    return phone or ERP_DRAFT_PLACEHOLDER_PHONE


def _flat_address(order: Order, structured_data: dict[str, Any]) -> str:
    site = _ensure_dict(structured_data.get("site"))
    address = (
        site.get("address_full")
        or site.get("address_main")
        or getattr(order, "address", "")
        or ""
    ).strip()
    return address or "-"


def _flat_product(order: Order, structured_data: dict[str, Any]) -> str:
    product = (_first_product_name(structured_data) or getattr(order, "product", "") or "").strip()
    return product or ERP_DRAFT_PLACEHOLDER_PRODUCT


def _pick(source: Any, keys: Sequence[str]) -> dict[str, Any]:
    """dict 에서 ``keys`` 에 있는 칸만 깊은 복사로 골라 낸다(dict 가 아니면 빈 dict)."""
    if not isinstance(source, dict):
        return {}
    return {key: copy.deepcopy(source[key]) for key in keys if key in source}


def _copy_parties(parties: Any) -> dict[str, Any]:
    """고객 · 발주사 · 주문한 사람 · 담당 뱃지만. 옛 주문에 이름 글만 적힌 칸은 그대로 옮긴다."""
    out: dict[str, Any] = {}
    for role, keys in _PARTY_COPY_KEYS.items():
        value = _ensure_dict(parties).get(role)
        if isinstance(value, dict):
            out[role] = _pick(value, keys)
        elif isinstance(value, (str, int)) and not isinstance(value, bool):
            out[role] = value
    return out


def _copy_structured_data(original: Order, copied_at: datetime.datetime) -> dict[str, Any]:
    """원본의 주문 문서에서 옮길 칸만 골라 새 문서를 만든다. 원본은 건드리지 않는다.

    결제 확인 · 정산 · AS · 보낸 알림 · 통화 · 제작과 시공 기록 · 네이버 · 협력사 · 도면 · 일정은 옮기지 않는다.
    단계 · 할 일 · 합계는 새 주문을 만들 때 처음 값으로 새로 넣는다.

    Args:
        original: 복사할 주문.
        copied_at: 복사한 때(한국 시각).
    """
    source = _ensure_dict(getattr(original, "structured_data", None))
    sd: dict[str, Any] = {}
    if isinstance(source.get("parties"), dict):
        sd["parties"] = _copy_parties(source["parties"])
    if isinstance(source.get("site"), dict):
        sd["site"] = _pick(source["site"], _SITE_COPY_KEYS)
    if isinstance(source.get("items"), list):
        sd["items"] = [
            _pick(item, _ITEM_COPY_KEYS) for item in source["items"] if isinstance(item, dict)
        ]
    notes = source.get("notes")
    if isinstance(notes, dict):
        sd["notes"] = _pick(notes, _NOTES_COPY_KEYS)
    elif isinstance(notes, str):
        # 마법사 · 협력사 주문은 접수 메모를 글 한 칸으로 둔다.
        sd["notes"] = notes
    if isinstance(source.get("flags"), dict):
        sd["flags"] = _pick(source["flags"], _FLAGS_COPY_KEYS)
    if isinstance(source.get("payment"), dict):
        sd["payment"] = _pick(source["payment"], _PAYMENT_COPY_KEYS)
    sd["meta"] = {
        "draft": False,
        "created_via": "ORDER_COPY",
        "copied_from_order_id": original.id,
        "copied_at": copied_at.isoformat(),
    }
    return sd


def _common_form_fields(original: Order, local: datetime.datetime) -> dict[str, Any]:
    """어느 주문이든 똑같이 옮기는 칸. 일정과 돈, 상태는 옮기지 않고 새로 시작한다."""
    return dict(
        received_date=local.strftime("%Y-%m-%d"),
        received_time=local.strftime("%H:%M"),
        options=copy.deepcopy(getattr(original, "options", None)),
        status="RECEIVED",
        is_regional=bool(getattr(original, "is_regional", False)),
        is_self_measurement=bool(getattr(original, "is_self_measurement", False)),
        is_cabinet=bool(getattr(original, "is_cabinet", False)),
        construction_type=getattr(original, "construction_type", None),
        regional_memo=getattr(original, "regional_memo", None),
        shipping_fee=getattr(original, "shipping_fee", None) or 0,
    )


def _copy_one(
    session: Session,
    original: Order,
    *,
    actor_user_id: int,
    owner_user_id: int,
    local: datetime.datetime,
    event_now: datetime.datetime,
) -> Order:
    """주문 한 건을 새 주문으로 복사한다. 저장(커밋)은 부르는 쪽이 한다."""
    fields = _common_form_fields(original, local)
    if is_erp_order_record(original):
        sd = _copy_structured_data(original, local)
        fields.update(
            customer_name=_flat_customer_name(original, sd),
            phone=_flat_phone(original, sd),
            address=_flat_address(original, sd),
            product=_flat_product(original, sd),
            notes=getattr(original, "notes", None),
            raw_order_text=getattr(original, "raw_order_text", None),
            structured_confidence=getattr(original, "structured_confidence", None),
        )
        return create_order(
            session,
            actor_user_id=actor_user_id,
            owner_user_id=owner_user_id,
            order_fields=fields,
            structured_data=sd,
            is_erp_order=True,
            now=event_now,
        )

    original_name = getattr(original, "customer_name", "") or ""
    original_notes = getattr(original, "notes", None) or ""
    fields.update(
        customer_name=f"[복사: 원본 #{original.id}] {original_name}",
        phone=getattr(original, "phone", "") or "",
        address=getattr(original, "address", "") or "",
        product=getattr(original, "product", "") or "",
        notes=f"원본 주문 #{original.id} 에서 복사됨.\n---\n{original_notes}",
    )
    return create_order(
        session,
        actor_user_id=actor_user_id,
        owner_user_id=owner_user_id,
        order_fields=fields,
        is_erp_order=False,
        now=event_now,
    )


def copy_orders_batch(
    session: Session,
    *,
    actor: User,
    order_ids: Sequence[int],
    requested_owner_user_id: Optional[int] = None,
    now: Optional[datetime.datetime] = None,
) -> list[tuple[int, Order]]:
    """고른 주문을 모두 새 주문으로 복사한다. 하나라도 복사할 수 없으면 아무것도 복사하지 않는다.

    저장(커밋)은 부르는 쪽이 한다.

    Args:
        actor: 복사하는 사람. 이 사람의 권한으로 영업 담당자를 정한다.
        requested_owner_user_id: 관리자 · 매니저가 고른 영업 담당자. 직원은 본인이 담당자가 된다.
        now: 접수한 날과 때(한국 시각). 비우면 지금이다.

    Returns:
        ``[(원본 번호, 새 주문), ...]``. 원본 번호가 작은 것부터다.

    Raises:
        OrderCopyError: 고른 것이 없거나, 없는 주문 · 휴지통에 있는 주문이 섞였을 때.
        OwnerPolicyError: 고른 담당자로는 주문을 만들 수 없을 때.
    """
    local = now or now_kst()
    event_now = now_utc_naive()
    ids = sorted({int(oid) for oid in order_ids})
    if not ids:
        raise OrderCopyError("복사할 주문을 선택하세요.")
    owner_user_id = resolve_order_owner(session, actor=actor, requested_owner_user_id=requested_owner_user_id)
    originals = lock_orders_to_copy(session, ids)
    missing = [oid for oid in ids if oid not in originals]
    if missing:
        raise OrderCopyError(f"복사할 수 없는 주문입니다: {missing}")
    results: list[tuple[int, Order]] = []
    for oid in ids:
        copied = _copy_one(
            session,
            originals[oid],
            actor_user_id=actor.id,
            owner_user_id=owner_user_id,
            local=local,
            event_now=event_now,
        )
        results.append((oid, copied))
    return results
