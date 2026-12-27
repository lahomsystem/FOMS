"""공유 링크 보내기의 앞뒤 기록: 보내기 전에 자리를 잡고, 보낸 뒤 결과를 적는다."""

from __future__ import annotations

import time
from typing import Any, Optional

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm.attributes import flag_modified

from foms.core.clock import now_utc_naive
from foms.core.jobs import enqueue_side_effect
from foms.core.order_doc import lock_order_row
from foms.services import kakao_alimtalk as ka
from models import DomainSideEffectOutbox, Order, OrderEvent

#: 같은 링크를 이 시간(초) 안에 다시 보내면 DB 의 중복 금지 열쇠가 막는다.
_BUCKET_SECONDS = 5


def claim_send(db: Any, event: OrderEvent) -> Optional[DomainSideEffectOutbox]:
    """보내기 전에 이벤트와 대기열 줄을 먼저 넣고 commit 한다.

    업체를 부르기 전에 굳혀야 겹쳐 누른 두 요청 가운데 하나만 보낸다.

    Args:
        db: DB 세션. 이 함수가 commit 한다.
        event: 넣을 이벤트. ``event_type`` 이 그대로 대기열의 일 이름이 된다.

    Returns:
        대기열 줄. 방금 같은 링크를 보냈으면 되돌리고 ``None``.
    """
    share_id = event.payload["share_id"]
    bucket = int(time.time()) // _BUCKET_SECONDS
    try:
        db.add(event)
        db.flush()
        outbox_row = enqueue_side_effect(
            db,
            source_domain="ORDER_EVENT",
            source_id=event.id,
            effect_type=event.event_type,
            # 링크 열쇠 원문은 넣지 않는다. 열쇠가 없으면 주소를 다시 만들 수 없으므로
            # 워커는 이 줄을 다시 보내지 않는다(sync_only).
            payload={"share_id": share_id, "order_id": event.order_id, "sync_only": True},
            dedupe_key=f"{event.event_type.lower()}:{share_id}:{bucket}",
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        return None
    return outbox_row


def finish_send(db: Any, order: Order, event: OrderEvent, outbox_row: DomainSideEffectOutbox,
                *, channel: str, error: Optional[str], result: dict[str, Any]) -> Any:
    """보낸 결과를 이벤트 · 대기열 · 주문에 적고 commit 한다.

    Args:
        db: DB 세션. 이 함수가 commit 한다.
        order: 보낸 주문.
        event: :func:`claim_send` 로 넣은 이벤트.
        outbox_row: :func:`claim_send` 가 돌려준 줄. 실패해도 DONE 으로 닫아 워커가 다시 집지 않게 한다.
        channel: ``sms`` 또는 ``alimtalk``.
        error: 실패했으면 오류 이름.
        result: 이벤트에 더 적을 값.

    Returns:
        주문에 남긴 마지막 보내기 기록.
    """
    event.payload = {**(event.payload or {}), "status": "sent" if error is None else "failed",
                     "error": error, **result}
    flag_modified(event, "payload")
    outbox_row.status = "DONE"
    outbox_row.completed_at = now_utc_naive()
    # 주문 문서를 통째로 다시 쓰므로 바로 앞에서 행을 잠근다. 도면 전달과 겹쳐도 서로 지우지 않는다.
    lock_order_row(db, order.id)
    last_share = ka.record_share_history(
        db, order, kind=event.payload["kind"], channel=channel,
        share_id=event.payload["share_id"], error=error, sent_by=event.payload["sent_by"])
    db.commit()
    return last_share
