"""협력사에 보여 줄 주문 한 건."""

from __future__ import annotations

import copy
from typing import Any

from foms.areas.partner_portal.service.items_edit import PARTNER_ITEM_KEYS, partner_edit_open
from foms.areas.partner_portal.service.order_list import as_finished, stage_badge_text
from foms.areas.partner_portal.service.orders import partner_stage_label
from foms.areas.partner_portal.service.schedule_request import request_open
from foms.areas.partner_portal.service.values import as_dict, as_text
from foms.services.auth.partner_scope import partner_drawing_status
from models import Order

# 진행 칸(쉬운 단계). 내부 단계 코드 → 칸 번호. AS 는 "완료" 칸에 둔다(AS 진행은 완공 사진 탭이 보여 준다).
PARTNER_STEPS = ("접수 확인", "도면 작업", "도면 확인", "생산", "시공", "완료")

_STEP_OF_STAGE = {
    "RECEIVED": 0, "MEASURE": 0, "DRAWING": 1, "CONFIRM": 2, "PRODUCTION": 3, "CONSTRUCTION": 4,
    "CS": 5, "COMPLETED": 5, "AS": 5, "AS_RECEIVED": 5, "AS_COMPLETED": 5,
}


def partner_steps(stage: str) -> list[dict[str, str]]:
    """쉬운 단계 진행 칸(주문 화면 · 새 주문)."""
    now = _STEP_OF_STAGE.get(stage, 0)
    return [
        {"label": label, "state": "done" if i < now else ("now" if i == now else "todo")}
        for i, label in enumerate(PARTNER_STEPS)
    ]


def _items(sd: dict[str, Any]) -> list[dict[str, Any]]:
    rows = []
    for item in sd.get("items") or []:
        if not isinstance(item, dict):
            continue
        row = {key: copy.deepcopy(item[key]) for key in PARTNER_ITEM_KEYS if item.get(key) not in (None, "")}
        rows.append({**row, "uid": as_text(item.get("uid")), "spec_rows": _spec_rows(item)})
    return rows


def _spec_rows(item: dict[str, Any]) -> list[dict[str, str]]:
    """규격 줄. 옛 품목(줄 없이 첫 줄 칸만)도 한 줄로 보인다."""
    keys = ("spec_width", "spec_depth", "spec_height")
    rows = [{k: as_text(r.get(k)) for k in keys} for r in item.get("spec_rows") or [] if isinstance(r, dict)]
    return rows or [{k: as_text(item.get(k)) for k in keys}]


def build_partner_order_view(order: Order) -> dict[str, Any]:
    """협력사 주문 화면이 받는 값(허용 키만). 금액 · 견적 · 입금 · 비고 · 내부 표시는 없다."""
    sd = as_dict(order.structured_data)
    intake = as_dict(sd.get("partner_intake"))
    parties = as_dict(sd.get("parties"))
    customer = as_dict(parties.get("customer"))
    manager = as_dict(parties.get("manager"))
    notes = as_dict(sd.get("notes"))  # 협력사 주문은 등록 때 문자열(보낸 메모)이라 dict 일 때만 읽는다
    site = as_dict(sd.get("site"))
    construction = as_dict(as_dict(sd.get("schedule")).get("construction"))
    stage = (order.erp_stage_code or "").upper()
    drawing_status = partner_drawing_status(sd)
    return {
        "id": order.id,
        "customer_name": as_text(customer.get("name")) or as_text(order.customer_name),
        "customer_phone": as_text(customer.get("phone")) or as_text(order.phone),
        "phone_note": as_text(notes.get("phone_note")),
        "received_by": as_text(intake.get("submitted_by_name")),
        "received_date": as_text(order.received_date),
        "received_time": as_text(order.received_time),
        "manager_user_id": manager.get("partner_user_id"),
        "manager_name": as_text(manager.get("partner_user_name")),
        "manager_phone": as_text(manager.get("phone")),
        "stage_code": stage,
        "stage_label": partner_stage_label(order.erp_stage_code, order.as_axis_status,
                                           drawing_status == "CONFIRMED",
                                           drawing_status == "TRANSFERRED"),
        "steps": partner_steps(stage),
        "badge": stage_badge_text(partner_stage_label(order.erp_stage_code, order.as_axis_status,
                                                      drawing_status == "CONFIRMED",
                                                      drawing_status == "TRANSFERRED"),
                                  drawing_status,
                                  as_finished(order.erp_stage_code, order.as_axis_status, order.as_completed_date)),
        "address": as_text(site.get("address_full")) or as_text(order.address),
        "address_note": as_text(notes.get("address_note")),
        "measured_on": as_text(intake.get("measured_on")),
        "measured_time": as_text(intake.get("measured_time")),
        "requested_date": as_text(as_dict(intake.get("requested_construction")).get("date")),
        "requested_time": as_text(as_dict(intake.get("requested_construction")).get("time")),
        "measurement_note": as_text(notes.get("measurement_note")),
        "construction_date": as_text(construction.get("date")) or as_text(order.erp_construction_date),
        "construction_time": as_text(construction.get("time")),
        "memo": as_text(intake.get("memo")),
        "submitted_at": as_text(intake.get("submitted_at"))[:16].replace("T", " "),
        "items": _items(sd),
        # 접수 확인 중 · 도면 단계에서 저희 첫 도면 전까지.
        "items_editable": partner_edit_open(order),
        # 희망 시공일은 우리가 시공일을 정하기 전까지 고친다(§18).
        "request_editable": request_open(sd, stage),
    }
