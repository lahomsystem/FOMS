"""AS 도면 주고받기의 규칙."""

from __future__ import annotations

import hashlib
import json
import logging
from typing import Any

from foms.areas.drawing_as.queries import records
from foms.areas.drawing_as.queries.order import whole_order
from foms.areas.drawing_as.service.drawing import open_as_cycle_id
from foms.services.as_content_safety import as_content_html_to_text
from foms.services.audit_message_display import describe_order_action
from foms.services.common.dashboard_cache import (
    DASHBOARD_FAMILY_DRAWING,
    DASHBOARD_FAMILY_ORDERS,
    invalidate_dashboard_families,
)
from foms.services.datetime_kst import now_utc_naive
from foms.services.orders.as_cycle_service import current_cycle
from foms.services.orders.audit_order_context import order_audit_context

logger = logging.getLogger(__name__)


def request_hashes(command: str, order_id: int, body: dict) -> tuple[str, str]:
    scope = hashlib.sha256(f"AS_DRAWING:{command}:{order_id}".encode()).hexdigest()
    req = hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()
    return scope, req


#: 명령 → 감사 행위 이름(표시 문장은 audit_message_display 가 만든다).
_AUDIT_ACTIONS = {
    "start": "AS_DRAWING_STARTED",
    "request": "AS_DRAWING_REQUESTED",
    "transfer": "AS_DRAWING_TRANSFERRED",
    "confirm": "AS_DRAWING_CONFIRMED",
    "request-revision": "AS_DRAWING_REVISION_REQUESTED",
    "cancel": "AS_DRAWING_CANCELLED",
    "files-add": "AS_DRAWING_FILES_ADDED",   # as_drawing_files.py
    "file-remove": "AS_DRAWING_FILE_REMOVED",
}


def write_audit(db, order_id: int, user: Any, command: str, body: dict, result: dict) -> None:
    """행위 1건 = 감사 1행(같은 트랜잭션 — 부르는 쪽이 commit). 연락처·주소는 싣지 않는다."""
    order = whole_order(db, order_id)
    context = order_audit_context(order) if order is not None else {}
    action = _AUDIT_ACTIONS[command]
    rnd = (result or {}).get("round") or {}
    note = str(body.get("note") or body.get("reason") or body.get("memo") or "")[:200] or None
    # SecurityLog 를 같은 세션에 바로 싣는다 — API 층은 웹 층(log_access)을 부르지 않는다(레이어 래칫).
    records.add_audit(
        db,
        user_id=user.id,
        message=describe_order_action(order_id=order_id, action=action, note=note, **context),
        action=action, target_type="order", target_id=int(order_id),
        detail={"round_id": rnd.get("round_id"), "round_no": rnd.get("no"), "status": rnd.get("status"),
                "note": note, **context},
    )


def clear_boards(order_id: int) -> None:
    try:
        invalidate_dashboard_families(DASHBOARD_FAMILY_DRAWING, DASHBOARD_FAMILY_ORDERS)
    except Exception as err:  # noqa: BLE001 — fail-open(TTL 이 결국 맞춘다)
        logger.warning("[AS_DRAWING] cache invalidate failed (order %s): %s", order_id, err)


def actor_of(user: Any) -> tuple[Any, str]:
    return getattr(user, "id", None), getattr(user, "name", None) or getattr(user, "username", "") or ""


def now_text() -> str:
    return now_utc_naive().isoformat()


def open_as_view(sd: dict) -> dict | None:
    """열린 AS 접수 요약(화면이 '이 접수에 묶기'로 보여 준다)."""
    if not open_as_cycle_id(sd):
        return None
    cycle = current_cycle(sd) or {}
    shipment = sd.get("shipment") if isinstance(sd.get("shipment"), dict) else {}
    return {
        "cycle_id": cycle.get("cycle_id"),
        "received_date": cycle.get("received_date") or "",
        "content": as_content_html_to_text(shipment.get("as_content") or "")[:300],
    }
