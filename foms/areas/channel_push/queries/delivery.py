"""보낸 기록과 밀린 접수를 DB 에서 센다."""

from __future__ import annotations

import datetime
import logging
from typing import Any, Dict

from sqlalchemy import func

from models import ChannelDeliveryLog, ChannelInboundEventLog

__all__ = [
    "get_delivery_metrics",
    "get_queue_backlog",
    "recent_delivery_logs",
    "check_legacy_only_success_after_cutover",
]
logger = logging.getLogger("foms.services.channel_delivery")


def _count(db, column, *conditions) -> int:
    """조건에 맞는 줄을 센다."""
    return db.query(func.count(column)).filter(*conditions).scalar() or 0


def _percent(part: int, whole: int, when_none: float) -> float:
    """``whole`` 가운데 ``part`` 가 몇 퍼센트인지 셈한다. 한 건도 없으면 ``when_none`` 이다."""
    return round((part / whole * 100) if whole > 0 else when_none, 2)


def get_delivery_metrics(db) -> Dict[str, Any]:
    """지난 하루 동안 방으로 보낸 기록과 채널톡에서 받은 알림을 센다. 관리자가 연결 상태를 볼 때 쓴다."""
    yesterday = datetime.datetime.now() - datetime.timedelta(days=1)
    sent_lately = ChannelDeliveryLog.created_at >= yesterday
    received_lately = ChannelInboundEventLog.received_at >= yesterday

    total_count = _count(db, ChannelDeliveryLog.id, sent_lately)
    sent_count = _count(db, ChannelDeliveryLog.id, sent_lately, ChannelDeliveryLog.status == "sent")
    duplicate_count = _count(db, ChannelDeliveryLog.id, sent_lately, ChannelDeliveryLog.status == "ignored_duplicate")
    resend_count = _count(db, ChannelDeliveryLog.id, sent_lately, ChannelDeliveryLog.parent_delivery_id.isnot(None))
    inbound_total = _count(db, ChannelInboundEventLog.id, received_lately)
    inbound_parsed = _count(
        db, ChannelInboundEventLog.id, received_lately,
        ChannelInboundEventLog.status.in_(["parsed_and_enqueued", "completed"]),
    )

    return {
        "total_count_24h": total_count,
        "sent_count_24h": sent_count,
        "delivery_success_rate": _percent(sent_count, total_count, 100.0),
        "duplicate_rate": _percent(duplicate_count, total_count, 0.0),
        "resend_rate": _percent(resend_count, total_count, 0.0),
        "inbound_total_24h": inbound_total,
        "parse_success_rate": _percent(inbound_parsed, inbound_total, 100.0),
    }


def recent_delivery_logs(db, limit: int | None) -> list[ChannelDeliveryLog]:
    """방으로 보낸 기록을 새것부터 ``limit`` 개까지 읽는다."""
    return db.query(ChannelDeliveryLog).order_by(ChannelDeliveryLog.id.desc()).limit(limit).all()


def get_queue_backlog(db) -> int:
    """옛 방식으로 보내려다 끝내 나가지 못하고 남은 줄을 센다."""
    return (
        db.query(func.count(ChannelDeliveryLog.id))
        .filter(ChannelDeliveryLog.status.in_(["pending", "queue_enqueue_failed", "queue_unavailable"]))
        .scalar()
        or 0
    )


def check_legacy_only_success_after_cutover(db) -> int:
    """늘 0 이다. 직원이 누르는 보내기는 이 표에 줄을 남기지 않아 셀 것이 없고, 상태 답의 칸을 지키려고 남겨 둔다."""
    _ = db
    return 0
