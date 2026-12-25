"""단계를 옮기는 명령의 이름과 그 명령이 바꾸는 축."""

from __future__ import annotations

import datetime
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple

from foms.areas.order_rules.service.items_construction_gate import ItemsConstructionOpen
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
from models import Order

# 전이가 outbox 에 넣는 side-effect 는 Order command notification/cache/geocode 이므로
# source_domain 은 ORDER_EVENT 다(§2.3: "Order command notification/cache/geocode→ORDER_EVENT").
# 전이가 만든 OrderEvent row 를 source 로 참조해 one-of FK 매트릭스를 만족한다.
_SIDEFX_SOURCE_DOMAIN = "ORDER_EVENT"


# --------------------------------------------------------------------------- #
# 예외 (호출자는 status_code 로 HTTP 매핑; RevisionConflictError 는 helper 가 던진다)
# --------------------------------------------------------------------------- #
class TransitionError(RuntimeError):
    """전이 계약 위반의 베이스(호출자는 ``status_code`` 로 HTTP 매핑)."""

    status_code = 409
    error_code = "TRANSITION_ERROR"


class UnknownTransitionCommandError(TransitionError):
    """registry 에 없는 command_id. silent no-op 금지 — 명시적 거부(422)."""

    status_code = 422
    error_code = "UNKNOWN_TRANSITION_COMMAND"


class InvalidTransitionError(TransitionError):
    """command 이 이 from/to 를 허용하지 않음(비인접 전이·잘못된 target). 409."""

    status_code = 409
    error_code = "INVALID_TRANSITION"


class StageConflictError(TransitionError):
    """actual axis 값이 caller 의 expected-from 과 불일치. 409(상태 불변)."""

    status_code = 409
    error_code = "STAGE_CONFLICT"

    def __init__(self, axis: str, expected: Optional[str], actual: Optional[str]):
        super().__init__(
            f"{axis} expected-from {expected!r} but actual is {actual!r}."
        )
        self.axis = axis
        self.expected = expected
        self.actual = actual


class DrawingGateBlockedError(TransitionError):
    """고객컨펌→생산 전이 도면 방어선(2a-2) — 확정 전이면 DRAWING_STATUS, 최종 도면 덜 올림이면 FINAL_DRAWING_PENDING. 409."""
    status_code = 409
    def __init__(self, message: str, code: str = "DRAWING_STATUS"):
        super().__init__(message)
        self.error_code = code


class ItemsConstructionOpenError(ItemsConstructionOpen, TransitionError):
    """부분 시공 중(남은 제품)인데 본 흐름을 CS · 완료로 옮기는 전이 — 잠금 아래 문지기(2단계 7절). 409."""


# --------------------------------------------------------------------------- #
# axis writer — 각 축의 canonical path 만 쓰고 나머지 orthogonal 축은 건드리지 않는다.
# (§2.3 step 6: main 은 workflow.stage/erp_stage_code/mirror, orthogonal 은 자기 path만)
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
    """logistics: ``shipment.logistics_status`` 만 쓴다(main stage 불변)."""
    shipment = sd.setdefault("shipment", {})
    shipment["logistics_status"] = value


def _apply_hold(
    sd: Dict[str, Any], order: Order, value: str, *,
    actor_user_id: int, now: datetime.datetime, reason: Optional[str],
) -> None:
    """hold: ``workflow.hold.{active,held_at,held_by,reason}`` 만 쓴다(main stage 불변)."""
    workflow = sd.setdefault("workflow", {})
    if value == "HELD":
        workflow["hold"] = {
            "active": True,
            "held_at": now.isoformat(),
            "held_by": actor_user_id,
            "reason": reason,
        }
    else:
        workflow["hold"] = {"active": False, "released_at": now.isoformat()}


# axis → (writer, 유효 값 enum). AS/construction/delete 는 cycle/attempt/soft-delete 하위
# 상태기계라 하류(STATE-AS-01·STATE-CONST-CS-01·DELETE-CORE-00)가 소유한다 — 엔진에
# writer 를 두지 않고, registry 가 그 축 command 를 등록하면 그때 추가한다.
_AXIS_WRITERS: Dict[str, Callable[..., None]] = {
    AXIS_MAIN: _apply_main,
    AXIS_LOGISTICS: _apply_logistics,
    AXIS_HOLD: _apply_hold,
}


# --------------------------------------------------------------------------- #
# command registry (데이터 주도: command_id → axis 전이 + side-effect kind)
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class TransitionCommand:
    """전이 command 정의(registry 행).

    Attributes:
        command_id: command 식별자(예: ``REQUEST_MEASUREMENT``).
        policy_id: mutation 정책 식별자(receipt idempotency scope 구성요소).
        axis: 이 command 이 소유하는 canonical 축(``AXIS_MAIN`` 등).
        from_values: 허용 source 값(expected-from 도메인). actual 이 여기에 없으면 거부.
        to_values: 허용 target 값. caller 의 target 이 여기에 없으면 거부.
        event_type: legacy ``OrderEvent.event_type`` (parity).
        effect_type: 전이 tx 내 outbox 행의 ``effect_type``.
        extra_families: registry.extras cache family(§2.3 line 407).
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


# 대표 command — 세 orthogonal 축(main handoff / logistics overlay / hold)을 덮어 전이
# 계약(expected-from·actual-before·event parity·tx내 outbox·orthogonality)을 고정한다.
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
    """registry 에서 command 를 조회한다. 미등록이면 명시적 거부(silent no-op 금지).

    Args:
        command_id: 전이 command 식별자.

    Returns:
        등록된 :class:`TransitionCommand`.

    Raises:
        UnknownTransitionCommandError: registry 에 없는 command_id.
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


def _axis_value(axes: OrderStateAxes, axis: str) -> Optional[str]:
    """canonical read model 에서 지정 축의 현재 값을 뽑는다."""
    return getattr(axes, _AXIS_ATTR[axis])


def _changed_families(order_id: int, axis: str, before: Optional[str],
                      after: str, extras: Tuple[str, ...]) -> List[str]:
    """§2.3 line 407: ``{ORDER_DETAIL,ORDERS_INDEX,STAGE:before,STAGE:after} ∪ extras``.

    main 축 전이만 STAGE family 를 포함한다(orthogonal 축은 stage 를 바꾸지 않으므로 생략).
    """
    families = [f"ORDER_DETAIL:{order_id}", "ORDERS_INDEX"]
    if axis == AXIS_MAIN:
        if before:
            families.append(f"STAGE:{before}")
        families.append(f"STAGE:{after}")
    families.extend(extras)
    return families
