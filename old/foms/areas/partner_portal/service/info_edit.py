"""협력사가 고치는 주문 정보."""

from __future__ import annotations

import copy
from typing import Any

from sqlalchemy.orm.attributes import flag_modified

from foms.areas.partner_portal.queries.info_edit import _notify_cs
from foms.areas.partner_portal.service.items_edit import (
    EDIT_CLOSED_MESSAGE,
    MAX_EDIT_HISTORY,
    PartnerItemsError,
    partner_edit_open,
    partner_notice_team,
)
from foms.areas.partner_portal.service.schedule_request import (
    clean_date,
    clean_request,
    clean_time,
    notify_shipment_request,
    request_open,
)
from foms.services.audit_writer import normalize_security_detail
from foms.services.auth.partner_scope import partner_can_read_order
from foms.services.datetime_kst import now_kst
from foms.services.order_geocode import reset_order_geocode_on_address_change
from foms.services.orders.revision import execute_single_order_write, lock_order_row
from models import SecurityLog

INFO_EDIT_POLICY_ID = "PARTNER_INFO_EDIT"

# 접수 확인 중에만 고치는 칸(payload 키 → 원문 사본 자리는 아래 _apply_info).
INFO_KEYS = ("customer_name", "customer_phone", "address", "measured_on", "measured_time")
REQUEST_KEYS = ("requested_construction_date", "requested_construction_time")


def _apply_info(sd: dict[str, Any], intake: dict[str, Any], data: dict[str, Any]) -> dict[str, str]:
    name = str(data.get("customer_name") or "").strip()[:50]
    phone = str(data.get("customer_phone") or "").strip()[:30]
    address = str(data.get("address") or "").strip()[:300]
    if not name or not phone or not address:
        raise PartnerItemsError("고객 이름 · 연락처 · 현장 주소를 넣어 주세요.")
    customer = sd.setdefault("parties", {}).setdefault("customer", {})
    customer.update({"name": name, "phone": phone})
    sd.setdefault("site", {})["address_full"] = address
    intake["customer"] = {"name": name, "phone": phone}
    intake["address"] = address
    intake["measured_on"] = clean_date(data.get("measured_on")) or None
    intake["measured_time"] = clean_time(data.get("measured_time")) or None
    return {"name": name, "phone": phone, "address": address}


def _asked_parts(order: Any, data: dict[str, Any]) -> tuple[bool, bool]:
    """``(정보를 고치나, 희망 시공일을 고치나)``. 고칠 것이 없거나 때가 지났으면 거부한다."""
    wants_info = any(k in data for k in INFO_KEYS)
    wants_request = any(k in data for k in REQUEST_KEYS)
    if not wants_info and not wants_request:
        raise PartnerItemsError("고칠 내용이 없습니다.")
    if wants_info and not partner_edit_open(order):
        raise PartnerItemsError(EDIT_CLOSED_MESSAGE, 409)
    if wants_request and not request_open(order.structured_data or {}, order.erp_stage_code or ""):
        raise PartnerItemsError("시공일이 이미 정해졌습니다. 바꾸려면 저희 출고 담당자에게 알려 주세요.", 409)
    return wants_info, wants_request


def _edit_doc(sd: dict[str, Any], data: dict[str, Any], user: Any, *,
              wants_info: bool, wants_request: bool) -> tuple[dict[str, str] | None, bool]:
    """문서 사본을 고치고 고치기 전 값을 이력에 남긴다. ``(고친 정보, 희망 시공일이 바뀌었나)`` 를 준다."""
    intake = sd.setdefault("partner_intake", {})
    before = {k: copy.deepcopy(intake.get(k)) for k in
              ("customer", "address", "measured_on", "measured_time", "requested_construction")}
    info = _apply_info(sd, intake, data) if wants_info else None
    request_changed = False
    if wants_request:
        request = clean_request(data)
        request_changed = request != before["requested_construction"]
        intake["requested_construction"] = request
    history = list(intake.get("info_edits") or [])
    history.append({"at": now_kst().isoformat(), "by_user_id": user.id, "by_name": user.name, "before": before})
    intake["info_edits"] = history[-MAX_EDIT_HISTORY:]
    return info, request_changed


def _address_changed(old_sd: dict[str, Any], info: dict[str, str] | None) -> bool:
    if not info:
        return False
    site = old_sd.get("site") if isinstance(old_sd.get("site"), dict) else {}
    return info["address"] != str(site.get("address_full") or "").strip()


def _save_info(db, order: Any, user: Any, data: dict[str, Any], sd: dict[str, Any], *,
               info: dict[str, str] | None, address_changed: bool) -> None:
    def _write(locked):
        locked.structured_data = sd
        flag_modified(locked, "structured_data")
        if info:
            locked.customer_name, locked.phone, locked.address = info["name"], info["phone"], info["address"]
        if address_changed:
            reset_order_geocode_on_address_change(locked, info["address"])

    execute_single_order_write(db, order_id=order.id, actor_user_id=user.id, policy_id=INFO_EDIT_POLICY_ID,
                               payload={k: data.get(k) for k in (*INFO_KEYS, *REQUEST_KEYS) if k in data},
                               write=_write)


def _tell_us(db, user: Any, order: Any, sd: dict[str, Any], *, info_changed: bool, request_changed: bool) -> None:
    """고친 것을 우리 쪽 담당 팀에 알린다."""
    customer = str(((sd.get("parties") or {}).get("customer") or {}).get("name") or "").strip()
    if info_changed:
        _notify_cs(db, user, order.id, customer, partner_notice_team(order))
    request = sd["partner_intake"].get("requested_construction")
    if request_changed and request:
        notify_shipment_request(db, user, order.id, customer, request)


def update_partner_info(db, user: Any, order_id: int, payload: Any) -> dict[str, Any]:
    """협력사가 보낸 주문의 정보를 고친다(호출자가 commit).

    Returns:
        ``{"address_changed": bool, "request_changed": bool}`` — 라우트가 지도 좌표 다시 찾기 · 알림 배지에 쓴다.

    Raises:
        PartnerItemsError: 주문 없음(404) · 고칠 수 있는 때가 지남(409) · 빈 칸(400).
    """
    order = lock_order_row(db, order_id)
    if order is None or order.deleted_at is not None or not partner_can_read_order(user, order):
        raise PartnerItemsError("주문을 찾을 수 없습니다.", 404)
    data = payload if isinstance(payload, dict) else {}
    wants_info, wants_request = _asked_parts(order, data)
    old_sd = order.structured_data or {}
    sd = copy.deepcopy(old_sd)
    info, request_changed = _edit_doc(sd, data, user, wants_info=wants_info, wants_request=wants_request)
    address_changed = _address_changed(old_sd, info)
    _save_info(db, order, user, data, sd, info=info, address_changed=address_changed)
    db.add(SecurityLog(
        user_id=user.id,
        message=f"협력사 주문 정보 고침: #{order.id}",
        action="PARTNER_ORDER_INFO_EDITED",
        target_type="order",
        target_id=order.id,
        detail=normalize_security_detail({"partner_org_id": order.partner_org_id, "info": bool(info),
                                          "address_changed": address_changed, "request_changed": request_changed}),
    ))
    _tell_us(db, user, order, sd, info_changed=bool(info), request_changed=request_changed)
    return {"address_changed": address_changed, "request_changed": request_changed}
