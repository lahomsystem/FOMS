"""고객컨펌 완료를 주문 문서에 적는다. 모두 받은 문서를 바로 고친다."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from foms.areas.drawing_base.service.confirm_cleanup import finalize_drawing_files_on_confirm
from foms.areas.drawing_base.service.confirm_partial import PartialConfirmPlan, apply_partial_confirm
from foms.areas.drawing_confirm.service.revision import written_at
from foms.services.auth.partner_scope import clear_partner_approval
from foms.services.datetime_kst import now_utc_naive
from foms.services.shipment.item_workers import normalize_item_workers


def write_confirmed(
    s_data: dict[str, Any], *, actor_name: str, next_stage: str, stage_moved: bool,
) -> str:
    """도면 상태를 확정으로 바꾸고 단계 이력에 한 줄을 더한다. 이력에 적은 요청 시각을 돌려준다."""
    s_data['drawing_status'] = 'CONFIRMED'
    s_data['drawing_confirmed_at'] = datetime.now().isoformat()
    s_data['drawing_confirmed_by'] = actor_name
    clear_partner_approval(s_data, next_stage)

    request_at = now_utc_naive().isoformat()
    workflow: dict[str, Any] = s_data.get('workflow') or {}
    workflow['stage_updated_by'] = actor_name
    # 단계가 옮겨 갔을 때만 단계가 바뀐 시각을 쓴다. 그대로면 그 칸에는 오래전 시각이 들어 있다.
    history_at = (workflow.get('stage_updated_at') or request_at) if stage_moved else request_at
    history: list[Any] = workflow.get('history') or []
    history.append({
        'stage': next_stage,
        'updated_at': history_at,
        'updated_by': actor_name,
        'note': '도면 수령 확인 및 단계 이동' if stage_moved else '도면 수령 확인(단계 유지)',
    })
    workflow['history'] = history
    s_data['workflow'] = workflow
    return request_at


def write_cancelled_items(
    s_data: dict[str, Any], plan: PartialConfirmPlan | None, *, actor_user_id: int, request_at: str,
) -> dict[str, Any] | None:
    """고른 도면만 남기고 취소한 제품을 표시한다. 고른 것이 없으면 ``None`` 이다."""
    if plan is None:
        return None
    summary = apply_partial_confirm(s_data, plan, actor_user_id=actor_user_id, at_iso=request_at)
    # 제품마다 시공자를 나눈 주문이면 취소한 제품을 빼고 시공자 목록을 다시 만든다.
    normalize_item_workers(s_data)
    return summary


def write_drawing_history(
    db: Session, order_id: int, s_data: dict[str, Any], *, actor_user_id: int, actor_name: str,
    partial_summary: dict[str, Any] | None,
) -> None:
    """최종 도면을 확정하고 도면 이력에 고객컨펌 완료 한 줄을 더한다."""
    line: dict[str, Any] = {
        'action': 'CONFIRM_RECEIPT',
        'at': written_at(),
        'by_user_id': actor_user_id,
        'by_user_name': actor_name,
        'note': '도면 수령 확인',
        'files': [],
        'files_count': 0,
    }
    history = list(s_data.get('drawing_transfer_history') or [])
    final_files, _deleted_count = finalize_drawing_files_on_confirm(db, order_id, s_data)
    line.update(partial_summary or {})
    line.update(files=final_files, files_count=len(final_files))
    s_data['drawing_transfer_history'] = [*history, line]
