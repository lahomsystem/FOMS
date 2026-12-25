"""출고 시공자가 바뀌면 붙여 둔 AS 의 시공자를 맞춘다."""

from __future__ import annotations

import copy
import logging
import uuid
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from foms.areas.ship_assign.service.item_workers import clean_names, order_names
from foms.areas.ship_recommend.service.as_link import (
    ASRecommendationError,
    _lock_pair,
    _read_snapshots,
    _require_open_cycle,
    _safe_int,
    _write_ship_recommendations,
)
from foms.areas.ship_recommend.service.as_link_parts import (
    _shipment_names,
    _write_as_names,
)
from foms.services.datetime_kst import now_utc_naive
from foms.services.orders.as_log import append_system_log
from foms.services.orders.as_schedule_link import SOURCE_SHIPMENT, read_link
from models import Order, SecurityLog

logger = logging.getLogger("foms.services.shipment.as_recommendation_sync")


def _names(raw: Optional[List[Any]]) -> List[str]:
    """견줌용 이름 목록(None · 빈 값 · 공백 정리)."""
    return clean_names(raw) if isinstance(raw, list) else []


def _snapshot_to_follow(ship: Order, as_order: Order) -> Optional[Dict[str, Any]]:
    """AS 를 출고 시공자에 맞춰야 하면 새로 적을 연결 기록을, 그대로 둘 것이면 None 을 준다."""
    rec = next((r for r in _read_snapshots(ship) if _safe_int(r.get("as_order_id")) == as_order.id), None)
    if rec is None:
        return None
    link = read_link(as_order.structured_data or {}) or {}
    if link.get("source") != SOURCE_SHIPMENT or _safe_int(link.get("ref_order_id")) != ship.id:
        return None
    try:
        _require_open_cycle(as_order, None)
    except ASRecommendationError:
        return None
    remembered = rec.get("applied_names")
    if remembered is None:
        remembered = rec.get("previous_names")
    current = _names(_shipment_names(as_order))
    ship_names = order_names(ship.structured_data or {})
    # 넣은 뒤 AS 시공자를 손으로 바꿨으면 그대로 둔다.
    if current != _names(remembered) or current == ship_names:
        return None
    return {**copy.deepcopy(rec), "applied_names": list(ship_names)}


def _sync_one(session: Session, ship_id: int, as_id: int, actor_user_id: Any) -> bool:
    """AS 하나를 출고 시공자에 맞춘다(한 tx, 커밋까지). 바꿨으면 True."""
    ship, as_order = _lock_pair(session, ship_id, as_id)
    snapshot = _snapshot_to_follow(ship, as_order)
    if snapshot is None:
        return False
    ship_names = list(snapshot["applied_names"])
    log_text = (f"출고 #{ship.id} 시공자 따라 바꿈: {', '.join(ship_names)}" if ship_names
                else f"출고 #{ship.id} 시공자 비움 따라 비움")

    def _mutator(sd: dict) -> None:
        _write_as_names(sd, list(ship_names))
        append_system_log(sd, text=log_text)

    change_set_id = str(uuid.uuid4())
    change_count = _write_ship_recommendations(
        session, ship.id, as_order.id, snapshot, actor_user_id=actor_user_id,
        event_type="AS_RECOMMENDATION_WORKERS_SYNCED",
        payload={
            "domain": "SHIPMENT_DOMAIN", "action": "AS_RECOMMENDATION_WORKERS_SYNCED",
            "shipment_order_id": ship.id, "as_order_id": as_order.id,
            "applied_names": list(ship_names), "change_method": "API",
            "source_screen": "erp_shipment_dashboard",
        },
        now=now_utc_naive(), as_sd_mutator=_mutator, change_set_id=change_set_id,
    )
    session.add(SecurityLog(
        user_id=actor_user_id,
        message=f"출고 시공자 따라 AS 시공자 맞춤: 출고 #{ship.id} → AS #{as_order.id}",
        detail={"change_set": change_set_id, "change_count": change_count,
                "shipment_order_id": ship.id, "as_order_id": as_order.id},
    ))
    session.commit()
    return True


def sync_linked_as_workers(session: Session, *, ship_order: Order, actor_user_id: Any) -> List[int]:
    """출고 주문에 묶인 AS 들의 시공자를 출고 시공자와 같게 맞춘다(출고 저장 커밋 **뒤** 부른다).

    Args:
        session: 요청 세션(출고 저장은 이미 커밋됨).
        ship_order: 시공자를 막 저장한 출고 주문.
        actor_user_id: 저장한 사람.

    Returns:
        시공자를 바꾼 AS 주문 id 목록.
    """
    ship_id = int(ship_order.id)
    as_ids = [i for i in (_safe_int(r.get("as_order_id")) for r in _read_snapshots(ship_order)) if i]
    changed: List[int] = []
    for as_id in as_ids:
        try:
            if _sync_one(session, ship_id, as_id, actor_user_id):
                changed.append(as_id)
        except Exception:  # noqa: BLE001 — 출고 저장은 이미 끝났고 AS 하나가 실패해도 나머지는 맞춘다
            session.rollback()
            logger.warning("[AS-REC] 묶인 AS 시공자 맞추기 실패 ship=%s as=%s", ship_id, as_id, exc_info=True)
    return changed


__all__ = ["sync_linked_as_workers"]
