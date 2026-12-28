"""지방 주문 체크 칸 하나를 켜고 기록을 남긴다."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from foms.services.orders.order_field_change_writer import record_field_changes
from models import OrderEvent

__all__ = [
    "REGIONAL_CHECKLIST_EVENT",
    "mark_checklist_flag",
]

#: 체크 칸을 바꿨을 때 남기는 OrderEvent 종류. 체크 칸을 고치는 화면은 모두 이 값을 써야 기록이 한데 모인다.
REGIONAL_CHECKLIST_EVENT = "REGIONAL_CHECKLIST_UPDATED"


def mark_checklist_flag(
    session: Session,
    order: Any,
    field: str,
    value: bool,
    *,
    actor_user_id: Any,
    change_set_id: str,
) -> bool:
    """체크 칸 하나를 켜거나 끄고, 이벤트와 바뀐 기록을 함께 남긴다.

    바뀌기 전 값은 ``setattr`` **전에** 읽는다. 옛 주문은 칸이 NULL 일 수 있는데, 이것도
    '체크 안 됨'으로 본다. 따로 보면 NULL 에서 False 로 저장한 것까지 바뀐 기록으로 남아
    진짜로 바꾼 기록이 묻힌다.

    Args:
        session: 부르는 쪽의 세션(여기서 커밋하지 않는다).
        order: 고칠 ``Order``. 지방 · 자가실측 주문인지는 **부르는 쪽이** 확인한다.
        field: 체크 칸의 컬럼 이름(예: ``measurement_completed``).
        value: 넣을 값.
        actor_user_id: 바꾼 사람의 user id. 이벤트와 바뀐 기록에 적는다.
        change_set_id: 접속 기록(``security_logs.detail['change_set']``)과 바뀐 기록을 잇는 값.
            부르는 쪽이 ``log_access`` 에도 같은 값을 넣어야 기록 화면에서 둘이 이어진다.

    Returns:
        값이 바뀌었으면 True, 그대로면 False(바뀐 기록을 남기지 않는다).
    """
    before_flag = bool(getattr(order, field, None))
    setattr(order, field, value)
    session.add(OrderEvent(
        order_id=order.id,
        event_type=REGIONAL_CHECKLIST_EVENT,
        payload={"field": field, "value": value},
        created_by_user_id=actor_user_id,
    ))
    if before_flag == value:
        # 값이 그대로면 바뀐 기록을 남기지 않는다.
        return False
    record_field_changes(
        session,
        # path 에는 칸 이름만 적는다.
        [{"path": field, "before": before_flag, "after": value, "op": "set"}],
        order_id=order.id,
        actor_user_id=actor_user_id,
        change_set_id=change_set_id,
    )
    return True
