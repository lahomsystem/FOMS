"""추천한 AS 를 출고 일정에 붙이고 뗀다."""

from __future__ import annotations

import copy
import datetime
import hashlib
import uuid
from typing import Any, Callable, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.ship_assign.service.crew_assignments import (
    active_worker_ids,
    replace_workers,
)
from foms.areas.ship_recommend.service.as_link_parts import (
    _build_apply_snapshot,
    _make_apply_mutator,
    _make_cancel_mutator,
    _normalized_ship_names,
    _shipment_names,
)
from foms.services.datetime_kst import now_utc_naive
from foms.services.order_date_sync import _normalize_date_str
from foms.services.orders.as_cycle_service import (
    AS_COMPLETED,
    current_cycle,
    project_current_as_cycle,
    schedule_as_cycle,
    unschedule_as_cycle,
)
from foms.services.orders.as_schedule_link import (
    SOURCE_SHIPMENT,
    read_as_visit_date,
    read_link,
)
from foms.services.orders.order_field_change_writer import record_field_changes
from foms.services.orders.revision import execute_order_mutation
from foms.services.orders.structured_diff import diff_structured
from models import InstallationWorker, Order, OrderEvent

_AS_ROW_STATUSES = ("AS", "AS_RECEIVED", "AS_COMPLETED")

#: 넣기 · 취소가 변경 원장에 남기는 유일한 경로(D35-b). 같은 AS 쓰기 안의 schedule_link 등
#: 다른 sd 변화는 원장 대상이 아니다 — 이름판 저장(``/api/erp/shipment/update``)과 같은 경로다.
_AS_NAMES_LEDGER_PATH = "shipment.construction_workers"


class ASRecommendationError(RuntimeError):
    """AS 추천 orchestration 계약 위반. ``status_code`` 로 HTTP 매핑(404/409)."""

    def __init__(self, message: str, status_code: int = 409, code: str = "AS_RECOMMENDATION_ERROR"):
        super().__init__(message)
        self.status_code = status_code
        self.error_code = code


def _hash(text: str) -> str:
    """REV-00 scope/request hash 용 sha256 hex."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _lock_pair(session: Session, ship_id: int, as_id: int) -> Tuple[Order, Order]:
    """출고·AS Order 를 **ID 순** ``FOR UPDATE`` 로 잠가 돌려준다(교착 방지·둘 다 필수)."""
    if int(ship_id) == int(as_id):
        raise ASRecommendationError("출고건과 AS건이 동일합니다.", 400, "SAME_ORDER")
    ids = sorted({int(ship_id), int(as_id)})
    rows = (
        session.query(Order).filter(Order.id.in_(ids))
        .order_by(Order.id.asc()).with_for_update().all()
    )
    by_id = {o.id: o for o in rows}
    ship, as_order = by_id.get(int(ship_id)), by_id.get(int(as_id))
    if ship is None or as_order is None:
        raise ASRecommendationError("주문을 찾을 수 없습니다.", 404, "ORDER_NOT_FOUND")
    return ship, as_order


def _check_version(order: Order, expected: Optional[int]) -> None:
    """If-Match(mutation_version) 검사. 지정됐고 불일치면 409(blind overwrite 방지)."""
    if expected is None:
        return
    if int(getattr(order, "mutation_version", 0) or 0) != int(expected):
        raise ASRecommendationError(
            "다른 사용자가 먼저 수정했습니다. 새로고침 후 다시 시도하세요.",
            409, "REVISION_CONFLICT",
        )


def _validate_shipment_target(ship: Order) -> None:
    """기준 출고건이 유효한지 검사(삭제/AS 상태가 아님)."""
    if ship.status == "DELETED" or ship.deleted_at is not None:
        raise ASRecommendationError("기준 출고건이 유효하지 않습니다.", 409, "INVALID_SHIPMENT")
    if ship.status in _AS_ROW_STATUSES:
        raise ASRecommendationError("기준 출고건이 유효하지 않습니다.", 409, "INVALID_SHIPMENT")


def _ship_construction_date(order: Order) -> str:
    """출고건의 시공일(``schedule.construction.date`` 우선, 없으면 ``scheduled_date``)."""
    sd = getattr(order, "structured_data", None) or {}
    if isinstance(sd, dict):
        d = str(((sd.get("schedule") or {}).get("construction") or {}).get("date") or "").strip()
        if d:
            return d
    sched = getattr(order, "scheduled_date", None)
    return str(sched) if sched else ""


def _require_ship_date(ship: Order) -> str:
    """출고 시공일을 ``YYYY-MM-DD`` 로 정규화해 돌려준다(없으면 409)."""
    raw = _ship_construction_date(ship)
    norm = str(_normalize_date_str(raw) or "").strip() if raw else ""
    if not norm:
        raise ASRecommendationError("기준 출고건의 시공일을 찾을 수 없습니다.", 409, "NO_SHIP_DATE")
    return norm


def _norm_day(value: Any) -> str:
    """방문일 견줌용 ``YYYY-MM-DD`` 정규화(빈 값은 빈 문자열)."""
    raw = str(value or "").strip()
    return str(_normalize_date_str(raw) or raw).strip() if raw else ""


def _screen_visit_date(as_order: Order, proj: Dict[str, Any]) -> str:
    """매칭 전 방문일 = 화면이 보는 값(schedule.as_visit.date).

    AS 표 날짜 칸 저장은 회차 값을 안 건드려 회차 값이 옛 날짜로 남을 수 있다. 그래서 되돌릴
    날짜와 충돌 판정은 화면 값을 따른다. as_visit 칸 자체가 없을 때만 회차 값을 쓴다.
    """
    sd = as_order.structured_data if isinstance(as_order.structured_data, dict) else {}
    av = (sd.get("schedule") or {}).get("as_visit") if isinstance(sd.get("schedule"), dict) else None
    if not isinstance(av, dict):
        return _norm_day(proj["visit_date"])
    return _norm_day(read_as_visit_date(sd))


def _require_open_cycle(as_order: Order, cycle_id: Optional[str]) -> Dict[str, Any]:
    """AS 현재 cycle projection 을 돌려주되 완료/부재/cycle 불일치면 409."""
    proj = project_current_as_cycle(as_order)
    if proj is None:
        raise ASRecommendationError("AS 접수 cycle이 없습니다.", 409, "NO_AS_CYCLE")
    if proj["status"] == AS_COMPLETED:
        raise ASRecommendationError("완료된 AS 건은 처리할 수 없습니다.", 409, "AS_COMPLETED")
    if cycle_id is not None and str(cycle_id) != str(proj["cycle_id"]):
        raise ASRecommendationError("현재 AS cycle과 일치하지 않습니다.", 409, "AS_CYCLE_MISMATCH")
    return proj


def _resolve_worker_names(session: Session, worker_ids: List[int]) -> List[str]:
    """worker_id 목록을 활성·비활성 무관 display_name 으로 해석(표시용)."""
    if not worker_ids:
        return []
    rows = session.query(InstallationWorker).filter(InstallationWorker.id.in_(worker_ids)).all()
    name_by_id = {w.id: w.display_name for w in rows}
    return [name_by_id[i] for i in worker_ids if i in name_by_id]


def _read_snapshots(ship: Order) -> List[Dict[str, Any]]:
    """출고 Order 의 추천 snapshot 목록(``sd.shipment.recommendations``)."""
    sd = getattr(ship, "structured_data", None) or {}
    if not isinstance(sd, dict):
        return []
    recs = (sd.get("shipment") or {}).get("recommendations")
    return [r for r in recs if isinstance(r, dict)] if isinstance(recs, list) else []


def _last_transition_seq(as_order: Order) -> Optional[int]:
    """AS 현재 cycle 의 마지막 transition seq(방금 append 한 SCHEDULE 식별자)."""

    sd = getattr(as_order, "structured_data", None) or {}
    cyc = current_cycle(sd) if isinstance(sd, dict) else None
    trs = (cyc or {}).get("transitions") or []
    return trs[-1]["seq"] if trs else None


def _replace_snapshot(ship: Order, as_id: int, snapshot: Optional[Dict[str, Any]]) -> None:
    """출고 주문에 적힌 이 AS 의 연결 기록을 새것으로 바꾼다. ``None`` 이면 지우기만 한다."""
    sd = copy.deepcopy(ship.structured_data or {})
    shipment = sd.setdefault("shipment", {})
    if not isinstance(shipment, dict):
        shipment = {}
        sd["shipment"] = shipment
    kept = [r for r in (shipment.get("recommendations") or [])
            if isinstance(r, dict) and int(r.get("as_order_id") or 0) != int(as_id)]
    shipment["recommendations"] = kept if snapshot is None else [*kept, snapshot]
    ship.structured_data = sd
    flag_modified(ship, "structured_data")


def _change_as_order(
    session: Session, as_order: Order, mutator: Callable[[dict], Any],
    *, actor_user_id: int, change_set_id: Optional[str],
) -> int:
    """AS 주문 문서를 바꾸고, 시공자 이름이 달라졌으면 변경 원장에 남긴다. 남긴 줄 수를 준다."""
    old_sd = as_order.structured_data or {}
    sd = copy.deepcopy(old_sd)
    mutator(sd)
    rows = 0
    if change_set_id:
        name_changes = [c for c in diff_structured(old_sd, sd, max_changes=-1).changes
                        if c.get("path") == _AS_NAMES_LEDGER_PATH]
        rows = record_field_changes(
            session, name_changes, order_id=int(as_order.id),
            actor_user_id=actor_user_id, change_set_id=change_set_id,
        )
    as_order.structured_data = sd
    flag_modified(as_order, "structured_data")
    return rows


def _write_ship_recommendations(
    session: Session, ship_id: int, as_id: int, snapshot: Optional[Dict[str, Any]],
    *, actor_user_id: int, event_type: str, payload: Dict[str, Any],
    now: datetime.datetime, as_sd_mutator: Optional[Callable[[dict], Any]] = None,
    change_set_id: Optional[str] = None,
) -> int:
    """출고 주문의 연결 기록을 고친다(버전 · 영수증 · 이벤트까지 한 번의 저장).

    ``snapshot`` 이 있으면 이 AS 의 기록을 바꿔 적고 ``None`` 이면 지운다. ``as_sd_mutator`` 가 있으면
    같은 저장 안에서 AS 주문도 고치고, 없으면 AS 주문은 잠그지도 건드리지도 않는다. 변경 원장도
    이 저장 안에서 쓴다. 바깥에서 쓰면 저장이 취소된 뒤 원장 줄만 남는다.

    Returns:
        AS 주문에 남긴 변경 원장 줄 수.
    """
    captured: Dict[str, int] = {"rows": 0}

    def _mutate(sess: Session, orders: List[Order]) -> Dict[int, List[str]]:
        by_id = {o.id: o for o in orders}
        _replace_snapshot(by_id[ship_id], as_id, snapshot)
        families = {ship_id: [f"ORDER_DETAIL:{ship_id}", "ORDERS_INDEX"]}
        if as_sd_mutator is not None:
            captured["rows"] = _change_as_order(
                sess, by_id[as_id], as_sd_mutator, actor_user_id=actor_user_id, change_set_id=change_set_id)
            families[as_id] = [f"ORDER_DETAIL:{as_id}"]
        sess.add(OrderEvent(
            order_id=ship_id, event_type=event_type, payload=payload,
            created_by_user_id=actor_user_id, created_at=now,
        ))
        return families

    order_ids = [ship_id, as_id] if as_sd_mutator is not None else [ship_id]
    execute_order_mutation(
        session, actor_user_id=actor_user_id, policy_id="SHIPMENT_AS_RECOMMENDATION",
        order_ids=order_ids, scope_hash=_hash(f"asrec:{ship_id}:{as_id}"),
        request_hash=_hash(f"asrec:{event_type}:{now.isoformat()}"),
        mutation=_mutate, now=now,
    )
    return captured["rows"]


def _safe_int(value: Any) -> Optional[int]:
    """느슨한 int 변환(실패 시 None) — 링크 ``ref_order_id`` 비교 전용."""
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _schedule_visit(
    session: Session, ship: Order, as_order: Order, cycle_id: str, *,
    visit_date: str, visit_time: str, tag: str, actor_user_id: int, now: datetime.datetime,
) -> None:
    """AS 방문일을 적는다. ``tag`` 는 같은 일을 두 번 저장하지 않게 가르는 열쇠에 들어간다."""
    schedule_as_cycle(
        session, order_id=as_order.id, visit_date=visit_date, visit_time=(visit_time or None),
        cycle_id=cycle_id, actor_user_id=actor_user_id,
        scope_hash=_hash(f"asrec:{tag}:{ship.id}:{as_order.id}"),
        request_hash=_hash(f"asrec:{tag}:{visit_date}:{cycle_id}"), now=now,
    )


def _copy_ship_to_as(
    session: Session, ship: Order, as_order: Order, proj: Dict[str, Any], *, ship_date: str,
    ship_crew_ids: List[int], force: bool, actor_user_id: int, now: datetime.datetime,
) -> Dict[str, Any]:
    """출고 시공일과 작업자를 AS 에 적고, 뗄 때 되돌릴 값을 담은 연결 기록을 준다."""
    prev_date = _screen_visit_date(as_order, proj)
    prev_time = str(proj["visit_time"] or "")
    overwrites = bool(prev_date and prev_date != ship_date)
    if overwrites and not force:
        raise ASRecommendationError(
            "이미 다른 AS 방문일이 있습니다. 덮어쓰려면 force=true로 요청하세요.",
            409, "AS_VISIT_CONFLICT",
        )
    prev_crew_ids = active_worker_ids(session, as_order.id)
    ship_names = _normalized_ship_names(ship)
    prev_names = _shipment_names(as_order)
    _schedule_visit(
        session, ship, as_order, proj["cycle_id"], visit_date=ship_date, visit_time=prev_time,
        tag="sched", actor_user_id=actor_user_id, now=now,
    )
    transition_id = _last_transition_seq(as_order)
    replace_workers(
        session, order_id=as_order.id, worker_ids=ship_crew_ids,
        reason="AS 추천 적용", actor_user_id=actor_user_id, now=now,
    )
    return _build_apply_snapshot(
        as_order.id, proj["cycle_id"], ship_date, prev_date, prev_time,
        prev_crew_ids, ship_crew_ids, prev_names, ship_names or None, transition_id,
        forced=overwrites, actor_user_id=actor_user_id, now=now,
    )


def apply_as_recommendation(
    session: Session, *, shipment_order_id: int, as_order_id: int, actor_user_id: int,
    cycle_id: Optional[str] = None, shipment_version: Optional[int] = None,
    as_version: Optional[int] = None, force: bool = False,
    source_screen: Optional[str] = None, now: Optional[datetime.datetime] = None,
    change_set_id: Optional[str] = None, system_log_text: Optional[str] = None,
) -> Dict[str, Any]:
    """출고 시공일과 작업자를 AS 에 반영한다(한 tx, 커밋은 부른 쪽이 한다).

    출고 시공자 이름이 비어 있으면 AS 이름은 그대로 둔다. AS 에 다른 방문일이 이미 있으면
    ``force`` 일 때만 덮는다. ``change_set_id`` 는 변경 원장 묶음 번호고(없으면 새로 만든다),
    ``system_log_text`` 가 있으면 AS 이력에 한 줄 남긴다.
    """
    now = now or now_utc_naive()
    change_set_id = change_set_id or str(uuid.uuid4())
    ship, as_order = _lock_pair(session, shipment_order_id, as_order_id)
    _validate_shipment_target(ship)
    _check_version(ship, shipment_version)
    _check_version(as_order, as_version)
    ship_date = _require_ship_date(ship)
    ship_crew_ids = active_worker_ids(session, ship.id)
    snapshot = _copy_ship_to_as(
        session, ship, as_order, _require_open_cycle(as_order, cycle_id), ship_date=ship_date,
        ship_crew_ids=ship_crew_ids, force=force, actor_user_id=actor_user_id, now=now,
    )
    names = snapshot["applied_names"]
    change_count = _write_ship_recommendations(
        session, ship.id, as_order.id, snapshot, actor_user_id=actor_user_id,
        event_type="AS_RECOMMENDATION_APPLIED",
        payload={
            "domain": "SHIPMENT_DOMAIN", "action": "AS_RECOMMENDATION_APPLIED",
            "shipment_order_id": ship.id, "as_order_id": as_order.id,
            "applied_date": ship_date, "forced": snapshot["forced"],
            "change_method": "API", "source_screen": source_screen or "erp_shipment_dashboard",
        },
        now=now, change_set_id=change_set_id,
        as_sd_mutator=_make_apply_mutator(ship.id, ship_date, names, system_log_text, actor_user_id, now),
    )
    return {
        "as_order_id": as_order.id, "applied_date": ship_date,
        "applied_workers": list(names) if names else _resolve_worker_names(session, ship_crew_ids),
        "applied_worker_ids": list(ship_crew_ids), "as_visit_date": ship_date,
        # 새로 넣은 사람에게 알림을 보낼 때 쓴다. 출고 이름이 비면 새로 넣은 사람이 없다.
        "previous_names": list(snapshot["previous_names"] or []), "assigned_names": list(names or []),
        "recommendation_transition_id": snapshot["recommendation_transition_id"],
        "shipment_version": ship.mutation_version, "as_version": as_order.mutation_version,
        "change_set": change_set_id, "change_count": change_count,
    }


def _snapshot_to_cancel(ship: Order, as_order: Order, transition_id: Optional[int]) -> Dict[str, Any]:
    """뗄 연결 기록을 찾는다. 기록이 없거나 화면이 보던 것과 다르면 거절한다."""
    rec = next((r for r in _read_snapshots(ship)
                if int(r.get("as_order_id") or 0) == as_order.id), None)
    if rec is None:
        raise ASRecommendationError("추천으로 연결된 AS 일정이 아닙니다.", 409, "NO_RECOMMENDATION")
    if transition_id is not None and str(rec.get("recommendation_transition_id")) != str(transition_id):
        raise ASRecommendationError("추천 정보가 일치하지 않습니다.", 409, "RECOMMENDATION_MISMATCH")
    return rec


def _refuse_if_changed_by_hand(
    session: Session, as_order: Order, proj: Dict[str, Any], rec: Dict[str, Any]
) -> None:
    """붙인 뒤에 방문일이나 작업자를 손으로 바꿨으면 거절한다."""
    applied_day = _norm_day(str(rec.get("applied_visit_date") or ""))
    # AS 표의 날짜 칸은 회차 값을 바꾸지 않으므로 화면이 보는 방문일도 견준다.
    screen_date = read_as_visit_date(as_order.structured_data)
    if (_norm_day(proj["visit_date"]) != applied_day
            or (screen_date is not None and _norm_day(screen_date) != applied_day)):
        raise ASRecommendationError(
            "방문일이 수동으로 변경되어 취소할 수 없습니다.", 409, "MANUAL_VISIT_CHANGE")
    applied_crew = sorted(int(x) for x in (rec.get("applied_crew_ids") or []))
    if active_worker_ids(session, as_order.id) != applied_crew:
        raise ASRecommendationError(
            "담당 작업자가 수동으로 변경되어 취소할 수 없습니다.", 409, "MANUAL_CREW_CHANGE")


def _restore_visit_and_crew(
    session: Session, ship: Order, as_order: Order, cycle_id: str, rec: Dict[str, Any],
    *, actor_user_id: int, now: datetime.datetime,
) -> None:
    """AS 방문일과 작업자를 붙이기 전으로 되돌린다. 방문일이 없었으면 일정을 비운다."""
    prev_date = str(rec.get("previous_visit_date") or "")
    prev_crew = [int(x) for x in (rec.get("previous_crew_ids") or [])]
    if prev_date:
        _schedule_visit(
            session, ship, as_order, cycle_id, visit_date=prev_date,
            visit_time=str(rec.get("previous_visit_time") or ""),
            tag="restore", actor_user_id=actor_user_id, now=now,
        )
    else:
        unschedule_as_cycle(
            session, order_id=as_order.id, reason="AS 추천 취소", cycle_id=cycle_id,
            actor_user_id=actor_user_id, scope_hash=_hash(f"asrec:unsched:{ship.id}:{as_order.id}"),
            request_hash=_hash(f"asrec:unsched:{cycle_id}:{now.isoformat()}"), now=now,
        )
    replace_workers(
        session, order_id=as_order.id, worker_ids=prev_crew,
        reason="AS 추천 취소", actor_user_id=actor_user_id, now=now,
    )


def cancel_as_recommendation(
    session: Session, *, shipment_order_id: int, as_order_id: int, actor_user_id: int,
    cycle_id: Optional[str] = None, recommendation_transition_id: Optional[int] = None,
    shipment_version: Optional[int] = None, as_version: Optional[int] = None,
    now: Optional[datetime.datetime] = None, change_set_id: Optional[str] = None,
    system_log_text: Optional[str] = None,
) -> Dict[str, Any]:
    """추천으로 반영한 AS 방문일과 작업자를 붙이기 전으로 되돌린다(한 tx, 커밋은 부른 쪽이 한다).

    붙인 뒤에 방문일이나 작업자를 손으로 바꿨으면 거절한다. 시공자 이름만 바꿨으면 이름은 두고
    나머지를 되돌린다. ``change_set_id`` 와 ``system_log_text`` 는 붙일 때와 같다.
    """
    now = now or now_utc_naive()
    change_set_id = change_set_id or str(uuid.uuid4())
    ship, as_order = _lock_pair(session, shipment_order_id, as_order_id)
    _check_version(ship, shipment_version)
    _check_version(as_order, as_version)
    rec = _snapshot_to_cancel(ship, as_order, recommendation_transition_id)
    proj = _require_open_cycle(as_order, cycle_id)
    _refuse_if_changed_by_hand(session, as_order, proj, rec)
    _restore_visit_and_crew(
        session, ship, as_order, proj["cycle_id"], rec, actor_user_id=actor_user_id, now=now)

    restored_date = str(rec.get("previous_visit_date") or "")
    link = read_link(as_order.structured_data or {}) or {}
    owns_link = link.get("source") == SOURCE_SHIPMENT and _safe_int(link.get("ref_order_id")) == ship.id
    change_count = _write_ship_recommendations(
        session, ship.id, as_order.id, None, actor_user_id=actor_user_id,
        event_type="AS_RECOMMENDATION_CANCELLED",
        payload={
            "domain": "SHIPMENT_DOMAIN", "action": "AS_RECOMMENDATION_CANCELLED",
            "shipment_order_id": ship.id, "as_order_id": as_order.id,
            "restored_visit_date": restored_date, "change_method": "API",
            "source_screen": "erp_shipment_dashboard",
        },
        now=now, change_set_id=change_set_id,
        as_sd_mutator=_make_cancel_mutator(as_order, rec, owns_link, system_log_text),
    )
    return {
        "as_order_id": as_order.id, "cleared_visit_date": str(rec.get("applied_visit_date") or ""),
        "restored_visit_date": restored_date,
        "shipment_version": ship.mutation_version, "as_version": as_order.mutation_version,
        "change_set": change_set_id, "change_count": change_count,
    }


__all__ = ["ASRecommendationError", "apply_as_recommendation", "cancel_as_recommendation"]
