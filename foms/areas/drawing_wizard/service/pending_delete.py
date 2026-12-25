"""보내기 전 임시본과 거기 이어진 첨부를 지우는 규칙."""

from __future__ import annotations

import logging
from typing import Any, Optional

from foms.areas.drawing_wizard.queries.pending import add_event, order_attachment, pending_by_key
from foms.areas.drawing_wizard.service.pending import DrawingWizardPendingError, mark_delete_pending, record_pending
from foms.core.jobs import enqueue_side_effect
from models import OrderAttachment

logger = logging.getLogger(__name__)


def _enqueue_pending_export_delete(
    db: Any, order_id: int, entry: dict[str, Any], owner_user_id: Optional[int],
) -> tuple[Optional[str], Optional[int]]:
    """임시본 그림의 삭제를 예약한다. 파일은 여기서 지우지 않고 뒤에서 도는 일꾼이 지운다.

    임시본은 주문 문서에 적혀 있고, 표에는 지울 때 한 줄을 만들어 삭제할 것으로 표시한다.
    표시와 삭제 예약은 한 번에 저장된다. 이미 지우는 중이거나 지운 그림은 다시 예약하지 않는다.

    Args:
        db: 쓰고 있는 세션. 커밋은 부르는 쪽이 한다.
        order_id: 주문 번호.
        entry: 주문 문서에 적힌 임시본 한 건(``{key, filename, at, sheet_name}``).
        owner_user_id: 지운 사람 번호. 모르면 None 이다.

    Returns:
        ``(지울 파일 자리, 임시본 번호)``. 파일 자리가 비었거나 이 주문의 자리가 아니면 ``(None, None)``.
    """
    object_key = (entry.get('key') or '').strip()
    if not object_key:
        return None, None
    try:
        existing = pending_by_key(db, object_key)
        if existing is not None and existing.state in ('DELETE_PENDING', 'DELETED'):
            return object_key, existing.id
        child = existing or record_pending(
            db, order_id=order_id, object_key=object_key, owner_user_id=owner_user_id)
        mark_delete_pending(db, child, expected_row_version=child.row_version)
        enqueue_side_effect(
            db, source_domain='WIZARD_PENDING', source_id=child.id,
            effect_type='STORAGE_DELETE',
            payload={'object_key': object_key, 'order_id': order_id},
            dedupe_key=f'wizdel:{child.id}',
        )
        return object_key, child.id
    except DrawingWizardPendingError as key_err:
        # 이 주문의 자리가 아닌 파일은 지우면 안 되므로 기록만 남긴다. 문서에 적힌 줄은 부르는 쪽이 뺀다.
        logger.warning("pending export key rejected (not server-derived): %s (%s)",
                       object_key, key_err)
        return None, None


def _enqueue_attachment_delete(db: Any, order_id: int, att: OrderAttachment, sheet: dict[str, Any],
                               owner_user_id: Optional[int]) -> None:
    """시트에 이어진 도면 탭 첨부를 지우고, 그 파일의 삭제를 예약한다.

    첨부 줄은 바로 지우고 파일은 뒤에서 도는 일꾼이 지운다. 삭제 예약에는 주문 기록 번호가 있어야 해서
    기록 한 줄을 먼저 남긴다. 주문의 저장 번호는 여기서 올리지 않는다. 시트에서 첨부 번호도 떼어 낸다.

    Args:
        db: 쓰고 있는 세션. 커밋은 부르는 쪽이 한다.
        order_id: 주문 번호.
        att: 지울 첨부.
        sheet: 첨부 번호를 떼어 낼 마법사 시트.
        owner_user_id: 지운 사람 번호. 모르면 None 이다.
    """
    att_key = (att.storage_key or '').strip()
    if att_key:
        event = add_event(
            db,
            order_id=order_id,
            event_type='DRAWING_PENDING_ATTACHMENT_DELETED',
            payload={'object_key': att_key, 'sheet_id': sheet.get('id')},
            created_by_user_id=owner_user_id,
        )
        enqueue_side_effect(
            db, source_domain='ORDER_EVENT', source_id=event.id,
            effect_type='STORAGE_DELETE',
            payload={'object_key': att_key, 'order_id': order_id},
            dedupe_key=f'wizdel_att:{order_id}:{att_key}',
        )
    db.delete(att)
    sheet.pop('attachment_id', None)


def _delete_linked_attachment(db: Any, dw: dict[str, Any], order_id: int, sheet_id: str,
                              owner_user_id: Optional[int]) -> None:
    """임시본의 시트에 도면 탭 첨부가 이어져 있으면 함께 지운다."""
    sheet = next((s for s in (dw.get('sheets') or []) if isinstance(s, dict) and s.get('id') == sheet_id), None)
    attachment_id = sheet.get('attachment_id') if sheet is not None else None
    if not isinstance(attachment_id, int) or isinstance(attachment_id, bool) or attachment_id <= 0:
        return
    att = order_attachment(db, order_id, attachment_id)
    if att is not None:
        _enqueue_attachment_delete(db, order_id, att, sheet, owner_user_id)


def remove_pending_sheet(
    db: Any, sd: dict[str, Any], order_id: int, sheet_id: str, owner_user_id: Optional[int],
) -> Optional[tuple[Optional[str], Optional[int]]]:
    """임시본 한 장을 주문 문서 ``sd`` 에서 빼고 파일 삭제를 예약한다. 그리던 그림은 시트에 그대로 남는다.

    Returns:
        ``(지울 파일 자리, 임시본 번호)``. 그 시트의 임시본이 없으면 None 이고 아무것도 바꾸지 않는다.
    """
    dw = sd.get('drawing_wizard') if isinstance(sd, dict) else None
    pending = dw.get('pending') if isinstance(dw, dict) else None
    entry = pending.get(sheet_id) if isinstance(pending, dict) else None
    if not isinstance(entry, dict):
        return None
    deleted = _enqueue_pending_export_delete(db, order_id, entry, owner_user_id)
    _delete_linked_attachment(db, dw, order_id, sheet_id, owner_user_id)
    pending.pop(sheet_id, None)
    sd['drawing_wizard'] = dw
    return deleted
