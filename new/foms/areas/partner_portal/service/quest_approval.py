"""협력사가 단계를 끝냈다고 표시하고 다음 단계로 보내는 일.

도면 요청(실측 끝)과 도면 승인(이대로 제작)이 함께 쓴다.
"""

from __future__ import annotations

import datetime
import hashlib
import json
from typing import Any

from sqlalchemy.orm.attributes import flag_modified

from foms.services.erp_policy import STAGE_NAME_TO_CODE, create_quest_from_template
from foms.services.erp_sync_columns import sync_erp_flat_columns
from foms.services.orders.quest_transition_service import (
    advance_stage_on_quest_completion,
    find_stage_quest_for_approve,
)
from models import OrderEvent

SOURCE_SCREEN = "partner_portal"


def partner_approver(user: Any) -> str:
    """승인한 사람 자리에 적는 이름."""
    return f"{user.name} (협력사)"


def approve_stage_quest(sd: dict[str, Any], stage_code: str, user: Any, now: datetime.datetime) -> bool:
    """지금 단계의 할 일을 협력사 이름으로 승인하고 끝낸다. ``sd`` 를 제자리에서 고친다.

    할 일이 없으면 틀로 만든다. 틀도 없으면 아무것도 바꾸지 않고 ``False``.
    """
    stage_name = {v: k for k, v in STAGE_NAME_TO_CODE.items()}.get(stage_code, stage_code)
    quest, index = find_stage_quest_for_approve(sd, stage_name, stage_code)
    if quest is None:
        quest = create_quest_from_template(stage_name, "", sd)
        if quest is None:
            return False
        sd.setdefault("quests", []).append(quest)
        index = len(sd["quests"]) - 1
    stamp = now.isoformat()
    quest = dict(quest)
    quest["assignee_approval"] = {
        "approved": True,
        "approved_by": user.id,
        "approved_by_name": partner_approver(user),
        "approved_at": stamp,
    }
    quest["status"] = "COMPLETED"
    quest["completed_at"] = stamp
    quest["updated_at"] = stamp
    sd["quests"][index] = quest
    return True


def record_quest_approval(db, order: Any, user: Any, stage_code: str, reason: str) -> None:
    """승인했다는 주문 이력 한 줄."""
    db.add(OrderEvent(
        order_id=order.id,
        event_type="QUEST_APPROVAL_CHANGED",
        payload={
            "domain": "SALES_DOMAIN",
            "action": "QUEST_ASSIGNEE_APPROVED",
            "target": "quest.assignee_approval",
            "stage": stage_code,
            "before": "not_approved",
            "after": "approved",
            "change_method": "API",
            "source_screen": SOURCE_SCREEN,
            "reason": reason,
            "is_override": False,
            "override_reason": None,
        },
        created_by_user_id=user.id,
    ))


def store_order_doc(order: Any, sd: dict[str, Any], now: datetime.datetime) -> None:
    """고친 주문 문서를 다시 넣고 평면 칸을 맞춘다."""
    order.structured_data = sd
    flag_modified(order, "structured_data")
    order.updated_at = now
    sync_erp_flat_columns(order, sd)


def advance_after_approval(db, order: Any, user: Any, *, command: str, body: dict[str, Any], reason: str,
                           now: datetime.datetime, idempotency_key: str | None = None) -> Any:
    """승인이 끝난 주문을 다음 단계로 보낸다."""
    return advance_stage_on_quest_completion(
        db,
        order_id=order.id,
        actor_user_id=user.id,
        scope_hash=hashlib.sha256(f"{command}:{order.id}".encode("utf-8")).hexdigest(),
        request_hash=hashlib.sha256(json.dumps(body, sort_keys=True).encode("utf-8")).hexdigest(),
        idempotency_key=idempotency_key,
        reason=reason,
        source_screen=SOURCE_SCREEN,
        now=now,
    )
