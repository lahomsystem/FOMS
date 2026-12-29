"""시공 완료 처리."""

from __future__ import annotations

import datetime
from typing import Any, Optional

from foms.areas.order_rules.service.construction_dates import all_construction_dates
from foms.areas.order_rules.service.cs_complete import apply_cs_complete_side_effects, request_hash, scope_hash
from foms.areas.order_rules.service.items_construction_gate import items_gate_blocks
from foms.areas.order_rules.service.mutation import RevisionError
from foms.areas.order_rules.service.state_axes import read_hold, read_main_stage
from foms.areas.order_rules.service.transition import transition_order
from foms.areas.order_rules.service.transition_commands import TransitionError
from foms.services.datetime_kst import get_today_kst
from foms.services.order_hold.access import enabled as asks_before_moving
from foms.services.order_hold.gate import is_held
from foms.services.orders.remake_state import remake_open
from foms.services.orders.state_axes import read_as_status
from models import Order

POLICY_CONSTRUCTION_COMPLETE = "STATE_CONSTRUCTION_COMPLETE"

#: 완료로 닫을 수 있는 본 흐름 단계 — 시공 중이거나, 옛 규칙으로 CS 에 남은 주문.
CLOSABLE_STAGES = ("CONSTRUCTION", "CS")

#: AS 가 아직 끝나지 않은 상태. CS 완료를 막는 AS_ACTIVE 와 같게 본다.
OPEN_AS_STATUSES = ("RECEIVED", "IN_PROGRESS")

#: 시공 완료를 막을 때의 글. 코드 이름은 화면의 관리자 넘기기(foms-admin-override.js)에 있는 것과 같아야 한다.
FINISH_GATE_MESSAGES = {
    "HOLD_ACTIVE": "보류 중인 주문은 완료할 수 없습니다. 보류를 먼저 풀어 주세요.",
    "AS_ACTIVE": "AS가 아직 열려 있습니다. AS를 끝내면 완료됩니다.",
}


def finish_gate_code(order: Any) -> Optional[str]:
    """시공 완료를 막아야 하면 그 코드, 아니면 None. 보류를 먼저 보고 AS 를 본다.

    주문 보류 기능을 켰으면 보류로는 막지 않는다. 완료로 넘기기 바로 앞에서 묻는다.

    :param order: 주문. DB 를 더 읽지 않는다.
    :return: ``"HOLD_ACTIVE"`` · ``"AS_ACTIVE"`` 또는 None.
    """
    if read_hold(order) == "HELD" and not asks_before_moving():
        return "HOLD_ACTIVE"
    if read_as_status(order) in OPEN_AS_STATUSES:
        return "AS_ACTIVE"
    return None


def finish_gate_response(code: str) -> tuple[dict[str, Any], int]:
    """막은 코드를 답 ``(본문, 409)`` 로 바꾼다(본문은 ``{success, code, message, error}``)."""
    message = FINISH_GATE_MESSAGES[code]
    return {"success": False, "code": code, "message": message, "error": message}, 409


def can_close_main_flow(order: Any) -> bool:
    """지금 이 주문을 완료로 닫을 수 있는가 — :func:`close_main_flow` 가 닫지 않는 경우를 한곳에서 판정한다."""
    stage = read_main_stage(order)
    if stage not in CLOSABLE_STAGES or read_hold(order) == "HELD":
        return False
    if asks_before_moving() and is_held(order):  # 공장 보류만 켜진 옛 주문. 물어볼 수 없는 길이라 닫지 않는다
        return False
    if read_as_status(order) in OPEN_AS_STATUSES:
        return False
    if remake_open(order):   # 재시공이 열려 있으면 재방문 [시공 완료]만 닫는다
        return False
    return not items_gate_blocks(order.structured_data, "COMPLETED", current=stage)


def asks_finish_on_as_register(order: Any, today: Optional[datetime.date] = None) -> bool:
    """사무실 AS 접수 때 "시공 완료로 처리할까요?"를 물을 주문인가.

    단계는 시공인데 시공일이 모두 지났고(오늘 시공은 묻지 않는다) 지금 완료로 닫을 수 있는 주문만이다.
    시공일이 안 적힌 주문은 끝났는지 알 길이 없어 묻지 않는다.
    """
    if read_main_stage(order) != "CONSTRUCTION" or not can_close_main_flow(order):
        return False
    dates = all_construction_dates(order.structured_data)
    return bool(dates) and dates[-1] < (today or get_today_kst()).isoformat()


def close_main_flow(
    db: Any,
    order: Any,
    *,
    actor_user: Any,
    actor_user_id: int,
    note: str,
) -> bool:
    """시공 · CS 에 머문 주문을 완료로 닫는다(사진 · 서명 · CS 승인 없이). 닫았으면 True.

    닫지 않고 False 를 돌려주는 경우: 단계가 시공 · CS 가 아니다, 보류 중이다, AS 가 열려 있다, 재시공이 열려 있다, 나눠 시공하는
    주문에 아직 안 끝난 제품이 남았다(시공이 실제로 안 끝났다 — 단계는 그대로 둔다). AS 접수 경로는 새 AS 를
    열기 **전에** 부르므로 여기서 막히는 AS 는 이미 열려 있던 건뿐이다.

    Args:
        db: 호출자 세션(커밋은 호출자 몫).
        order: 대상 주문.
        actor_user: 처리한 사람(이름을 진행 기록 · 차수에 남긴다, None 가능).
        actor_user_id: 처리한 사람 id(전이 영수증 · 이벤트 작성자).
        note: 진행 기록 · 감사에 남길 한 줄(예 "시공 끝 + AS 접수 -> 최종 완료").

    Returns:
        완료로 닫았으면 True.
    """
    if not can_close_main_flow(order):
        return False
    stage = read_main_stage(order)
    command_id = "CONSTRUCTION_COMPLETE" if stage == "CONSTRUCTION" else "CS_COMPLETE"
    transition_order(
        db, command_id=command_id, order_id=order.id, actor_user_id=actor_user_id,
        expected_from=stage, target_value="COMPLETED",
        scope_hash=scope_hash(command_id, order.id), request_hash=request_hash({"note": note}),
    )
    apply_cs_complete_side_effects(db, order, actor_user, actor_user_id, note=note)
    # 뒤따르는 잠금 조회(AS 접수의 execute_order_mutation 등)가 행을 다시 채워도 방금 쓴 값이 남도록 내려 보낸다.
    db.flush()
    return True


#: AS 접수 앞 시공 끝 처리의 진행 기록 글.
AS_REGISTER_CLOSE_NOTE = "시공 끝 + AS 접수 -> 최종 완료"


def close_before_as_register(db: Any, order_id: int, actor_user: Any) -> bool:
    """AS 접수 앞 — 시공 · CS 에 머문 주문이면 시공 끝 처리부터 한다(질문 창 답 "시공 끝 + AS 접수").

    시공팀 접수는 늘, 사무실 접수는 확인 창에서 [네, 시공 끝났어요]를 골랐을 때만 부른다.

    보류 중 · 이미 완료 · 이미 열린 AS · 남은 제품이 있으면 아무것도 안 하고 False(단계 그대로, AS 만 열린다).
    전이가 거절되면(초안 · 단계 경합) 되돌리고 False — AS 접수 자체는 막지 않는다.

    Args:
        db: 요청 세션(커밋은 AS 접수 본체가 한다).
        order_id: 대상 주문.
        actor_user: 접수한 사람.

    Returns:
        완료로 닫았으면 True.
    """
    order = db.get(Order, order_id)
    if order is None or order.status == "DELETED" or order.deleted_at is not None or actor_user is None:
        return False
    try:
        return close_main_flow(db, order, actor_user=actor_user, actor_user_id=actor_user.id,
                               note=AS_REGISTER_CLOSE_NOTE)
    except (TransitionError, RevisionError):
        db.rollback()
        return False
