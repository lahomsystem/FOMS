"""생산 보류를 걸고 푼다. 저장(commit)은 부른 쪽이 한다."""

from __future__ import annotations

import copy
from typing import Any

from sqlalchemy.orm.attributes import flag_modified

from foms.areas.production_base.service import floor_alarm
from foms.areas.production_base.service.order_write_helpers import (
    append_hold_history,
    hold_active,
    hold_block_response,
    release_hold_in_sd,
    request_hash,
    scope_hash,
)
from foms.areas.production_steps.queries.orders import audit_production
from foms.core.order_doc import read_doc
from foms.services.order_hold.access import enabled as asks_before_moving
from foms.services.orders.order_transition_service import transition_order
from models import Order


def apply_production_hold_gate(
    sd: dict[str, Any],
    *,
    release_hold: bool,
    via: str,
    order: Order,
    user_id: int | None,
    released_by: str | None,
    db: Any,
    actor: Any = None,
) -> tuple[tuple[Any, int] | None, bool]:
    """수정 제작 전에 보류를 살펴 (막는 답이나 None, 주문 진행 쪽 보류를 풀었는지)를 준다.

    보류 중인데 ``release_hold`` 가 아니면 409 답으로 막고, 맞으면 ``sd`` 안에서 보류를 푼다. 주문 진행 쪽 보류를 풀었으면
    부르는 쪽이 ``sd`` 를 주문에 넣은 뒤 ``order.status`` 를 다시 계산해야 한다.
    주문 보류 기능이 켜져 있으면 아무것도 하지 않는다. 다시 만들 것까지 고른 뒤에 묻는다.
    """
    blocked = hold_block_response(sd, release_hold)
    if blocked is not None:
        return blocked, False
    if not hold_active(sd)[0] or asks_before_moving():
        return None, False
    hold_axis_released = release_hold_in_sd(sd, db, order, user_id, via, released_by)
    floor_alarm.note(db, "hold_released", order.id, actor)
    return None, hold_axis_released


def change_hold(db: Any, order_id: int, user_id: Any, active: bool, reason: str,
                payload: dict[str, Any], idempotency_key: str | None) -> Any:
    """보류를 걸거나 푸는 전이를 실행한다. 주 단계는 그대로다.

    Raises:
        TransitionError: 이미 그 상태이거나 전이할 수 없다.
        RevisionError: 다른 사람이 먼저 바꿨거나 같은 키로 다른 내용을 보냈다.
    """
    command_id = "HOLD_ORDER" if active else "RELEASE_HOLD"
    return transition_order(
        db, command_id=command_id, order_id=order_id,
        actor_user_id=user_id,
        expected_from="NONE" if active else "HELD",
        target_value="HELD" if active else "NONE",
        scope_hash=scope_hash(command_id, order_id),
        request_hash=request_hash(payload),
        idempotency_key=idempotency_key,
        reason=reason if active else None,
    )


def record_hold(db: Any, order: Order, user: Any, active: bool, reason: str, replayed: bool,
                written: dict[str, Any] | None) -> dict[str, Any]:
    """전이 뒤에 생산 배지 · 현장 알람 · 감사를 남기고 답에 실을 보류 값을 준다.

    같은 키로 다시 온 요청(``replayed``)이면 배지와 알람은 건너뛰고 지금 저장된 값을 읽는다. ``written`` 은 새 보류 규칙이
    배지까지 이미 적었을 때의 값이다.
    """
    if replayed:
        hold = hold_active(read_doc(order.structured_data))[1] or {
            "active": active, "reason": reason if active else "", "at": None, "by_name": None,
        }
    else:
        hold = written or _mirror_workflow_hold_to_production(order, active, reason, user)
        floor_alarm.note(db, "hold" if active else "hold_released", order.id, user, reason=reason)
    audit_production(
        order,
        "PRODUCTION_HOLD_SET" if active else "PRODUCTION_HOLD_RELEASED",
        user.id if user else None, note=reason or None, extra={"active": active, "reason": reason or None},
    )
    return hold


def _mirror_workflow_hold_to_production(order: Order, active: bool, reason: str, user: Any) -> dict[str, Any]:
    """주문 진행 쪽 보류(``workflow.hold``)를 생산 화면이 읽는 ``production.hold`` 에 옮겨 적고 그 값을 준다.

    제작 시작 · 완료를 막는 문과 생산 배지가 ``production.hold`` 를 읽으므로 전이와 같은 트랜잭션에서 맞춘다.
    """
    sd = copy.deepcopy(read_doc(order.structured_data))
    workflow = sd.get("workflow") if isinstance(sd.get("workflow"), dict) else {}
    wf_hold = workflow.get("hold") if isinstance(workflow.get("hold"), dict) else {}
    production = sd.get("production")
    if not isinstance(production, dict):
        production = {}
        sd["production"] = production
    hold = {
        "active": active,
        "reason": reason if active else "",
        "at": wf_hold.get("held_at") if active else None,
        "by_name": (user.name if user else None) if active else None,
    }
    if not active:
        append_hold_history(production, user.name if user else None)
    production["hold"] = hold
    order.structured_data = sd
    flag_modified(order, "structured_data")
    return hold
