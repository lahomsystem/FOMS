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
    """활성 (order_id, auto_key) task 를 typed ORM 으로 upsert 한다(caller tx·중복 0).

    Args:
        db: SQLAlchemy 세션(호출자 소유 — 내부 commit 하지 않는다).
        order_id: 부모 주문 id.
        auto_key: 자동 task 식별 key(``meta['auto_key']`` 로 저장).
        title: 신규 삽입 시 제목.
        owner_team/due_date/meta: upsert 값(기존 갱신은 non-null 만 반영).

    Returns:
        갱신된 기존 task id, 또는 신규 삽입이면 None.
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
    """structured_data 기반 자동 task spec 을 부모 주문에 typed upsert 한다(caller tx)."""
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
