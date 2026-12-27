"""생산을 다 끝내지 않은 주문이 시공 단계로 넘어가는 것을 막는다."""

from __future__ import annotations

from typing import Any, Iterable, Optional

from foms.areas.production_base.service.part_marks_query import attached_order_marks
from foms.areas.production_base.service.part_progress import complete_block_body
from foms.services.erp_order_flags import is_erp_order_record
from foms.services.orders.stage_override import is_production_complete_move


def production_complete_move_block(order: Any, from_stage: Any, to_stage: Any, *,
                                   marks: Optional[Iterable[Any]] = None) -> Optional[dict[str, Any]]:
    """생산에서 시공으로 옮길 수 없으면 거절 본문(409), 옮겨도 되면 None. ERP 주문만 본다.

    관리자가 뚫고 넘긴 것은 부르는 쪽이 ``STEPS_INCOMPLETE`` 로 기록한다. ``marks`` 를 안 주면 생산 → 시공일 때만
    그 주문의 표시를 읽는다. 여러 건을 옮길 때는 ``part_marks_query.marks_by_order`` 로 한 번에 읽어 넘긴다.
    """
    if not is_erp_order_record(order) or not is_production_complete_move(from_stage, to_stage):
        return None
    marks = attached_order_marks(order) if marks is None else marks
    return complete_block_body(getattr(order, "structured_data", None), marks)
