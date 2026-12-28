"""표시가 바뀐 주문의 공정 칸을 맞추고, 필요하면 제작을 시작하거나 그 시작을 되돌린다."""

from __future__ import annotations

import copy
import datetime
import hashlib
import json
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import insert
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.production_base.queries.part_steps_sync import (
    step_change_body,
    step_event_rows,
)
from foms.areas.production_base.schemas.start_run import VIA_PART_MARKS
from foms.areas.production_base.service.part_constants import PRODUCTION_PART_LABELS
from foms.areas.production_base.service.part_mark_notes import actor_name
from foms.areas.production_base.service.part_steps_sync import (
    apply_part_step_changes,
    plan_part_step_changes,
)
from foms.areas.production_base.service.start_run import (
    CARD_START_NOTE,
    PRODUCTION_START_POLICY_ID,
    card_start_audit_values,
    new_run_values,
    record_start_in_sd,
    started_event_values,
)
from foms.core.order_doc import execute_order_mutation
from models import Order, OrderEvent, ProductionRun, SecurityLog

#: 공정 칸을 카드에 맞춰 바꿀 때의 정책 id. 손으로 체크하는 공정 API 와 같다.
STEP_SYNC_POLICY_ID = "PRODUCTION_STEP_CHECK"


@dataclass(frozen=True)
class StepSync:
    """표시에 공정 칸을 맞추는 일 하나.

    ``marks`` 는 이번 쓰기를 반영한 주문별 표시 줄, ``parts`` 는 맞출 공정(누른 공정), ``starting`` 은 제작을 시작할 주문 id 로
    잠근 뒤 회차가 없는 것을 확인한 것이다. ``cleared`` 는 완료 줄이 미정이 된 공정, ``closing`` 은 제작 시작을 되돌릴 계획이다.
    """

    marks: dict[int, list[Any]]
    user: Any
    parts: tuple[str, ...]
    starting: set[int]
    cleared: tuple[str, ...] = ()
    closing: Any = None

    def plan(self, order_id: int, sd: Any) -> list[Any]:
        """이 주문에서 바꿀 공정 칸."""
        return plan_part_step_changes(sd, self.marks.get(order_id, []), self.parts, self.cleared)

    @property
    def policy_id(self) -> str:
        """제작이 시작되면 시작 정책, 시작을 되돌리면 그 계획의 정책, 아니면 공정 API 와 같은 정책."""
        if self.starting:
            return PRODUCTION_START_POLICY_ID
        return self.closing.policy_id if self.closing else STEP_SYNC_POLICY_ID


@dataclass
class _Rows:
    """주문을 고치며 모은 것. 표마다 INSERT 한 번으로 쓴다(주문 수와 무관)."""

    events: list[dict[str, Any]] = field(default_factory=list)
    runs: list[dict[str, Any]] = field(default_factory=list)
    audits: list[dict[str, Any]] = field(default_factory=list)
    steps: list[dict[str, Any]] = field(default_factory=list)
    started: list[int] = field(default_factory=list)

    def save(self, db: Any) -> None:
        """모은 회차 · 이벤트 · 감사 줄을 쓴다."""
        for table, rows in ((ProductionRun, self.runs), (OrderEvent, self.events), (SecurityLog, self.audits)):
            if rows:
                db.execute(insert(table), rows)


def step_note(changes: list[dict[str, Any]]) -> str:
    """감사 글 뒤에 붙는 " · 공정 재단 켬". 바뀐 칸이 없으면 빈 글."""
    words = [f"{PRODUCTION_PART_LABELS.get(c['key'], c['key'])} {'켬' if c['done'] else '끔'}" for c in changes]
    return f" · 공정 {', '.join(words)}" if words else ""


def _change_order(order: Order, sync: StepSync, at_iso: str, rows: _Rows) -> None:
    """잠근 주문 하나의 공정 칸을 고치고, 함께 쓸 줄을 모은다."""
    order_id, user = int(order.id), sync.user
    # 막힘 · 도면 · 단계를 읽는 곳이 모두 사전이 아닌 문서를 빈 것으로 보니 여기서도 똑같이 본다
    sd = copy.deepcopy(order.structured_data if isinstance(order.structured_data, dict) else {})
    changes = sync.plan(order_id, sd)
    apply_part_step_changes(sd, changes, at_iso=at_iso)
    rows.events += step_event_rows(order_id, changes, actor_user_id=user.id, actor_name=actor_name(user))
    rows.steps.extend(step_change_body(order_id, change) for change in changes)
    if order_id in sync.starting:  # 회차가 없는 것은 잠근 채 확인했다. 겹쳐도 부분 유일 색인이 막는다
        record_start_in_sd(order, sd, user, note=CARD_START_NOTE)
        rows.runs.append(new_run_values(order_id, sd))
        rows.events.append(started_event_values(order_id, user.id, via=VIA_PART_MARKS))
        rows.audits.append(card_start_audit_values(order, user))
        rows.started.append(order_id)
    elif sync.closing:  # 표시가 모두 미정이면 도면이 시작한 회차를 닫는다
        sync.closing.apply(order, sd, user, rows.events, rows.audits)
    order.structured_data = sd
    flag_modified(order, "structured_data")


def apply_order_changes(db: Any, orders: list[Order], sync: StepSync) -> tuple[list[dict[str, Any]], list[int]]:
    """이미 잠근 주문들의 공정 칸을 맞추고, 필요하면 제작을 시작한다.

    ``execute_order_mutation`` 을 한 번만 불러 주문마다 버전이 한 번만 오른다. 바꿀 것이 없으면 DB 도 버전도 건드리지 않는다.

    Returns:
        (바뀐 공정 칸 ``[{order_id, key, done}]``, 제작이 시작된 주문 id).
    """
    changed = sorted({int(o.id) for o in orders if int(o.id) in sync.starting or sync.closing
                      or sync.plan(int(o.id), o.structured_data)})
    if not changed:
        return [], []
    rows = _Rows()

    def _mutate(sess: Any, locked: list[Order]) -> dict[int, list[str]]:
        at_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
        for order in locked:
            _change_order(order, sync, at_iso, rows)
        rows.save(sess)
        return {int(o.id): ["ORDERS_INDEX", f"ORDER_DETAIL:{o.id}"] for o in locked}

    policy = sync.policy_id
    scope = hashlib.sha256(f"{policy}:part_marks:{changed}".encode()).hexdigest()
    body = json.dumps({"orders": changed, "user": sync.user.id, "start": sorted(sync.starting)}, sort_keys=True)
    execute_order_mutation(db, actor_user_id=sync.user.id, policy_id=policy, order_ids=changed, scope_hash=scope,
                           request_hash=hashlib.sha256(body.encode()).hexdigest(), mutation=_mutate)
    return rows.steps, rows.started
