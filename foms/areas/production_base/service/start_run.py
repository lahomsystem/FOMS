"""제작을 시작하거나 그 시작을 취소할 때 남기는 것(단계 기록 · 제작 회차 · 이벤트 · 감사)을 만든다."""

from __future__ import annotations

import copy
import uuid
from typing import Any, Optional

from sqlalchemy.orm.attributes import flag_modified

from foms.areas.production_base.schemas.start_run import STARTED_EVENT, VIA_PART_MARKS
from foms.services.audit_message_display import describe_order_action
from foms.services.datetime_kst import now_utc_naive
from foms.services.erp_sync_columns import sync_erp_flat_columns
from foms.services.orders.audit_order_context import order_audit_context
from models import OrderEvent, ProductionRun

#: 주문 쓰기 기록(``execute_order_mutation``)에 남는 정책 id. [제작 시작] 단추와 같다.
PRODUCTION_START_POLICY_ID = "STATE_PRODUCTION_START"

#: 단계 기록 글. 위는 [제작 시작] 단추, 아래는 도면 카드로 시작했을 때 쓴다.
START_NOTE = "제작 시작"
CARD_START_NOTE = "제작 시작 (도면 작업 시작)"

#: 주문 쓰기 기록에 남는 정책 id. [제작 시작 취소] 단추와 같다.
PRODUCTION_CANCEL_POLICY_ID = "STATE_PRODUCTION_CANCEL"
CANCELLED_EVENT = "PRODUCTION_CANCELLED"

#: 감사의 ``action`` 값. [제작 시작 취소] 단추와 같아 함께 찾을 수 있다.
START_CANCEL_AUDIT_ACTION = "PRODUCTION_START_CANCELED"

#: 단계 기록 글. 도면 카드로 시작한 제작(:data:`CARD_START_NOTE`)을 도면 카드에서 취소했을 때 쓴다.
CARD_CANCEL_NOTE = "제작 시작 취소 (도면 작업 시작 취소)"


def append_stage_history(sd: dict[str, Any], stage: str, note: str, user: Any) -> None:
    """``workflow.history`` 에 단계 기록 한 줄을 더하고 ``stage_updated_by`` 를 바꾼다. ``sd`` 를 바로 고친다.

    Args:
        sd: 부르는 쪽이 deepcopy 한 ``structured_data``.
        stage: 기록할 단계 코드.
        note: 기록 글.
        user: 누른 사람. 없으면 "Unknown" 으로 적는다.
    """
    wf = sd.setdefault("workflow", {})
    wf["stage_updated_by"] = user.name if user else "Unknown"
    updated_at = wf.get("stage_updated_at") or now_utc_naive().isoformat()
    history = wf.get("history") or []
    history.append({"stage": stage, "updated_at": updated_at,
                    "updated_by": wf["stage_updated_by"], "note": note})
    wf["history"] = history


def new_run_values(order_id: int, sd: dict[str, Any]) -> dict[str, Any]:
    """새로 여는 제작 회차(IN_PROGRESS) 한 줄의 값. 공정 칸과 불량 기록은 지금 값을 복사해 넣는다.

    Args:
        order_id: 주문 id.
        sd: 복사할 ``structured_data``. 읽기만 한다.
    """
    production = sd.get("production") if isinstance(sd.get("production"), dict) else {}
    steps = production.get("steps") if isinstance(production.get("steps"), list) else []
    defects = production.get("defects") if isinstance(production.get("defects"), list) else []
    return {"id": str(uuid.uuid4()), "order_id": int(order_id), "status": "IN_PROGRESS", "started_at": now_utc_naive(),
            "steps": copy.deepcopy(steps), "defects": copy.deepcopy(defects), "is_current": True}


def mint_current_production_run(db: Any, order_id: int, sd: dict[str, Any]) -> None:
    """지금 회차가 없으면 새로 연다. 이미 있으면 아무것도 하지 않으므로 여러 번 불러도 된다.

    Args:
        db: 주문 쓰기와 같은 트랜잭션의 세션.
        order_id: 주문 id.
        sd: 회차에 복사할 ``structured_data``. 읽기만 한다.
    """
    exists = (
        db.query(ProductionRun.id)
        .filter(ProductionRun.order_id == order_id, ProductionRun.is_current.is_(True))
        .first()
    )
    if exists is not None:
        return
    db.add(ProductionRun(**new_run_values(order_id, sd)))


def record_start_in_sd(order: Any, sd: dict[str, Any], user: Any, *, note: str) -> None:
    """제작을 시작하거나 그 시작을 취소한 것을 주문에 적는다. 주문 단계는 생산 그대로이고, 회차는 부르는 쪽이 따로 쓴다.

    Args:
        order: 잠근 주문.
        sd: 부르는 쪽이 deepcopy 해 고친 ``structured_data``. 여기서 주문에 다시 넣는다.
        user: 누른 사람.
        note: 단계 기록 글(:data:`START_NOTE` · :data:`CARD_START_NOTE` · :data:`CARD_CANCEL_NOTE`).
    """
    append_stage_history(sd, "PRODUCTION", note, user)
    order.structured_data = sd
    flag_modified(order, "structured_data")
    sync_erp_flat_columns(order, sd)


def start_run_in_sd(db: Any, order: Any, sd: dict[str, Any], user: Any, *, note: str) -> None:
    """주문 하나의 제작 시작을 주문에 적고 회차를 연다. 둘은 같은 트랜잭션에서 쓴다."""
    record_start_in_sd(order, sd, user, note=note)
    mint_current_production_run(db, order.id, sd)


def started_event_values(order_id: int, user_id: Optional[int], *, via: Optional[str] = None) -> dict[str, Any]:
    """``PRODUCTION_STARTED`` 이벤트 한 줄의 값. ``via`` 는 도면 카드로 시작했을 때만 넘긴다.

    공정 칸 이벤트(``part_steps_sync.step_event_rows``)와 칸이 같아야 INSERT 한 번에 함께 넣을 수 있다.
    """
    payload: dict[str, Any] = {
        "domain": "PRODUCTION_DOMAIN", "action": STARTED_EVENT,
        "target": "production_run", "from": "PRODUCTION", "to": "PRODUCTION",
        "run_started": True, "change_method": "API",
    }
    if via:
        payload["via"] = via
    return {"order_id": int(order_id), "event_type": STARTED_EVENT, "payload": payload, "created_by_user_id": user_id,
            "created_at": now_utc_naive()}


def started_event(order_id: int, user_id: Optional[int], *, via: Optional[str] = None) -> OrderEvent:
    """``PRODUCTION_STARTED`` 이벤트 객체. [제작 시작] 단추가 쓴다."""
    return OrderEvent(**started_event_values(order_id, user_id, via=via))


def card_start_audit_values(order: Any, user: Any) -> dict[str, Any]:
    """도면 카드로 제작을 시작한 감사 한 줄의 값. [제작 시작] 단추와 ``action`` 이 같아 함께 찾을 수 있다."""
    context = order_audit_context(order)
    message = describe_order_action(order_id=order.id, action=STARTED_EVENT, note="도면 작업 시작", **context)
    return {"user_id": getattr(user, "id", None), "action": STARTED_EVENT, "target_type": "order",
            "target_id": int(order.id), "message": message, "detail": {"via": VIA_PART_MARKS, **context}}


def cancelled_event_values(order_id: int, user_id: Optional[int], *, run_id: Any, reason: str = "",
                           rework_cleared: bool = False, hold_released: bool = False,
                           via: Optional[str] = None) -> dict[str, Any]:
    """``PRODUCTION_CANCELLED`` 이벤트 한 줄의 값. ``run_id`` 는 닫은 회차이고, ``via`` 는 도면 카드에서 취소했을 때만 넘긴다.

    :func:`started_event_values` 와 칸이 같아야 다른 이벤트와 INSERT 한 번에 함께 넣을 수 있다.
    """
    payload: dict[str, Any] = {
        "domain": "PRODUCTION_DOMAIN", "action": CANCELLED_EVENT,
        "reason": reason, "rework_cleared": rework_cleared, "hold_released": hold_released,
        "run_id": run_id,
    }
    if via:
        payload["via"] = via
    return {"order_id": int(order_id), "event_type": CANCELLED_EVENT, "payload": payload, "created_by_user_id": user_id,
            "created_at": now_utc_naive()}


def card_cancel_audit_values(order: Any, user: Any) -> dict[str, Any]:
    """도면 카드에서 제작 시작이 취소된 감사 한 줄의 값. [제작 시작 취소] 단추와 ``action`` 이 같아 함께 찾을 수 있다."""
    context = order_audit_context(order)
    message = describe_order_action(order_id=order.id, action=START_CANCEL_AUDIT_ACTION, note="도면 작업 시작 취소", **context)
    return {"user_id": getattr(user, "id", None), "action": START_CANCEL_AUDIT_ACTION, "target_type": "order",
            "target_id": int(order.id), "message": message, "detail": {"via": VIA_PART_MARKS, **context}}
