"""제작을 마친 주문의 수정 제작을 시작한다. 저장(commit)은 부른 쪽이 한다."""

from __future__ import annotations

import copy
from typing import Any

from sqlalchemy.orm.attributes import flag_modified

from foms.areas.production_base.service import floor_alarm
from foms.areas.production_base.service.date_complete import clear_dates_for_keys
from foms.areas.production_base.service.order_write_helpers import (
    hold_active,
    transition_error_response,
)
from foms.areas.production_base.service.rework_sheets import (
    ReworkPick,
    ReworkRefusal,
    apply_pick,
    read_pick,
)
from foms.areas.production_base.service.start_run import (
    append_stage_history,
    mint_current_production_run,
)
from foms.areas.production_steps.queries.orders import (
    audit_production,
    drawing_block_response,
)
from foms.areas.production_steps.service.hold import apply_production_hold_gate
from foms.areas.production_steps.service.order_request import (
    OrderRequest,
    Refused,
    wrong_stage,
)
from foms.areas.remake.service.remake_state import remake_block_body
from foms.core.clock import now_utc_naive
from foms.core.order_doc import RevisionError, read_doc
from foms.services.erp_sync_columns import sync_erp_flat_columns
from foms.services.order_hold.gate import pass_hold
from foms.services.order_hold.settle import stay_on_hold
from foms.services.orders.confirm_drawing_gate import revision_in_flight_block
from foms.services.orders.hold_axis_release import reproject_legacy_status
from foms.services.orders.state_axes import open_as_outranks_main_status_write
from models import OrderEvent

_STARTED = "PRODUCTION_REWORK_STARTED"


def start_rework(req: OrderRequest, *, release_hold: bool, reason: str) -> ReworkPick:
    """고른 도면이나 공정만 다시 만들도록 주문을 생산 단계로 되돌리고, 고른 것을 준다.

    Raises:
        Refused: 지금은 시작할 수 없거나 고른 것이 맞지 않다.
    """
    _check_before_rework(req)
    sd = read_doc(req.order.structured_data)
    req.check(drawing_block_response(req.db, req.order, sd, revision_in_flight_block), "DRAWING_STATUS")
    hold_block, hold_axis_released = apply_production_hold_gate(
        sd, release_hold=release_hold, via="release_on_rework", order=req.order, user_id=req.user_id,
        released_by=req.user_name, db=req.db, actor=req.user)
    req.check(hold_block, "HOLD_ACTIVE")
    try:
        pick = read_pick(req.user, sd, req.body)
    except ReworkRefusal as refusal:  # 바로 위에서 푼 보류도 함께 되돌린다
        raise Refused(refusal.body(), refusal.status, undo=True) from refusal

    stays_held = _pass_hold(req)
    sd = read_doc(req.order.structured_data)  # 보류를 풀었으면 문서가 새것이다
    _write_stage(sd, req.user, reason)
    count = _write_rework(sd, req.user_name, reason, pick)
    apply_pick(req.db, req.order, sd, pick, req.user, count=count)
    clear_dates_for_keys(sd, pick.keys if pick.entries else None)
    _store(req, sd, hold_axis_released)
    if stays_held:
        stay_on_hold(req.order)  # 상태 글을 바로 썼으니 전체 보류면 다시 보류로 둔다
    _record(req, reason, count, pick)
    return pick


def _check_before_rework(req: OrderRequest) -> None:
    """재시공이 열려 있거나 제작 완료 단계가 아니면 거절한다. 재시공은 관리자도 건너뛰지 못한다."""
    blocked = remake_block_body(req.order, "rework")
    if blocked is not None:
        raise Refused(blocked, 409)
    if req.order.erp_stage_code not in ("시공", "CONSTRUCTION"):
        req.check(wrong_stage("제작 완료일 때만 수정 제작을 시작할 수 있어요."), "INVALID_STAGE")


def _pass_hold(req: OrderRequest) -> bool:
    """보류한 주문이면 넘길지 묻고, 보류한 채 넘기면 True. 풀고 넘기면 현장에 알린다."""
    was_held = hold_active(read_doc(req.order.structured_data))[0]
    try:
        stays_held = pass_hold(req.db, req.order, "PRODUCTION", req.user_id)
    except RevisionError as exc:
        raise Refused(*transition_error_response(exc), undo=True) from exc
    if was_held and not hold_active(read_doc(req.order.structured_data))[0]:
        floor_alarm.note(req.db, "hold_released", req.order_id, req.user)
    return stays_held


def _write_stage(sd: dict[str, Any], user: Any, reason: str) -> None:
    """주문 문서의 단계를 생산으로 바꾸고 단계 기록을 한 줄 더한다."""
    workflow = sd["workflow"] = sd.get("workflow") or {}
    workflow["stage"] = "PRODUCTION"
    workflow["stage_updated_at"] = now_utc_naive().isoformat()
    append_stage_history(sd, "PRODUCTION", "수정 제작 시작" + (f" — {reason}" if reason else ""), user)


def _write_rework(sd: dict[str, Any], user_name: str | None, reason: str, pick: ReworkPick) -> int:
    """수정 제작 중 표시를 남기고 몇 번째 수정 제작인지 준다."""
    production = sd.get("production")
    if not isinstance(production, dict):
        production = sd["production"] = {}
    before = production.get("rework")
    count = ((before.get("count") if isinstance(before, dict) else 0) or 0) + 1
    production["rework"] = {
        "active": True, "reason": reason, "count": count, "at": now_utc_naive().isoformat(),
        "by_name": user_name, **pick.record(),
    }
    return count


def _store(req: OrderRequest, sd: dict[str, Any], hold_axis_released: bool) -> None:
    """고친 문서를 주문에 넣고 주문 상태와 제작 회차를 맞춘다."""
    order = req.order
    order.structured_data = copy.deepcopy(sd)
    flag_modified(order, "structured_data")
    if not open_as_outranks_main_status_write(order, "PRODUCTION"):  # 열린 AS 가 있으면 주문 상태의 AS 표시를 남긴다
        order.status = "PRODUCTION"
    if hold_axis_released:
        reproject_legacy_status(order)  # 주문 진행 쪽 보류를 풀었으니 주문 상태를 다시 계산한다
    sync_erp_flat_columns(order, sd)
    mint_current_production_run(req.db, req.order_id, sd)  # 열린 회차가 있어야 보드가 제작 중으로 본다


def _record(req: OrderRequest, reason: str, count: int, pick: ReworkPick) -> None:
    """이벤트 · 감사 · 관리자 강제 진행 기록을 남기고 현장 알람을 적어 둔다."""
    req.db.add(OrderEvent(
        order_id=req.order_id, event_type=_STARTED, created_by_user_id=req.user_id,
        payload={"reason": reason, "count": count, "domain": "PRODUCTION_DOMAIN", "action": _STARTED,
                 **pick.event_extra()}))
    audit_production(req.order, _STARTED, req.user_id, note=reason or None,
                      extra={"reason": reason or None, "count": count, **pick.record()})
    req.record_override(req.from_stage, "PRODUCTION")
    floor_alarm.note(req.db, "rework", req.order_id, req.user, **pick.alarm())
