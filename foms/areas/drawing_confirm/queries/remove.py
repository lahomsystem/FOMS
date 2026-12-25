"""확정 도면 한 장 빼기에 쓸 자료를 DB 에서 읽는다."""

from __future__ import annotations

from foms.areas.drawing_wizard.service.pending_delete import _enqueue_attachment_delete, _enqueue_pending_export_delete
from models import OrderAttachment


def _release_wizard_storage(sess, order_id: int, result: dict, protected: frozenset, user_id: int) -> None:
    """함께 지운 마법사 대기 그림 · 도면 탭 첨부의 저장소 삭제를 예약한다(``protected`` 에 든 key 는 건드리지 않는다)."""
    entry = result.get("pending_entry")
    if isinstance(entry, dict) and str(entry.get("key") or "").strip() not in protected:
        _enqueue_pending_export_delete(sess, order_id, entry, user_id)
    sheet = result.get("sheet")
    attachment_id = sheet.get("attachment_id") if isinstance(sheet, dict) else None
    if isinstance(attachment_id, int) and not isinstance(attachment_id, bool) and attachment_id > 0:
        att = sess.query(OrderAttachment).filter(
            OrderAttachment.id == attachment_id, OrderAttachment.order_id == order_id).first()
        if att is not None and (att.storage_key or "").strip() not in protected:
            _enqueue_attachment_delete(sess, order_id, att, sheet, user_id)
