"""단계가 바뀌면 저절로 생기는 할 일을 맞춘다."""

from __future__ import annotations

import datetime
import uuid
from typing import Any, Dict, List, Optional

from sqlalchemy.orm.attributes import flag_modified

from foms.areas.order_rules.service.auto_tasks import build_auto_tasks
from foms.areas.order_stage.queries.auto_tasks import _active_auto_tasks_by_key
from foms.services.datetime_kst import now_utc_naive
from models import OrderTask


def _refresh_task(
    task: OrderTask, owner_team: Optional[str], due_date: Optional[str], meta: Dict[str, Any],
) -> None:
    """있던 할 일을 새 값으로 고친다. 팀과 기한은 값이 있을 때만 바꾼다."""
    if owner_team is not None:
        task.owner_team = owner_team
    if due_date is not None:
        task.due_date = due_date
    task.meta = meta
    flag_modified(task, "meta")
    task.updated_at = now_utc_naive()


def _new_task(
    order_id: int, title: str, owner_team: Optional[str], due_date: Optional[str], meta: Dict[str, Any],
) -> OrderTask:
    """저절로 생기는 할 일 한 줄을 만든다."""
    now = now_utc_naive()
    return OrderTask(
        order_id=order_id,
        title=title,
        status="OPEN",
        owner_team=owner_team,
        owner_user_id=None,
        due_date=due_date,
        meta=meta,
        task_uuid=str(uuid.uuid4()),
        version=1,
        provenance="AUTO",
        created_at=now,
        updated_at=now,
    )


def ensure_auto_task(
    db,
    order_id: int,
    auto_key: str,
    title: str,
    owner_team: Optional[str],
    due_date: Optional[str],
    meta: Optional[Dict[str, Any]],
):
    """저절로 생기는 할 일을 맞춘다. 열린 것이 있으면 고치고 없으면 새로 만든다.

    Args:
        db: DB 세션. 커밋은 부르는 쪽 몫이다.
        order_id: 주문 번호.
        auto_key: 같은 할 일인지 가리는 이름. ``meta['auto_key']`` 에 저장한다.
        title: 새로 만들 때 쓰는 제목.
        owner_team/due_date/meta: 담을 값. 있던 할 일을 고칠 때는 None 이 아닌 것만 쓴다.

    Returns:
        고친 할 일의 번호. 새로 만들었으면 None.
    """
    existing = _active_auto_tasks_by_key(db, order_id).get(auto_key)

    meta_obj = dict(meta) if isinstance(meta, dict) else {}
    meta_obj.setdefault("auto_key", auto_key)

    if existing is not None:
        _refresh_task(existing, owner_team, due_date, meta_obj)
        return existing.id

    db.add(_new_task(order_id, title, owner_team, due_date, meta_obj))
    return None


def apply_auto_tasks(db, order_id: int, structured_data: Dict[str, Any], now: Optional[datetime.datetime] = None):
    """주문 내용을 보고 저절로 생기는 할 일을 맞춘다. 커밋은 부르는 쪽 몫이다."""
    specs: List[Any] = build_auto_tasks(structured_data or {}, now=now)
    for spec in specs:
        ensure_auto_task(
            db=db,
            order_id=order_id,
            auto_key=spec.auto_key,
            title=spec.title,
            owner_team=spec.owner_team,
            due_date=spec.due_date,
            meta=spec.meta,
        )
