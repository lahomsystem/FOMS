"""주문이 어디까지 왔는지. 단계 칸에는 코드와 한글 이름이 섞여 있어 둘 다 견준다."""

from __future__ import annotations

from foms.areas.my_tasks.queries.mine import BEFORE_DRAWING_STAGES, MineOrder
from foms.services.drawing_workbench_read_model import (
    CONFIRM_STAGE_CODES,
    DRAWING_STAGE_CODES,
    PRODUCTION_TAB_STAGE_CODES,
)
from foms.services.orders.schedule_row_kind import CONSTRUCTION_STAGE_CODES

__all__ = [
    "before_done",
    "before_drawing",
    "being_drawn",
    "drawing_arrived",
    "in_production",
    "is_built",
    "is_measuring",
    "to_be_built",
]

_MEASURING = ("MEASURE", "실측")
_BEFORE_PRODUCTION = (*DRAWING_STAGE_CODES, *CONFIRM_STAGE_CODES)
_BEFORE_DONE = (*_BEFORE_PRODUCTION, *PRODUCTION_TAB_STAGE_CODES, *CONSTRUCTION_STAGE_CODES)
_BUILT = (
    "CS", "COMPLETED", "완료", "AS", "AS처리", "AS_RECEIVED", "AS접수", "AS_COMPLETED", "AS완료",
)

_ARRIVED = "TRANSFERRED"
_SENT_BACK = "RETURNED"


def before_drawing(one: MineOrder) -> bool:
    """실측이 아직 안 끝난 주문인지."""
    return one.stage in BEFORE_DRAWING_STAGES


def is_measuring(one: MineOrder) -> bool:
    """접수가 끝나 실측 단계에 있는 주문인지."""
    return one.stage in _MEASURING


def in_production(one: MineOrder) -> bool:
    """생산 단계인지."""
    return one.stage in PRODUCTION_TAB_STAGE_CODES


def to_be_built(one: MineOrder) -> bool:
    """만들기가 끝나 시공만 남은 단계인지."""
    return one.stage in CONSTRUCTION_STAGE_CODES


def before_done(one: MineOrder) -> bool:
    """실측은 끝났고 시공은 아직 안 끝난 주문인지."""
    return one.stage in _BEFORE_DONE


def is_built(one: MineOrder) -> bool:
    """시공이 끝난 주문인지."""
    return one.stage in _BUILT


def being_drawn(one: MineOrder) -> bool:
    """도면이 도면팀에 있는 주문인지. AS 도면은 보지 않는다.

    도면 · 고객컨펌 단계가 아닌 주문은 고쳐 달라고 한 때만 도면팀에 있다.
    """
    if one.stage in _BEFORE_PRODUCTION:
        return one.drawn != _ARRIVED
    return one.drawn == _SENT_BACK


def drawing_arrived(one: MineOrder) -> bool:
    """도면이 와서 고객 컨펌을 받아야 하는 주문인지. 옛 칸에만 왔다고 적힌 주문도 넣는다."""
    return one.drawn == _ARRIVED
