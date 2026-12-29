"""주문의 상태를 단계 · 출고 · 보류 · AS · 삭제 갈래로 나눠 읽는다."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from foms.areas.order_rules.service.order_flags import is_erp_order_record
from foms.areas.order_rules.service.policy_constants import STAGE_NAME_TO_CODE
from foms.areas.order_rules.service.stage_moves import MAIN_PIPELINE_CODES, normalize_main_stage
from foms.services.order_hold.scope import SOME, hold_scope, keeps_as_text, status_text
from foms.services.orders.as_axis_read import (
    current_cycle_status as _current_cycle_status,
    open_as_status_text,
    read_as_status,
)

# --- 상태 갈래 이름 ---------------------------------------------------------------
AXIS_MAIN = "MAIN"
AXIS_LOGISTICS = "LOGISTICS"
AXIS_HOLD = "HOLD"
AXIS_AS = "AS"
AXIS_DELETE = "DELETE"
AXIS_CONSTRUCTION = "CONSTRUCTION"

# --- 갈래마다 쓰는 값 ---------------------------------------------------
LOGISTICS_VALUES: Tuple[str, ...] = (
    "NONE",
    "MEASURED",
    "REGIONAL_MEASURED",
    "SCHEDULED",
    "SHIPPED_PENDING",
)
HOLD_VALUES: Tuple[str, ...] = ("NONE", "HELD")
DELETE_VALUES: Tuple[str, ...] = ("NONE", "DELETED")

CONSTRUCTION_VALUES: Tuple[str, ...] = (
    "NONE",
    "IN_PROGRESS",
    "READY",
    "COMPLETED",
    "REWORKED",
)

# 옛 ``order.status`` 글 → (갈래, 값). 본 단계 글은 normalize_main_stage 가 따로 다루므로 여기 없다.
LEGACY_STATUS_ALIAS: Dict[str, Tuple[str, str]] = {
    "MEASURED": (AXIS_LOGISTICS, "MEASURED"),
    "REGIONAL_MEASURED": (AXIS_LOGISTICS, "REGIONAL_MEASURED"),
    "SCHEDULED": (AXIS_LOGISTICS, "SCHEDULED"),
    "SHIPPED_PENDING": (AXIS_LOGISTICS, "SHIPPED_PENDING"),
    "ON_HOLD": (AXIS_HOLD, "HELD"),
    "AS_RECEIVED": (AXIS_AS, "RECEIVED"),
    "AS": (AXIS_AS, "IN_PROGRESS"),
    "AS_COMPLETED": (AXIS_AS, "COMPLETED"),
    "DELETED": (AXIS_DELETE, "DELETED"),
}

# 화면 이름만 있고 쓰는 곳은 없는 글. 어느 갈래로도 옮기지 않고 옛 자료를 채울 때만 알아본다.
LEGACY_DISPLAY_ALIAS: frozenset[str] = frozenset({"HAPPYCALL", "SHIPMENT"})

# AS 상태 → ``order.status`` 에 적는 글.
_AS_TO_LEGACY: Dict[str, str] = {
    "RECEIVED": "AS_RECEIVED",
    "IN_PROGRESS": "AS",
    "COMPLETED": "AS_COMPLETED",
}
_AS_TERMINAL = {"COMPLETED"}


@dataclass(frozen=True)
class OrderStateAxes:
    """주문 하나의 상태를 여섯 갈래로 나눠 읽은 값. 읽기만 한다.

    Attributes:
        main: 본 단계 코드(``RECEIVED``..``COMPLETED``). 알 수 없으면 None.
        logistics: ``NONE|MEASURED|REGIONAL_MEASURED|SCHEDULED|SHIPPED_PENDING``.
        hold: ``NONE|HELD``.
        as_status: ``NONE|RECEIVED|IN_PROGRESS|COMPLETED``.
        deleted: ``NONE|DELETED``.
        construction: ``NONE|IN_PROGRESS|READY|COMPLETED|REWORKED``.
        is_partly_held: 주문 전체가 아니라 일부 제품만 보류했는지. 이때는 ``order.status`` 를 보류로 바꾸지 않는다.
    """

    main: Optional[str]
    logistics: str
    hold: str
    as_status: str
    deleted: str
    construction: str
    is_partly_held: bool = False


def _structured(order: Any) -> Dict[str, Any]:
    """order.structured_data를 dict로 안전 반환(없으면 빈 dict)."""
    sd = getattr(order, "structured_data", None)
    return sd if isinstance(sd, dict) else {}


def _status_text(order: Any) -> str:
    """order.status를 trim한 문자열로 반환. 보류 중이면 보류하기 전에 적어 둔 글을 본다."""
    return str(status_text(order) or "").strip()


def read_main_stage(order: Any) -> Optional[str]:
    """본 단계. ``workflow.stage`` 를 먼저 보고 없으면 ``order.status`` 를 본다.

    그 자리에 AS · 물류 · 보류 · 삭제 글이 들어 있으면 본 단계를 알 수 없어 None 이다.
    """
    sd = _structured(order)
    workflow = sd.get("workflow") if isinstance(sd.get("workflow"), dict) else {}
    raw = str(workflow.get("stage") or "").strip()
    if not raw and not is_erp_order_record(order):
        raw = _status_text(order)
    elif not raw:
        raw = _status_text(order)
    return normalize_main_stage(raw)


def read_logistics(order: Any) -> str:
    """물류 상태. ``shipment.logistics_status`` 를 먼저 보고 없으면 ``order.status`` 를 본다."""
    sd = _structured(order)
    shipment = sd.get("shipment") if isinstance(sd.get("shipment"), dict) else {}
    canonical = str(shipment.get("logistics_status") or "").strip()
    if canonical in LOGISTICS_VALUES:
        return canonical
    axis = LEGACY_STATUS_ALIAS.get(_status_text(order))
    if axis and axis[0] == AXIS_LOGISTICS:
        return axis[1]
    return "NONE"


def read_hold(order: Any) -> str:
    """보류 상태. ``workflow.hold.active`` 를 먼저 보고 없으면 ``order.status`` 의 ``ON_HOLD`` 를 본다."""
    sd = _structured(order)
    workflow = sd.get("workflow") if isinstance(sd.get("workflow"), dict) else {}
    hold = workflow.get("hold") if isinstance(workflow.get("hold"), dict) else None
    if hold is not None:
        return "HELD" if hold.get("active") else "NONE"
    return "HELD" if _status_text(order) == "ON_HOLD" else "NONE"


def erp_row_is_on_hold(order: Any, stage_code: Any) -> bool:
    """주문 줄에 '보류' 표를 붙일지(주문 목록 · 도면 작업실의 단계 옆).

    상태 칸만 ``ON_HOLD`` 인 옛 주문과 생산 화면에서 보류한 주문(:func:`read_hold`) 모두 붙인다. 이미 읽은 칸만
    보고 DB 는 다시 읽지 않는다. 단계 칸이 ``ON_HOLD`` 인 옛 주문은 단계 표시가 이미 보류라고 보이므로 붙이지 않는다.
    화면 표시 모듈(erp_display)이 이 모듈을 불러 쓰므로 여기 둔다.
    """
    if stage_code == "ON_HOLD":
        return False
    return _status_text(order) == "ON_HOLD" or read_hold(order) == "HELD"


def derive_as_axis_status(order: Any, structured_data: Optional[Dict[str, Any]] = None) -> Optional[str]:
    """``orders.as_axis_status`` 칸에 적을 AS 상태를 정한다. AS 목록과 건수를 SQL 로 찾을 때 쓴다.

    :func:`read_as_status` 와 **똑같이** 정한다. ``as_lifecycle`` 을 먼저 보고 없으면 ``status`` 를 본다. 실제로
    ``as_lifecycle`` 없이 ``status`` 만 AS 인 주문이 많아 둘 다 봐야 한다.

    ``as_received_date`` · ``as_completed_date`` **날짜는 보지 않는다**. 이미 끝났는데 날짜만 남은 옛 주문이 있어,
    날짜로 정하면 끝난 건이 AS 화면에 되살아난다.

    Args:
        order: 볼 주문(또는 같은 속성을 가진 것).
        structured_data: 저장하려는 새 문서. 아직 주문에 넣지 않았을 때 준다. 없으면 주문에서 읽는다.

    Returns:
        ``'RECEIVED'`` · ``'IN_PROGRESS'`` · ``'COMPLETED'``. AS 가 없었으면 ``None``.
    """
    if isinstance(structured_data, dict):
        lifecycle = structured_data.get("as_lifecycle")
        if isinstance(lifecycle, dict):
            cycle_status = _current_cycle_status(lifecycle)
            if cycle_status is not None and cycle_status != "NONE":
                return cycle_status
    status = read_as_status(order)
    return status if status != "NONE" else None


def as_overlay_outranks_status_write(order: Any, target_status: Any) -> bool:
    """진행 중인 AS 가 있어 **물류 상태를 쓰지 말아야 하는지** 본다.

    상태는 삭제 · 보류 · AS · 물류 · 본 단계 차례로 앞의 것이 이긴다(:func:`legacy_status_projection`). 지방 보드의
    체크가 ``SCHEDULED`` · ``MEASURED`` 를 ``order.status`` 에 바로 쓰면 AS 표시가 덮여, 지방 AS 묶음과 주문 화면의
    'AS: 접수' 표시가 사라진다. 그래서 쓸 때도 같은 차례를 지킨다.

    **물류 상태만 막는다.** 사람이 고른 본 단계 · 보류 · 삭제 · AS 는 그대로 쓴다. 소리 없이 무시하면 더 나쁘다.

    Args:
        order: 볼 주문(또는 같은 속성을 가진 것).
        target_status: 쓰려는 상태 글.

    Returns:
        쓰지 말아야 하면 True.
    """
    axis = LEGACY_STATUS_ALIAS.get(str(target_status or "").strip())
    if not axis or axis[0] != AXIS_LOGISTICS:
        return False
    return read_as_status(order) in ("RECEIVED", "IN_PROGRESS")


def open_as_outranks_main_status_write(order: Any, target_status: Any) -> str:
    """진행 중인 AS 때문에 본 단계 글로 덮으면 안 될 때, 지켜야 할 AS 상태 글. 덮어도 되면 빈 글.

    손으로 단계를 바꾸는 길(단계 바꾸기 · 상태 쓰기 · 칸 고치기 · 수정 제작 시작 · 옛 목록 일괄 · 옛 수정 폼)이
    ``order.status`` 를 본 단계 글로 덮으면 AS 표시가 주문 화면 · 출고판에서 사라진다. 열린 AS(접수 · 처리 중)면
    단계만 옮기고 상태 글은 그대로 둔다.

    **단계 칸이 따로 있는 ERP 주문만** 그렇게 한다. ERP 가 아닌 주문은 상태 글이 곧 단계라 쓰기를 삼키면 아무것도 안 바뀐다.
    닫힌 AS(완료)와 물류 · 보류 · AS 목표는 빈 글이라 지금처럼 쓴다(물류 목표는
    :func:`as_overlay_outranks_status_write` 가 따로 막는다).

    Args:
        order: 볼 주문(또는 같은 속성을 가진 것).
        target_status: 쓰려는 상태 글.

    Returns:
        지켜야 할 ``order.status`` 글(``AS_RECEIVED`` · ``AS`` …). 빈 글이면 그 쓰기를 그대로 한다.
    """
    if not is_erp_order_record(order) or normalize_main_stage(target_status) is None:
        return ""
    return open_as_status_text(order)


def read_deleted(order: Any) -> str:
    """삭제 상태. ``deleted_at`` 이 있거나 상태 글이 ``DELETED`` 면 지운 것이다."""
    if getattr(order, "deleted_at", None) is not None:
        return "DELETED"
    return "DELETED" if _status_text(order) == "DELETED" else "NONE"


def read_construction(order: Any) -> str:
    """시공 상태. ``construction.attempts`` 가운데 지금 회차의 상태를 읽는다.

    시공 기록이 없으면 시작하지 않은 것(``NONE``)이다. 옛 주문은 대개 기록이 없어 NONE 이다.
    """
    sd = _structured(order)
    construction = sd.get("construction")
    if not isinstance(construction, dict):
        return "NONE"
    attempts = construction.get("attempts")
    current_id = construction.get("current_attempt_id")
    if not isinstance(attempts, list) or not current_id:
        return "NONE"
    attempt = next(
        (a for a in attempts if isinstance(a, dict) and a.get("attempt_id") == current_id),
        None,
    )
    if attempt is None:
        return "NONE"
    status = str(attempt.get("status") or "").strip()
    return status if status in CONSTRUCTION_VALUES else "NONE"


def read_state_axes(order: Any) -> OrderStateAxes:
    """주문에서 여섯 갈래 상태를 읽는다. 아무것도 쓰지 않는다.

    Args:
        order: ``status`` · ``deleted_at`` · ``structured_data`` 를 가진 주문.

    Returns:
        OrderStateAxes(main, logistics, hold, as_status, deleted, construction).
    """
    return OrderStateAxes(
        main=read_main_stage(order),
        logistics=read_logistics(order),
        hold=read_hold(order),
        as_status=read_as_status(order),
        deleted=read_deleted(order),
        construction=read_construction(order),
        is_partly_held=hold_scope(_structured(order)) == SOME,
    )


def legacy_status_projection(axes: OrderStateAxes) -> str:
    """여섯 갈래 상태로 ``order.status`` 에 적혀 있어야 할 글을 정한다.

    ``DELETED > ON_HOLD > AS_* > 물류 > 본 단계`` 차례로 앞의 것이 이긴다. 주문 보류를 켜면 진행 중인 AS 글은
    보류로 덮지 않는다. 살펴보기 작업은 실제
    ``order.status`` 와 이 글을 견줘 어긋난 주문을 찾는다.

    Returns:
        상태 글. 본 단계를 알 수 없으면 빈 글.
    """
    if axes.deleted == "DELETED":
        return "DELETED"
    if axes.hold == "HELD" and not axes.is_partly_held and not keeps_as_text(axes.as_status):
        return "ON_HOLD"
    if axes.as_status != "NONE":
        return _AS_TO_LEGACY[axes.as_status]
    if axes.logistics != "NONE":
        return axes.logistics
    return axes.main or ""


# --- 옛 상태 글 나누기(살펴보기용) ---------------------------------------------
def classify_status_to_axes(status: Any) -> List[Tuple[str, str]]:
    """옛 ``order.status`` 글이 어느 갈래의 어떤 값인지 찾는다.

    맞으면 꼭 하나다. 하나도 없으면 모르는 글이고, 둘 이상이면 뜻이 겹치는 글이다. 살펴보기 작업이 이 수로 그냥
    고쳐도 되는지 사람이 봐야 하는지 가른다.

    Args:
        status: 상태 글(또는 한글 이름).

    Returns:
        [(갈래, 값), ...]. 늘 같은 차례로 돌려준다.
    """
    text = str(status or "").strip()
    if not text:
        return []
    matches: List[Tuple[str, str]] = []
    # 본 단계(코드나 한글 이름)
    main = normalize_main_stage(text)
    if main in MAIN_PIPELINE_CODES:
        matches.append((AXIS_MAIN, main))
    # 본 단계 밖의 옛 글(한글 이름이면 코드로 바꿔 본다)
    alias_key = text if text in LEGACY_STATUS_ALIAS else STAGE_NAME_TO_CODE.get(text, text)
    axis = LEGACY_STATUS_ALIAS.get(alias_key)
    if axis is not None and axis not in matches:
        matches.append(axis)
    return sorted(set(matches))


def is_legacy_display_alias(status: Any) -> bool:
    """writer 없는 display alias(``HAPPYCALL``/``SHIPMENT``) 여부."""
    return str(status or "").strip() in LEGACY_DISPLAY_ALIAS
