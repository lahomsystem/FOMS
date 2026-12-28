"""웹훅을 받았다는 기록을 찾고 남긴다."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta

from sqlalchemy.orm import Session, scoped_session

from models import ChannelWebhookConflict, ChannelWebhookIntent, ChannelWebhookJob, ChannelWebhookReceipt


def recent_receipt(session: Session | scoped_session, content_hash: str, since: datetime) -> ChannelWebhookReceipt | None:
    """``since`` 뒤에 같은 내용을 받은 적이 있으면 가장 최근 기록을 준다."""
    return (
        session.query(ChannelWebhookReceipt)
        .filter(
            ChannelWebhookReceipt.content_hash == content_hash,
            ChannelWebhookReceipt.accepted_at >= since,
        )
        .order_by(ChannelWebhookReceipt.accepted_at.desc())
        .first()
    )


def add_conflict(session: Session | scoped_session, receipt: ChannelWebhookReceipt, *, content_hash: str,
                 source: str, now: datetime) -> None:
    """같은 글이 또 왔다고 적고 저장한다."""
    session.add(ChannelWebhookConflict(receipt_id=receipt.id, content_hash=content_hash, source=source, observed_at=now))
    session.commit()


def add_receipt(session: Session | scoped_session, receipt: ChannelWebhookReceipt, job: ChannelWebhookJob,
                intent_type: str) -> None:
    """받은 기록 · 무엇인지 · 할 일을 한꺼번에 저장한다. 하나라도 안 되면 아무것도 남지 않는다."""
    session.add(receipt)
    # 뒤의 둘이 받은 기록의 번호를 가리키므로 먼저 DB 에 내려보낸다
    session.flush()
    session.add(ChannelWebhookIntent(id=str(uuid.uuid4()), receipt_id=receipt.id, intent_type=intent_type,
                                     created_at=receipt.accepted_at))
    session.add(job)
    session.commit()


def new_receipt(receipt_id: str, *, source: str, content_hash: str, envelope: dict, now: datetime,
                keep_days: int) -> ChannelWebhookReceipt:
    """받은 기록 한 줄을 만든다. ``keep_days`` 동안 같은 글을 또 받지 않는다."""
    return ChannelWebhookReceipt(id=receipt_id, source=source, content_hash=content_hash, accepted_at=now,
                                 dedup_expires_at=now + timedelta(days=keep_days), envelope=envelope)
