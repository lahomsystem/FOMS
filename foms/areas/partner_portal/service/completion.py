"""협력사에 보여 줄 시공 완료 사진과 AS 진행."""

from __future__ import annotations

from typing import Any

from foms.areas.partner_portal.schemas.completion import CONSTRUCTION_CATEGORY
from foms.services.orders.as_cycle_service import AS_IN_PROGRESS, AS_RECEIVED, project_current_as_cycle
from foms.services.orders.as_drawing import drawing_request_log_ids
from models import Order, OrderAttachment

_AS_STATUS_LABELS = {AS_RECEIVED: "접수됨 · 우리 AS 팀 확인 중", AS_IN_PROGRESS: "진행 중"}


def _photo_view(att: OrderAttachment) -> dict[str, Any]:
    """사진 한 장 — 주소는 웹 층이 key 로 만든다(services 는 api 를 부르지 않는다: 층 의존 규칙)."""
    return {
        "id": att.id,
        "filename": att.filename,
        "storage_key": att.storage_key,
        "thumbnail_key": att.thumbnail_key or att.storage_key,
        "is_image": (att.file_type or "") == "image",
    }


def construction_photos_for_partner(db, order: Order) -> list[dict[str, Any]]:
    """완공 사진(시공팀 사진) 목록 — 올린 순서."""
    rows = (
        db.query(OrderAttachment)
        .filter(OrderAttachment.order_id == order.id, OrderAttachment.category == CONSTRUCTION_CATEGORY)
        .order_by(OrderAttachment.created_at.asc(), OrderAttachment.id.asc())
        .all()
    )
    return [_photo_view(a) for a in rows if a.storage_key]


def _current_cycle_log_ids(order: Order, cycle_id: Any) -> set[str]:
    logs = ((order.structured_data or {}).get("shipment") or {}).get("as_log") or []
    return {str(e.get("id")) for e in logs if isinstance(e, dict) and e.get("cycle_id") == cycle_id and e.get("id")}


def _visit(order: Order, cycle: dict[str, Any], is_open: bool) -> tuple[str, str]:
    """방문 예정 날짜 · 시간. AS 화면은 ``schedule.as_visit`` 에 바로 저장하고 ``AS_SCHEDULE`` 기록을 남기지
    않는다(``field_update`` ``as_visit_date``) — 진행 중인 AS 건이면 그 칸도 읽는다(PARTNER-FOMS 6 §1-8)."""
    date, time = cycle.get("visit_date") or "", cycle.get("visit_time") or ""
    if date or not is_open:
        return date, time
    sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    visit = ((sd.get("schedule") or {}).get("as_visit") or {})
    return str(visit.get("date") or ""), str(visit.get("time") or "")


def as_progress_for_partner(db, order: Order) -> dict[str, Any] | None:
    """현재 AS 건 진행 상황. AS 건이 없으면 None."""
    cycle = project_current_as_cycle(order)
    if cycle is None:
        return None
    log_ids = _current_cycle_log_ids(order, cycle.get("cycle_id")) - drawing_request_log_ids(order.structured_data or {})
    photos = []
    if log_ids:
        rows = (
            db.query(OrderAttachment)
            .filter(OrderAttachment.order_id == order.id, OrderAttachment.category == "as",
                    OrderAttachment.as_log_id.in_(log_ids))
            .order_by(OrderAttachment.id.asc())
            .all()
        )
        photos = [_photo_view(a) for a in rows if a.storage_key]
    status = cycle.get("status")
    is_open = status in (AS_RECEIVED, AS_IN_PROGRESS)
    visit_date, visit_time = _visit(order, cycle, is_open)
    return {
        "status": status,
        "status_label": _AS_STATUS_LABELS.get(status, "처리 완료"),
        "is_open": is_open,
        "visit_date": visit_date,
        "visit_time": visit_time,
        "opened_at": str(cycle.get("opened_at") or "")[:10],
        "photos": photos,
    }
