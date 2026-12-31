"""출고 줄 시공자를 고치면 그 줄에 묶인 AS 줄 시공자도 같이 고친다(2026-12-16 사장님 핫픽스).

AS 탭 [매칭] · 출고 [넣기]로 출고 주문에 묶인 AS 는 넣던 순간의 출고 시공자만 받았다. 출고 주문에 시공자가
아직 없을 때 묶으면 AS 는 '시공자 없음' 묶음에 남고, 나중에 출고 탭에서 기사를 넣어도 AS 는 따라오지 않았다.
여기서는 출고 시공자 저장이 커밋된 **뒤** 묶인 AS 마다 이름 배열을 출고와 같게 맞춘다.

규칙
- 묶인 AS = 출고 주문 ``sd.shipment.recommendations`` 에 snapshot 이 있고, AS 의 기준 일정 링크가 이 출고 주문을 가리키는 것.
- 넣은 뒤 AS 시공자를 손으로 바꿨으면(지금 이름 ≠ snapshot 이 기억하는 이름) 건드리지 않는다.
- 맞출 때 snapshot ``applied_names`` 도 새 이름으로 고친다 — [연결 해제] · [취소]가 ``previous_names`` 로 되돌리는 길을 지킨다.
- 끝난 AS · 회차 없는 AS 는 건너뛴다. 한 AS 가 실패해도 다른 AS · 이미 커밋된 출고 저장은 그대로다(로그만).
"""
from __future__ import annotations

import copy
import logging
import uuid
from typing import Any, List, Optional, Tuple

from sqlalchemy.orm import Session

from foms.services.datetime_kst import now_utc_naive
from foms.services.orders.as_log import append_system_log
from foms.services.orders.as_schedule_link import SOURCE_SHIPMENT, read_link
from foms.services.shipment.as_recommendation import (
    ASRecommendationError,
    _lock_pair,
    _read_snapshots,
    _require_open_cycle,
    _safe_int,
    _write_ship_recommendations,
)
from foms.services.shipment.as_recommendation_parts import _shipment_names, _write_as_names
from foms.services.shipment.item_workers import clean_names, order_names
from models import Order, SecurityLog

logger = logging.getLogger(__name__)


def _names(raw: Optional[List[Any]]) -> List[str]:
    """견줌용 이름 목록(None · 빈 값 · 공백 정리)."""
    return clean_names(raw) if isinstance(raw, list) else []


def _sync_one(session: Session, ship_id: int, as_id: int, actor_user_id: Any) -> Optional[int]:
    """AS 하나를 출고 시공자에 맞춘다(한 tx, 커밋까지). 바꿨으면 출고 주문의 새 판 번호, 안 바꿨으면 None."""
    ship, as_order = _lock_pair(session, ship_id, as_id)
    rec = next((r for r in _read_snapshots(ship) if _safe_int(r.get("as_order_id")) == as_id), None)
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
    if current != _names(remembered):
        return None  # 넣은 뒤 AS 시공자를 손으로 바꿨다 — 그대로 둔다.
    ship_names = order_names(ship.structured_data or {})
    if current == ship_names:
        return None
    snapshot = copy.deepcopy(rec)
    snapshot["applied_names"] = list(ship_names)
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
    resulting_version = int(ship.mutation_version)
    session.commit()
    return resulting_version


def sync_linked_as_workers(
    session: Session, *, ship_order: Order, actor_user_id: Any, saved_version: Optional[int] = None,
) -> Tuple[List[int], Optional[int]]:
    """출고 주문에 묶인 AS 들의 시공자를 출고 시공자와 같게 맞춘다(출고 저장 커밋 **뒤** 부른다).

    Args:
        session: 요청 세션(출고 저장은 이미 커밋됨).
        ship_order: 시공자를 막 저장한 출고 주문.
        actor_user_id: 저장한 사람.
        saved_version: 방금 끝난 출고 저장의 판 번호.

    Returns:
        ``(시공자를 바꾼 AS 주문 id 목록, 화면에 줄 판 번호)``. AS 를 맞출 때도 출고 주문의 판 번호가 하나씩 오른다. 저장한 판에서
        우리가 올린 만큼만 따라간다. 그사이 남이 저장했으면 거기서 멈춰, 화면의 다음 저장이 409 로 막히게 둔다.
    """
    ship_id = int(ship_order.id)
    as_ids = [i for i in (_safe_int(r.get("as_order_id")) for r in _read_snapshots(ship_order)) if i]
    changed: List[int] = []
    for as_id in as_ids:
        try:
            resulting = _sync_one(session, ship_id, as_id, actor_user_id)
            if resulting is None:
                continue
            changed.append(as_id)
            if saved_version is not None and resulting == saved_version + 1:
                saved_version = resulting
        except Exception:  # noqa: BLE001 - 출고 저장은 이미 끝났다. AS 하나 실패가 다른 AS 를 막지 않는다.
            session.rollback()
            logger.warning("[AS-REC] 묶인 AS 시공자 맞추기 실패 ship=%s as=%s", ship_id, as_id, exc_info=True)
    return changed, saved_version


__all__ = ["sync_linked_as_workers"]
