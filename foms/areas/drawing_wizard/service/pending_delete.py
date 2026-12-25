"""도면 마법사의 규칙."""

import logging

from foms.areas.drawing_wizard.service.pending import DrawingWizardPendingError, mark_delete_pending, record_pending
from foms.services.sidefx_outbox import enqueue_side_effect
from models import DrawingWizardPending, OrderAttachment, OrderEvent

logger = logging.getLogger(__name__)


def _enqueue_pending_export_delete(db, order_id: int, entry: dict, owner_user_id: int | None):
    """JSON pending export PNG 을 child row 로 브리지해 DELETE_PENDING + STORAGE_DELETE(한 tx).

    WIZ-01-COMPLETION 이 JSON→child 전면 rewire 를 이연했으므로 pending 은 여전히
    ``structured_data['drawing_wizard']['pending']`` JSON 이 canonical 이다. 삭제 경로에서
    그 JSON 엔트리의 **server-derived object_key**(``entry['key']``)를 :func:`record_pending`
    으로 child row 에 materialize(있으면 재사용)하고 ``DELETE_PENDING`` 으로 마크한 뒤,
    ``WIZARD_PENDING`` ``STORAGE_DELETE`` outbox(``wizard_pending_id`` 실 FK)를 같은 tx 로
    enqueue 한다. **동기 R2 삭제는 하지 않는다** — worker 의 공용 handler 가 R2 삭제 + child
    ``DELETED`` 전이를 소유한다. object_key 는 client 가 아닌 서버 JSON 에서만 오며,
    ``record_pending`` 이 ``orders/<id>/drawing_wizard/exports/`` 접두를 강제한다(traversal·타
    주문·실측 key 거부). 이미 삭제 요청/완료된 child 는 재-enqueue 없이 idempotent 처리한다.

    Args:
        db: 활성 세션(호출자가 commit 소유).
        order_id: 대상 주문 id.
        entry: JSON pending 엔트리(``{key, filename, at, sheet_name}``).
        owner_user_id: 삭제 요청자 id(child audit; None 허용).

    Returns:
        ``(deleted_key, pending_id)`` — 유효 export 가 아니거나(빈 key) server-derived key
        검증 실패면 ``(None, None)``.
    """
    object_key = (entry.get('key') or '').strip()
    if not object_key:
        return None, None
    try:
        existing = db.query(DrawingWizardPending).filter_by(object_key=object_key).one_or_none()
        if existing is not None and existing.state in ('DELETE_PENDING', 'DELETED'):
            return object_key, existing.id  # 이미 삭제 진행/완료 — idempotent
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
        # server-derived key 계약 위반(비정상/tamper JSON) — 동기 삭제 없이 로그만, JSON 엔트리는
        # 호출자가 제거한다(orphan R2 는 outbox 로 안전히 스케줄할 수 없으므로 삭제 예약 skip).
        logger.warning("pending export key rejected (not server-derived): %s (%s)",
                       object_key, key_err)
        return None, None


def _enqueue_attachment_delete(db, order_id: int, att: OrderAttachment, sheet: dict,
                               owner_user_id: int | None) -> None:
    """연결 도면탭 첨부의 R2 blob 삭제를 ``ORDER_EVENT`` STORAGE_DELETE outbox 로 예약한다.

    OrderAttachment DB 행은 command tx 에서 삭제하고(내부 write), R2 blob 은 worker 가 삭제한다
    (동기 외부 삭제 금지 — blueprint_projection 과 동일 규약). 감사 ``OrderEvent`` 를 만들어
    one-of FK 매트릭스를 만족시키고 삭제 이력을 남기되, ``mutation_version`` 은 건드리지
    않는다(wizard 낙관적 잠금·REV-00 소비처 무회귀). 시트에서 ``attachment_id`` 를 떼어낸다.

    Args:
        db: 활성 세션(호출자가 commit 소유).
        order_id: 대상 주문 id.
        att: 삭제할 도면탭 OrderAttachment.
        sheet: ``attachment_id`` 를 떼어낼 wizard 시트 dict.
        owner_user_id: 삭제 요청자 id(event 소유자; None 허용).
    """
    att_key = (att.storage_key or '').strip()
    if att_key:
        event = OrderEvent(
            order_id=order_id,
            event_type='DRAWING_PENDING_ATTACHMENT_DELETED',
            payload={'object_key': att_key, 'sheet_id': sheet.get('id')},
            created_by_user_id=owner_user_id,
        )
        db.add(event)
        db.flush()
        enqueue_side_effect(
            db, source_domain='ORDER_EVENT', source_id=event.id,
            effect_type='STORAGE_DELETE',
            payload={'object_key': att_key, 'order_id': order_id},
            dedupe_key=f'wizdel_att:{order_id}:{att_key}',
        )
    db.delete(att)
    sheet.pop('attachment_id', None)
