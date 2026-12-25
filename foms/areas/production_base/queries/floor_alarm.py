"""새 알람을 합칠 앞 알람을 찾는다."""

from __future__ import annotations

from typing import Any

from foms.areas.production_base.queries import floor_alarm_text as T
from foms.areas.production_base.schemas import floor_alarm_reads
from foms.areas.production_base.service import floor_alarm_reads as rules


def _merge_target(reads: rules.Reads, order_id: Any, actor_id: Any, alarm: floor_alarm_reads.Alarm) -> Any:
    """합칠 앞 알람 — 60초 안에 같은 사람이 같은 주문으로 같은 사람에게 보낸, 아직 안 누른 같은 종류의 알람. 없으면 None."""
    if alarm.render is None or order_id is None:
        return None
    head = T.merge_head(alarm.title)
    for notif, state in reversed(reads.recent(int(order_id))):
        if (notif.notification_type == alarm.ntype and state.user_id == alarm.user_id and state.ack_at is None
                and state.archived_at is None and notif.created_by_user_id == actor_id and T.merge_head(notif.title) == head
                and (reads.now - notif.created_at).total_seconds() <= rules.MERGE_SECONDS):
            return notif
    return None
