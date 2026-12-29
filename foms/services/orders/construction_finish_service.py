"""시공 끝 = 최종 완료 정본 (2026-12-14 사장님 "workflow >cs 확인은 빼자 / 시공팀이 완료 하면 완료").

시공팀이 [시공 완료]를 누르면 주문은 CS 단계를 거치지 않고 바로 ``COMPLETED`` 로 간다. 지방 주문
(``REGIONAL_COMPLETE``)처럼 CS 단계와 CS 승인은 건너뛰고, 보류 · 열린 AS 만 본다(질문 창 답 — "보류 중이거나
AS가 열려 있는 주문은 완료로 넘어가지 않는다").

* ``CONSTRUCTION_COMPLETE`` 명령(시공 → 완료)을 이 모듈이 등록한다. 서비스 층(AS 접수 · AS 닫힘 · 정리
  스크립트)도 같은 명령을 써야 해서 api 층에서 옮겨 왔다(층 래칫 — services 는 api 를 못 부른다).
* :func:`close_main_flow` — 시공 · CS 에 머문 주문을 사진 · 서명 · CS 승인 없이 완료로 닫는다. AS 접수(시공 끝 +
  AS 접수), AS 닫힘(옛 CS 주문 정리), 남은 CS 주문 정리 스크립트가 같이 쓴다. 차수 닫기 · 진행 기록 · 평면 칸 ·
  감사는 CS 완료와 같은 :func:`apply_cs_complete_side_effects` 로 남긴다.

``session.commit()`` 은 부르는 쪽 몫이다(REV-00 규약).
"""
from __future__ import annotations

import datetime
from typing import Any, Optional

from flask import jsonify

from foms.services.datetime_kst import get_today_kst
from foms.services.order_hold.access import enabled as asks_before_moving
from foms.services.order_hold.gate import is_held
from foms.services.orders.construction_dates import all_construction_dates
from foms.services.orders.cs_complete_service import (
    apply_cs_complete_side_effects,
    request_hash,
    scope_hash,
)
from foms.services.orders.items_construction_gate import items_gate_blocks
from foms.services.orders.order_transition_service import (
    COMMAND_REGISTRY,
    TransitionCommand,
    TransitionError,
    transition_order,
)
from foms.services.orders.remake_state import remake_open
from foms.services.orders.revision import RevisionError
from foms.services.orders.state_axes import AXIS_MAIN, read_as_status, read_hold, read_main_stage
from models import Order

POLICY_CONSTRUCTION_COMPLETE = "STATE_CONSTRUCTION_COMPLETE"

#: 완료로 닫을 수 있는 본 흐름 단계 — 시공 중이거나, 옛 규칙으로 CS 에 남은 주문.
CLOSABLE_STAGES = ("CONSTRUCTION", "CS")

#: 열린 AS 상태(cs/complete 의 AS_ACTIVE 게이트와 같은 잣대).
OPEN_AS_STATUSES = ("RECEIVED", "IN_PROGRESS")

# 시공 완료 = main CONSTRUCTION→COMPLETED. policy_id 는 옛 문자열 그대로라 영수증 · 멱등 이력이 이어진다.
COMMAND_REGISTRY.setdefault(
    "CONSTRUCTION_COMPLETE",
    TransitionCommand(
        command_id="CONSTRUCTION_COMPLETE",
        policy_id=POLICY_CONSTRUCTION_COMPLETE,
        axis=AXIS_MAIN,
        from_values=("CONSTRUCTION",),
        to_values=("COMPLETED",),
        event_type="CONSTRUCTION_COMPLETED",
        effect_type="STAGE_NOTIFICATION",
    ),
)

#: 시공 완료를 막는 업무 게이트 글. 코드는 관리자 뚫기 화면(foms-admin-override.js)의 재시도 목록과 같은 글자다.
FINISH_GATE_MESSAGES = {
    "HOLD_ACTIVE": "보류 중인 주문은 완료할 수 없습니다. 보류를 먼저 풀어 주세요.",
    "AS_ACTIVE": "AS가 아직 열려 있습니다. AS를 끝내면 완료됩니다.",
}


def finish_gate_code(order: Any) -> Optional[str]:
    """시공 완료 업무 게이트 — 막히면 코드(보류 → AS 순서), 통과면 None.

    주문 보류 기능을 켰으면 보류로는 막지 않는다. 완료로 넘기기 바로 앞에서 전이 엔진이 묻는다.

    Args:
        order: 대상 주문(추가 조회 없음).

    Returns:
        ``"HOLD_ACTIVE"`` · ``"AS_ACTIVE"`` 또는 None.
    """
    if read_hold(order) == "HELD" and not asks_before_moving():
        return "HOLD_ACTIVE"
    if read_as_status(order) in OPEN_AS_STATUSES:
        return "AS_ACTIVE"
    return None


def finish_gate_response(code: str):
    """게이트 코드를 409 JSON 응답으로 바꾼다(``{success, code, message, error}``)."""
    message = FINISH_GATE_MESSAGES[code]
    return jsonify({"success": False, "code": code, "message": message, "error": message}), 409


def can_close_main_flow(order: Any) -> bool:
    """지금 이 주문을 완료로 닫을 수 있는가 — :func:`close_main_flow` 가 닫지 않는 경우를 한곳에서 판정한다."""
    stage = read_main_stage(order)
    if stage not in CLOSABLE_STAGES or read_hold(order) == "HELD":
        return False
    if asks_before_moving() and is_held(order):  # 공장 보류만 켜진 옛 주문. 물어볼 수 없는 길이라 닫지 않는다
        return False
    if read_as_status(order) in OPEN_AS_STATUSES:
        return False
    if remake_open(order):   # 재시공이 열려 있으면 재방문 [시공 완료]만 닫는다(설계서 2026-12-16 §5)
        return False
    return not items_gate_blocks(order.structured_data, "COMPLETED", current=stage)


def asks_finish_on_as_register(order: Any, today: Optional[datetime.date] = None) -> bool:
    """사무실 AS 접수 때 "시공 완료로 처리할까요?"를 물을 주문인가(사장님 2026-12-24).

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

    시공팀 접수는 늘, 사무실 접수는 확인 창에서 [네, 시공 끝났어요]를 골랐을 때만 부른다(2026-12-24).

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


__all__ = [
    "AS_REGISTER_CLOSE_NOTE",
    "CLOSABLE_STAGES",
    "asks_finish_on_as_register",
    "can_close_main_flow",
    "close_before_as_register",
    "FINISH_GATE_MESSAGES",
    "POLICY_CONSTRUCTION_COMPLETE",
    "close_main_flow",
    "finish_gate_code",
    "finish_gate_response",
]
