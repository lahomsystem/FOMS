"""AS 를 붙일 때 쓰는 작은 조각."""

from __future__ import annotations

import copy
import datetime
from typing import Any, Callable, Dict, List, Optional

from foms.areas.ship_assign.service.writer import (
    apply_shipment_settings,
    build_shipment_settings_patch,
)
from foms.services.orders.as_log import append_system_log
from foms.services.orders.as_schedule_link import (
    SOURCE_SHIPMENT,
    clear_link,
    write_link,
)
from models import Order


def _shipment_names(order: Order) -> Optional[List[Any]]:
    """주문의 시공자 이름 배열(``sd.shipment.construction_workers``) 원본. 키가 없으면 None."""
    sd = getattr(order, "structured_data", None) or {}
    shipment = sd.get("shipment") if isinstance(sd, dict) else None
    if not isinstance(shipment, dict) or "construction_workers" not in shipment:
        return None
    raw = shipment.get("construction_workers")
    return copy.deepcopy(raw) if isinstance(raw, list) else None


def _normalized_ship_names(ship: Order) -> List[str]:
    """출고 줄 시공자 이름을 출고 설정 writer 의 정규화 그대로 돌려준다(없으면 빈 목록)."""
    patch = build_shipment_settings_patch({"construction_workers": _shipment_names(ship) or []})
    return list(patch.get("construction_workers") or [])


def _write_as_names(sd: dict, names: Optional[List[Any]]) -> None:
    """AS structured_data(이미 deepcopy 된 것)의 시공자 이름 배열을 바꾼다(제자리 변형).

    ``names`` 가 None 이면 키를 지우고, 목록이면 출고 설정 정본 :func:`apply_shipment_settings`
    로 기록한다(다른 shipment 키 보존).
    """
    if names is None:
        shipment = sd.get("shipment")
        if isinstance(shipment, dict):
            shipment.pop("construction_workers", None)
        return
    sd["shipment"] = apply_shipment_settings(sd, {"construction_workers": list(names)})["shipment"]


def _build_apply_snapshot(
    as_id: int, cycle_id: str, ship_date: str, prev_date: str, prev_time: str,
    prev_crew_ids: List[int], ship_crew_ids: List[int], prev_names: Optional[List[Any]],
    applied_names: Optional[List[str]], rec_transition_id: Optional[int], *,
    forced: bool, actor_user_id: int, now: datetime.datetime,
) -> Dict[str, Any]:
    """넣기 때 출고 Order 에 보존할 추천 snapshot(cancel 복원용 이전 값 포함)을 만든다."""
    return {
        "as_order_id": as_id, "as_cycle_id": cycle_id,
        "applied_visit_date": ship_date, "applied_visit_time": prev_time,
        "previous_visit_date": prev_date, "previous_visit_time": prev_time,
        "previous_crew_ids": list(prev_crew_ids), "applied_crew_ids": list(ship_crew_ids),
        "previous_names": prev_names, "applied_names": applied_names,
        "recommendation_transition_id": rec_transition_id,
        "forced": forced, "applied_by_user_id": actor_user_id, "applied_at": now.isoformat(),
    }


def _make_apply_mutator(
    ship_id: int, ship_date: str, applied_names: Optional[List[str]],
    system_log_text: Optional[str], actor_user_id: int, now: datetime.datetime,
) -> Callable[[dict], None]:
    """넣기가 같은 tx 안에서 AS structured_data 에 쓸 변형(기준 일정 링크 · 이름 · 타임라인 한 줄)."""

    def _apply_as_mutator(sd: dict) -> None:
        write_link(
            sd, ref_order_id=ship_id, ref_date=ship_date, source=SOURCE_SHIPMENT,
            user_id=actor_user_id, user_name="", now=now,
        )
        if applied_names:
            _write_as_names(sd, applied_names)
        if system_log_text:
            append_system_log(sd, text=system_log_text)

    return _apply_as_mutator


def _make_cancel_mutator(
    as_order: Order, rec: Dict[str, Any], owns_link: bool, system_log_text: Optional[str],
) -> Optional[Callable[[dict], None]]:
    """뗄 때 AS 문서에서 바꿀 것. 바꿀 것이 하나도 없으면 None 을 준다.

    기준 일정 링크는 이 출고 주문이 만든 것일 때만 지운다. 시공자 이름은 붙인 뒤 손대지 않았을
    때만 되돌리고, 이름을 적어 두지 않은 옛 기록이면 그대로 둔다.
    """
    applied = rec.get("applied_names")
    restore_names = bool(applied) and _shipment_names(as_order) == list(applied)
    previous = rec.get("previous_names")
    previous = list(previous) if isinstance(previous, list) else None

    def _cancel_as_mutator(sd: dict) -> None:
        if owns_link:
            clear_link(sd)
        if restore_names:
            _write_as_names(sd, previous)
        if system_log_text:
            append_system_log(sd, text=system_log_text)

    return _cancel_as_mutator if (owns_link or restore_names or system_log_text) else None
