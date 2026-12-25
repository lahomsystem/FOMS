"""complete_move.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

from typing import Any, Iterable, Optional

from foms.areas.production_base.service.part_marks_query import attached_order_marks
from foms.areas.production_base.service.part_progress import complete_block_body
from foms.services.erp_order_flags import is_erp_order_record
from foms.services.orders.stage_override import is_production_complete_move


def production_complete_move_block(order: Any, from_stage: Any, to_stage: Any, *,
                                   marks: Optional[Iterable[Any]] = None) -> Optional[dict[str, Any]]:
    """일반 상태 쓰기(단건 · 일괄 · 칸 고치기)의 생산 → 시공이 막히면 거절 본문, 아니면 None.

    ERP 주문만 본다(비 ERP 는 단계 축이 없다). 관리자 뚫기(``admin_override``)는 호출부가 게이트 코드 ``STEPS_INCOMPLETE``
    로 기록한다.

    Args:
        order: 대상 주문(세션에 붙은 것).
        from_stage: 지금 단계.
        to_stage: 쓰려는 단계.
        marks: 그 주문 표시 줄. 안 주면 생산 → 시공 이동일 때만 그 주문 줄을 한 번 읽는다(그 밖 이동은 쿼리 0). 일괄 쓰기는
            :func:`foms.services.production.part_marks_query.marks_by_order` 로 미리 한 번 읽어 넘긴다(N+1 없음).

    Returns:
        거절 본문(409 로 보낼 것) 또는 None.
    """
    if not is_erp_order_record(order) or not is_production_complete_move(from_stage, to_stage):
        return None
    marks = attached_order_marks(order) if marks is None else marks
    return complete_block_body(getattr(order, "structured_data", None), marks)
