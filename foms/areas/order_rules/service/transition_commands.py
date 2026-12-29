"""단계 · 출고 · 보류를 바꾸는 명령의 이름과, 명령마다 바꾸는 값."""

from __future__ import annotations

import datetime
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple

from foms.areas.order_rules.service.stage_moves import MAIN_PIPELINE_CODES
from foms.areas.order_rules.service.state_axes import (
    AXIS_AS,
    AXIS_CONSTRUCTION,
    AXIS_DELETE,
    AXIS_HOLD,
    AXIS_LOGISTICS,
    AXIS_MAIN,
    LOGISTICS_VALUES,
    OrderStateAxes,
)
from foms.services.order_hold.scope import status_text
from models import Order

# 오류는 본체가 하나여야 옛 코드의 except 로도 잡힌다. 그래서 옛 모듈의 클래스를 불러 쓴다.
from foms.services.orders.order_transition_service import (
    DrawingGateBlockedError as DrawingGateBlockedError,
    InvalidTransitionError as InvalidTransitionError,
    ItemsConstructionOpenError as ItemsConstructionOpenError,
    StageConflictError as StageConflictError,
    TransitionError as TransitionError,
    UnknownTransitionCommandError,
)

# 단계를 옮긴 뒤 뒤따라 할 일(알림 · 캐시 · 주소 찾기)은 주문 이벤트에서 나온 것으로 적는다.
SIDEFX_SOURCE_DOMAIN = "ORDER_EVENT"


# --------------------------------------------------------------------------- #
# 명령마다 제 값만 쓰고 다른 값은 건드리지 않는다.
# --------------------------------------------------------------------------- #
def _apply_main(
    sd: Dict[str, Any], order: Order, value: str, *,
    actor_user_id: int, now: datetime.datetime, reason: Optional[str],
) -> None:
    """main stage: ``workflow.stage`` + indexed mirror ``erp_stage_code`` 를 함께 쓴다."""
    workflow = sd.setdefault("workflow", {})
    workflow["stage"] = value
    workflow["stage_updated_at"] = now.isoformat()
    order.erp_stage_code = value
    order.erp_stage_updated_at = now
    # 두 flat 컬럼 모두 workflow.stage_updated_at 사본이다(sync_erp_flat_columns 와 같은 정의).
    # 한쪽만 쓰면 매일 드리프트 감사가 SAFE 로 센다.
    order.erp_drawing_updated_at = now


def _apply_logistics(
    sd: Dict[str, Any], order: Order, value: str, *,
    actor_user_id: int, now: datetime.datetime, reason: Optional[str],
) -> None:
    """출고 상태(``shipment.logistics_status``)만 쓴다. 단계는 그대로다."""
    sd.setdefault("shipment", {})["logistics_status"] = value


def apply_hold(
    sd: Dict[str, Any], order: Order, value: str, *,
    actor_user_id: int, now: datetime.datetime, reason: Optional[str],
) -> None:
    """보류(``workflow.hold``)만 쓴다. 단계는 그대로다."""
    workflow = sd.setdefault("workflow", {})
    if value == "HELD":
        workflow["hold"] = {
            "active": True,
            "held_at": now.isoformat(),
            "held_by": actor_user_id,
            "reason": reason,
        }
    else:
        order.status = status_text(order)  # 보류하며 ON_HOLD 로 덮은 글을 되살려야 AS · 물류 상태를 다시 읽을 수 있다
        workflow["hold"] = {"active": False, "released_at": now.isoformat()}


# 바꾸는 값마다 쓰는 함수. AS · 시공 · 삭제는 저마다 따로 다루므로 여기에 없다. 그 명령을 여기에 더할 때 함께 더한다.
AXIS_WRITERS: Dict[str, Callable[..., None]] = {
    AXIS_MAIN: _apply_main,
    AXIS_LOGISTICS: _apply_logistics,
    AXIS_HOLD: apply_hold,
}


# --------------------------------------------------------------------------- #
# command registry (데이터 주도: command_id → axis 전이 + side-effect kind)
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class TransitionCommand:
    """명령 하나의 정의.

    :ivar command_id: 명령 이름(예: ``REQUEST_MEASUREMENT``).
    :ivar policy_id: 권한 정책 이름. 같은 요청이 두 번 왔는지 볼 때도 쓴다.
    :ivar axis: 이 명령이 바꾸는 값(``AXIS_MAIN`` 등).
    :ivar from_values: 이 값일 때만 바꿀 수 있다.
    :ivar to_values: 이 값으로만 바꿀 수 있다.
    :ivar event_type: 남길 ``OrderEvent.event_type``.
    :ivar effect_type: 뒤따라 할 일의 ``effect_type``.
    :ivar extra_families: 더 비울 캐시 이름.
    """

    command_id: str
    policy_id: str
    axis: str
    from_values: Tuple[str, ...]
    to_values: Tuple[str, ...]
    event_type: str
    effect_type: str
    extra_families: Tuple[str, ...] = field(default_factory=tuple)


def _cmd(**kw: Any) -> TransitionCommand:
    return TransitionCommand(**kw)


# 단계 · 출고 · 보류를 바꾸는 명령들.
# 시공 되돌리기 · 재작업 · 생산 · 도면 확정 명령은 그 일을 맡은 구역이 여기에 더한다.
COMMAND_REGISTRY: Dict[str, TransitionCommand] = {
    c.command_id: c
    for c in (
        _cmd(
            command_id="REQUEST_MEASUREMENT", policy_id="STATE_REQUEST_MEASUREMENT",
            axis=AXIS_MAIN, from_values=("RECEIVED",), to_values=("MEASURE",),
            event_type="MEASUREMENT_REQUESTED", effect_type="STAGE_NOTIFICATION",
        ),
        _cmd(
            command_id="COMPLETE_MEASUREMENT", policy_id="STATE_COMPLETE_MEASUREMENT",
            axis=AXIS_MAIN, from_values=("MEASURE",), to_values=("DRAWING",),
            event_type="MEASUREMENT_COMPLETED", effect_type="STAGE_NOTIFICATION",
        ),
        # CONFIRM quest 최종 승인(고객 컨펌 완료)이 곧 생산 단계 전이 — quest_transition_service
        # 의 _STAGE_ADVANCE 가 고른다. 이 command 가 없으면 CONFIRM 이
        # 막다른 골목이 된다.
        _cmd(
            command_id="CUSTOMER_CONFIRM", policy_id="STATE_CUSTOMER_CONFIRM",
            axis=AXIS_MAIN, from_values=("CONFIRM",), to_values=("PRODUCTION",),
            event_type="CUSTOMER_CONFIRMED", effect_type="STAGE_NOTIFICATION",
        ),
        _cmd(
            command_id="SET_LOGISTICS_STATUS", policy_id="STATE_SET_LOGISTICS_STATUS",
            axis=AXIS_LOGISTICS, from_values=LOGISTICS_VALUES, to_values=LOGISTICS_VALUES,
            event_type="LOGISTICS_STATUS_CHANGED", effect_type="LOGISTICS_NOTIFICATION",
        ),
        _cmd(
            command_id="HOLD_ORDER", policy_id="STATE_HOLD_ORDER",
            axis=AXIS_HOLD, from_values=("NONE",), to_values=("HELD",),
            event_type="ORDER_HELD", effect_type="HOLD_NOTIFICATION",
        ),
        _cmd(
            command_id="RELEASE_HOLD", policy_id="STATE_RELEASE_HOLD",
            axis=AXIS_HOLD, from_values=("HELD",), to_values=("NONE",),
            event_type="ORDER_HOLD_RELEASED", effect_type="HOLD_NOTIFICATION",
        ),
        _cmd(
            command_id="SET_MAIN_STAGE", policy_id="STATE_SET_MAIN_STAGE",
            axis=AXIS_MAIN, from_values=MAIN_PIPELINE_CODES, to_values=MAIN_PIPELINE_CODES,
            event_type="STAGE_CHANGED", effect_type="STAGE_NOTIFICATION",
        ),
        _cmd(
            command_id="CONSTRUCTION_COMPLETE", policy_id="STATE_CONSTRUCTION_COMPLETE",
            axis=AXIS_MAIN, from_values=("CONSTRUCTION",), to_values=("COMPLETED",),
            event_type="CONSTRUCTION_COMPLETED", effect_type="STAGE_NOTIFICATION",
        ),
        _cmd(
            command_id="CS_COMPLETE", policy_id="STATE_CS_COMPLETE",
            axis=AXIS_MAIN, from_values=("CS",), to_values=("COMPLETED",),
            event_type="CS_COMPLETED", effect_type="STAGE_NOTIFICATION",
        ),
        # 끝난 주문에서도 떠날 수 있게 둔 것은 같은 요청이 다시 왔을 때 영수증을 확인하려는 것이다.
        # 처음 하는 완료는 업무 문지기가 먼저 막는다.
        _cmd(
            command_id="REGIONAL_COMPLETE", policy_id="STATE_REGIONAL_COMPLETE",
            axis=AXIS_MAIN, from_values=MAIN_PIPELINE_CODES, to_values=("COMPLETED",),
            event_type="REGIONAL_ORDER_COMPLETED", effect_type="STAGE_NOTIFICATION",
        ),
    )
}


def get_command(command_id: str) -> TransitionCommand:
    """이름으로 명령을 찾는다. 없으면 조용히 넘어가지 않고 오류를 낸다.

    :param command_id: 명령 이름.
    :return: :class:`TransitionCommand`.
    :raises UnknownTransitionCommandError: 모르는 이름일 때.
    """
    command = COMMAND_REGISTRY.get(command_id)
    if command is None:
        raise UnknownTransitionCommandError(
            f"transition command {command_id!r} is not registered; "
            f"known={sorted(COMMAND_REGISTRY)}."
        )
    return command


_AXIS_ATTR: Dict[str, str] = {
    AXIS_MAIN: "main",
    AXIS_LOGISTICS: "logistics",
    AXIS_HOLD: "hold",
    AXIS_AS: "as_status",
    AXIS_DELETE: "deleted",
    AXIS_CONSTRUCTION: "construction",
}


def axis_value(axes: OrderStateAxes, axis: str) -> Optional[str]:
    """읽어 둔 주문 상태에서 이 명령이 바꾸는 값의 지금 값을 꺼낸다."""
    return getattr(axes, _AXIS_ATTR[axis])


def changed_families(order_id: int, axis: str, before: Optional[str],
                      after: str, extras: Tuple[str, ...]) -> List[str]:
    """비울 캐시 이름. ``ORDER_DETAIL`` · ``ORDERS_INDEX`` 와 앞뒤 ``STAGE``, 더 비울 이름을 모은다.

    단계를 옮길 때만 ``STAGE`` 를 넣는다. 출고 · 보류는 단계를 바꾸지 않는다.
    """
    families = [f"ORDER_DETAIL:{order_id}", "ORDERS_INDEX"]
    if axis == AXIS_MAIN:
        if before:
            families.append(f"STAGE:{before}")
        families.append(f"STAGE:{after}")
    families.extend(extras)
    return families
