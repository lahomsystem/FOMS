"""출고 칸 저장을 커밋한 뒤의 일. 묶인 AS 맞추기 · 캐시 비우기 · 알림 · 화면에 줄 값.

여기서 난 실패는 이미 끝난 저장을 되돌리지 못하므로 로그만 남긴다.
"""

from __future__ import annotations

import logging
from typing import Any

from foms.areas.ship_assign.service.item_load import load_places, resolve_item_load
from foms.areas.ship_assign.service.item_workers import (
    ITEM_WORKERS_KEY,
    is_split,
    item_workers_view,
    order_names,
)
from foms.areas.ship_assign.service.main_installers import main_view
from foms.areas.ship_assign.service.save_order import SavedChanges
from foms.areas.ship_assign.service.save_request import ITEM_LOAD_KEY, SaveRequest
from foms.areas.ship_assign.service.separate_install import separate_map
from foms.areas.ship_recommend.service.as_link_commit import (
    invalidate_after_commit as invalidate_after_as_recommendation_commit,
)
from foms.areas.ship_recommend.service.as_link_sync import sync_linked_as_workers
from foms.core.cache import (
    DASHBOARD_FAMILY_SHIPMENT,
    invalidate_order_dashboard_families,
)
from foms.core.notify import invalidate_badge_cache_for_user_ids
from foms.services.erp_shipment_settings import load_erp_shipment_settings
from foms.services.notifications.installer_notices import (
    added_names,
    notify_installer_assigned,
)
from foms.services.notifications.shipment_load_change import notify_load_change
from models import Order

__all__ = ["answer_data", "run_after_save"]

logger = logging.getLogger("foms.api.shipment.settings")


def _invalidate_shipment_after_workers(order: Order) -> None:
    """출고 캐시 묶음을 비운다.

    저장 엔진은 주문 단계 묶음만 비우므로, 이것이 없으면 날짜 숫자 · 남은 자수 · 인원이 출고 캐시가 살아 있는 동안 옛 값이다.
    """
    try:
        invalidate_order_dashboard_families(order, extra=(DASHBOARD_FAMILY_SHIPMENT,))
    except Exception:
        logger.warning("[ERP_SHIPMENT] shipment cache invalidate failed", exc_info=True)


def _sync_linked_as_workers(db: Any, order: Order, actor_id: Any, version: int | None) -> int | None:
    """이 출고 주문에 묶인 AS 의 시공자도 같게 맞추고, 화면에 줄 판 번호를 준다."""
    try:
        changed, version = sync_linked_as_workers(db, ship_order=order, actor_user_id=actor_id, saved_version=version)
        if changed:
            invalidate_after_as_recommendation_commit("shipment_workers_sync_linked_as")
    except Exception:
        db.rollback()
        logger.warning("[ERP_SHIPMENT] 묶인 AS 시공자 맞추기 실패 order=%s", getattr(order, "id", None), exc_info=True)
    return version


def _notify_load_change(db: Any, order: Order, changes: dict, actor_id: Any, actor_name: str) -> list[str]:
    """상차지가 실제로 바뀐 저장을 시공 담당에게 알리고, 받은 이름을 준다."""
    try:
        return notify_load_change(
            db, order, changes, actor_user_id=actor_id, actor_name=actor_name,
            forget_badges=invalidate_badge_cache_for_user_ids,
        )
    except Exception:
        db.rollback()
        logger.warning("[ERP_SHIPMENT] 상차지 변경 알림 실패 order=%s", getattr(order, "id", None), exc_info=True)
        return []


def run_after_save(
    db: Any, order: Order, request: SaveRequest, saved: SavedChanges, version: int | None,
) -> int | None:
    """묶인 AS 맞추기 → 캐시 비우기 → 새로 넣은 시공자에게 알림. 다시 보낸 요청이면 부르지 않는다.

    Returns:
        화면에 줄 판 번호. 묶인 AS 를 맞추느라 오른 만큼 ``version`` 보다 높다.
    """
    workers_changed = bool(request.worker_keys) and not request.main_row
    if workers_changed:
        version = _sync_linked_as_workers(db, order, request.actor_id, version)
    if request.worker_keys or saved.load or {"as_note", "as_seq"} & set(request.payload):
        _invalidate_shipment_after_workers(order)
    if workers_changed and saved.names:
        notify_installer_assigned(db, order, added_names(*saved.names), actor_user_id=request.actor_id)
    return version


def _workers_data(order: Order, request: SaveRequest) -> dict[str, Any]:
    """시공자를 보낸 저장의 답. 합친 이름과, 품목 칸을 쓰는 주문이면 살아 있는 품목 전부의 이름."""
    sd = getattr(order, "structured_data", None)
    if request.main_row and sd is not None:
        sd = main_view(sd)
    data: dict[str, Any] = {"construction_workers": order_names(sd)}
    if ITEM_WORKERS_KEY in request.worker_keys or is_split(sd):
        data[ITEM_WORKERS_KEY] = item_workers_view(sd, separate_map(load_erp_shipment_settings()))
    return data


def answer_data(db: Any, order: Order, request: SaveRequest, saved: SavedChanges, *, replayed: bool) -> dict[str, Any]:
    """같은 주문의 다른 칸을 다시 그리는 데 쓸 값. 상차지를 보낸 저장이면 여기서 시공 담당에게 알린다.

    Returns:
        시공자를 보냈으면 ``construction_workers``(· ``item_workers``), 번호를 새로 단 품목이 있으면 ``item_refs``,
        상차지를 보냈으면 ``item_load`` · ``load_places`` · ``load_notified``(알림 받은 이름).
    """
    data = _workers_data(order, request) if request.worker_keys else {}
    if saved.refs:
        data["item_refs"] = saved.refs
    if ITEM_LOAD_KEY in request.payload:
        notified = [] if replayed or not saved.load else _notify_load_change(
            db, order, saved.load, request.actor_id, request.actor_name)
        data.update(item_load=resolve_item_load(order), load_places=load_places(order), load_notified=notified)
    return data
