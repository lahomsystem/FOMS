"""단계가 바뀌면 저절로 생기는 할 일을 맞춘다 — DB 를 읽고 쓰는 곳."""

from __future__ import annotations

from typing import Any, Dict, Optional

from models import OrderTask

#: 자동 upsert dedup 대상 status(auto_key 불변식은 활성 task 만 본다 — audit 과 동일).
_ACTIVE_STATUSES = ("OPEN", "IN_PROGRESS")


def _meta_auto_key(meta: Any) -> Optional[str]:
    """``meta['auto_key']`` 를 비어있지 않은 문자열로 반환(없으면 None)."""
    if not isinstance(meta, dict):
        return None
    raw = meta.get("auto_key")
    if raw is None:
        return None
    text = str(raw).strip()
    return text or None


def _active_auto_tasks_by_key(db, order_id: int) -> Dict[str, OrderTask]:
    """주문의 활성 auto task 를 ``auto_key -> OrderTask`` 로 색인한다(typed ORM, 배치 1쿼리).

    같은 key 가 여럿이면(backfill 이 quarantine 한 legacy collision) id 가 가장 작은
    것만 대표로 잡아 upsert 대상을 결정적으로 만든다(auto_key 중복 0 유지).
    """
    rows = (
        db.query(OrderTask)
        .filter(OrderTask.order_id == order_id, OrderTask.status.in_(_ACTIVE_STATUSES))
        .order_by(OrderTask.id.asc())
        .all()
    )
    by_key: Dict[str, OrderTask] = {}
    for task in rows:
        key = _meta_auto_key(task.meta)
        if key and key not in by_key:
            by_key[key] = task
    return by_key
