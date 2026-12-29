"""제작 시작 · 시작 취소 · 완료 취소에 딸려 주문 문서와 기록에 남기는 것. 저장(commit)은 부른 쪽이 한다."""

from __future__ import annotations

import copy
from typing import Any

from sqlalchemy.orm.attributes import flag_modified

from foms.areas.production_base.service import floor_alarm
from foms.areas.production_base.service.complete_order import reopen_after_uncomplete
from foms.areas.production_base.service.date_complete import clear_dates_for_keys
from foms.areas.production_base.service.factory_marks import (
    clear_date_done,
    clear_factory_marks,
)
from foms.areas.production_base.service.order_write_helpers import (
    hold_active,
    merge_event_payload,
    release_hold_in_sd,
)
from foms.areas.production_base.service.start_run import (
    START_NOTE,
    append_stage_history,
    cancelled_event_values,
    start_run_in_sd,
)
from foms.areas.production_base.service.uncomplete_pick import apply_uncomplete_pick
from foms.areas.production_steps.queries.orders import (
    audit_production,
    reopen_last_production_run,
)
from foms.core.order_doc import read_doc
from foms.services.erp_sync_columns import sync_erp_flat_columns
from foms.services.order_hold.access import enabled as hold_stays
from foms.services.orders.drawing_factory import has_second_factory
from foms.services.orders.hold_axis_release import reproject_legacy_status
from models import Order, OrderEvent


def apply_start_side_effects(db: Any, order: Order, user: Any, user_id: Any,
                              release_hold: bool, hold_was_active: bool) -> None:
    """제작 시작 전이 뒤에 같은 트랜잭션에서 보류를 풀고 단계 기록 · 제작 회차 · 감사를 남긴다."""
    sd = copy.deepcopy(read_doc(order.structured_data))
    hold_axis_released = False
    if hold_was_active and not hold_active(sd)[0]:  # 넘기기 전에 물어 이미 풀었다. 현장에 알리기만 한다
        floor_alarm.note(db, "hold_released", order.id, user)
    elif release_hold and hold_was_active:
        hold_axis_released = release_hold_in_sd(sd, db, order, user_id, "release_on_start",
                                                 user.name if user else None)
        floor_alarm.note(db, "hold_released", order.id, user)
    start_run_in_sd(db, order, sd, user, note=START_NOTE)
    if hold_axis_released:
        reproject_legacy_status(order)  # 주문 진행 쪽 보류를 풀었으니 주문 상태를 다시 계산한다
    audit_production(order, "PRODUCTION_STARTED", user_id,
                      extra={"hold_released": hold_was_active and not hold_active(sd)[0]})


def apply_cancel_side_effects(db: Any, order: Order, user: Any, user_id: Any,
                               reason: str, run_id: Any) -> None:
    """제작 시작 취소에 딸린 정리와 기록을 같은 트랜잭션에서 남긴다. 단계는 생산 그대로다.

    수정 제작 표시와 걸린 보류를 풀고(주문 보류를 켜면 보류는 그대로 두고), 풀었는지는 ``PRODUCTION_CANCELLED`` 사건에 적는다. 전이 엔진을 거치지 않아
    단계 알림은 나가지 않는다. ``run_id`` 는 이번에 닫은 제작 회차이고, 없었으면 None 이다.
    """
    sd = copy.deepcopy(read_doc(order.structured_data))
    note = "제작 취소 (제작대기 복귀)"
    if reason:
        note += f" — {reason}"
    append_stage_history(sd, "PRODUCTION", note, user)

    production = sd.get("production")
    rework_cleared = False
    hold_released = hold_axis_released = False
    if isinstance(production, dict):
        rework = production.get("rework")
        if isinstance(rework, dict):
            rework_cleared = bool(rework.get("active"))
            rework["active"] = False
        # 주문 보류를 켜면 되돌려도 보류는 남는다. 사람이 풀어야 풀린다.
        if hold_active(sd)[0] and not hold_stays():  # 보류 해제 사건은 따로 남기지 않는다. 아래 취소 사건에 적는다.
            hold_axis_released = release_hold_in_sd(sd, db, order, user_id, None, user.name if user else None)
            hold_released = True
            floor_alarm.note(db, "hold_released", order.id, user)
    clear_factory_marks(sd)
    clear_date_done(sd)

    order.structured_data = sd
    flag_modified(order, "structured_data")
    if hold_axis_released:
        reproject_legacy_status(order)  # 주문 진행 쪽 보류를 풀었으니 주문 상태를 다시 계산한다
    sync_erp_flat_columns(order, sd)
    db.add(OrderEvent(**cancelled_event_values(
        order.id, user_id, run_id=run_id, reason=reason, rework_cleared=rework_cleared, hold_released=hold_released)))
    audit_production(order, "PRODUCTION_START_CANCELED", user_id,
                      extra={"reason": reason or None, "rework_cleared": rework_cleared,
                             "hold_released": hold_released})


def apply_uncomplete_side_effects(db: Any, order: Order, user: Any, user_id: Any,
                                   event_id: Any, requested_factories: Any = None, pick: Any = None) -> None:
    """완료 취소 전이 뒤에 같은 트랜잭션에서 도면 · 공장 · 날짜의 완료 표시를 되돌리고 회차를 다시 연다.

    ``pick`` 이 있으면 고른 도면과 그 도면이 걸린 공장 · 날짜만 되돌린다. 없으면 모두 되돌리며, 공장이 둘인 주문은
    ``requested_factories`` 와 누른 사람으로 되돌릴 공장을 정한다. 수정 제작을 마친 주문이었으면 수정 제작 중으로 돌린다.
    """
    sd = copy.deepcopy(read_doc(order.structured_data))
    append_stage_history(sd, "PRODUCTION", f"완료 취소 (도면 {', '.join(map(str, pick.numbers))}번 · 제작 중 복귀)"
                          if pick is not None else "완료 취소 (제작중 복귀)", user)
    if pick is not None:
        if not isinstance(sd.get("production"), dict):
            sd["production"] = {}
        apply_uncomplete_pick(db, order, sd, pick, user)
        reopened = list(pick.factories) if has_second_factory(sd) else []
    else:
        reopened = reopen_after_uncomplete(user, sd, requested_factories)
    dates_reopened = clear_dates_for_keys(sd, pick.keys if pick is not None else None)

    production = sd.get("production") if isinstance(sd.get("production"), dict) else None
    rework = production.get("rework") if isinstance(production, dict) else None
    rework_restored = False
    if isinstance(rework, dict) and rework.get("completed_at") and not rework.get("active"):
        rework["active"] = True
        rework.pop("completed_at", None)
        rework_restored = True

    order.structured_data = sd
    flag_modified(order, "structured_data")
    sync_erp_flat_columns(order, sd)
    merge_event_payload(db, event_id, {
        "domain": "PRODUCTION_DOMAIN", "action": "PRODUCTION_COMPLETE_REVERTED",
        "rework_restored": rework_restored, **({"factories_reopened": reopened} if reopened else {}),
        **({"keys": list(pick.keys), "numbers": list(pick.numbers)} if pick is not None else {}),
        **({"dates_reopened": dates_reopened} if dates_reopened else {}),
    })
    reopen_last_production_run(db, order.id, sd)
    audit_production(order, "PRODUCTION_COMPLETE_CANCELED", user_id,
                      extra={"rework_restored": rework_restored})
