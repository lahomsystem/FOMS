"""단계가 바뀌면 저절로 생기는 할 일을 맞춘다 — DB 를 읽고 쓰는 곳."""

from __future__ import annotations

from typing import Any, Dict, Optional

from models import OrderTask

#: 아직 끝나지 않은 할 일의 상태. 이름이 겹치는지는 이것들끼리만 본다.
_ACTIVE_STATUSES = ("OPEN", "IN_PROGRESS")


def _meta_auto_key(meta: Any) -> Optional[str]:
    """``meta['auto_key']`` 의 글자. 없거나 비었으면 None."""
    if not isinstance(meta, dict):
        return None
    raw = meta.get("auto_key")
    if raw is None:
        return None
    text = str(raw).strip()
    return text or None


def _active_auto_tasks_by_key(db, order_id: int) -> Dict[str, OrderTask]:
    """주문에서 아직 끝나지 않은 자동 할 일을 ``auto_key`` 별로 준다. 한 번에 읽는다.

    예전 자료에는 같은 이름이 여럿 있을 수 있다. 그때는 번호가 가장 작은 것 하나만 준다.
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
