"""출고 지도 핀에 표 번호와 색을 붙인다."""

from __future__ import annotations

from typing import Any

from foms.services.shipment_dashboard_helpers import AS_SHIPMENT_STATUSES

#: AS 핀 · 일반 핀 색(출고 시안 — AS 빨강 · 출고 파랑).
AS_PIN = ("#B42318", "#FFFFFF")
SHIP_PIN = ("#2563EB", "#FFFFFF")


def _construction_time(order: Any) -> str:
    sd = order.structured_data if isinstance(getattr(order, "structured_data", None), dict) else {}
    shipment = sd.get("shipment") if isinstance(sd.get("shipment"), dict) else {}
    schedule = sd.get("schedule") if isinstance(sd.get("schedule"), dict) else {}
    construction = schedule.get("construction") if isinstance(schedule.get("construction"), dict) else {}
    return str(shipment.get("construction_time") or construction.get("time") or "").strip()


def decorate_ship_items(items: list[dict], orders_by_id: dict[int, Any], marks: dict[int, tuple[int, bool]]) -> None:
    """지도 점 · 목록 칸에 표 번호 · AS 표시 · 시공 시간 · 핀 색을 붙인다(제자리)."""
    for item in items:
        order = orders_by_id.get(item.get("id"))
        no, is_as = marks.get(item.get("id"), (0, False))
        if not marks and order is not None:
            is_as = str(getattr(order, "status", "") or "") in AS_SHIPMENT_STATUSES
        name = str(item.get("customer_name") or "-")
        label = (f"AS {no}" if is_as else str(no)) if no else ("AS" if is_as else "")
        item["customer_name"] = f"{label} {name}".strip()
        item["pin_prefix"], item["pin_name"] = label, name  # 지도 핀은 이름만 8글자로 센다(번호에 밀려 잘리지 않게)
        item["ship_no"] = no
        item["ship_as"] = is_as
        if order is not None:
            item["measurement_time"] = _construction_time(order)
        bg, text = AS_PIN if is_as else SHIP_PIN
        item["manager_bg_color"], item["manager_text_color"], item["manager_bg_source"] = bg, text, "palette"
