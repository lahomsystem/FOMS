"""floor_alarm.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

from typing import Any

from foms.services.production import floor_alarm_rules as rules, floor_alarm_text as T


def _merge_target(reads: rules.Reads, order_id: Any, actor_id: Any, alarm: rules.Alarm) -> Any:
    """60초 안 · 같은 주문 · 같은 종류 · 같은 준 사람 · 같은 받는 사람 · 안 누른 알람(제목 앞머리가 같은 것) — 없으면 None."""
    if alarm.render is None or order_id is None:
        return None
    head = T.merge_head(alarm.title)
    for notif, state in reversed(reads.recent(int(order_id))):
        if (notif.notification_type == alarm.ntype and state.user_id == alarm.user_id and state.ack_at is None
                and state.archived_at is None and notif.created_by_user_id == actor_id and T.merge_head(notif.title) == head
                and (reads.now - notif.created_at).total_seconds() <= rules.MERGE_SECONDS):
            return notif
    return None
