"""할 일이 끝나면 다음 단계로 넘긴다."""

from __future__ import annotations

import copy
import datetime
from typing import Any, Dict, Optional, Tuple

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.order_rules.service.policy_constants import STAGE_LABELS, STAGE_NAME_TO_CODE
from foms.areas.order_rules.service.policy_data import get_stage
from foms.areas.order_rules.service.quest_policy import check_quest_approvals_complete, create_quest_from_template
from foms.areas.order_rules.service.transition import TransitionResult, transition_order
# 옛 코드와 함께 도는 동안 예외 클래스가 두 벌이면 except 가 못 잡는다. 그래서 옛 모듈의 것을 그대로 쓴다.
from foms.services.orders.quest_transition_service import (
    OrderNotFoundError,
    QuestIncompleteError,
    StandaloneStageAdvanceError,
)
from models import Order


# 지금 단계 → (단계를 옮기는 명령, 지금 단계, 다음 단계, 다음 단계의 할 일을 만드는지).
# RECEIVED · MEASURE · CONFIRM 의 마지막 승인만 단계를 옮긴다. DRAWING 은 _COMMAND_REQUIRED_STAGES 에 있고, 여기
# 없는 단계는 승인만 남기고 단계를 옮기지 않는다.
#   MEASURE→DRAWING: 도면은 전용 단추로만 넘기므로 DRAWING 할 일을 만들지 않는다.
#   CONFIRM→PRODUCTION: PRODUCTION 할 일을 만들면 승인 단추가 없는데 생산 보드의 제작 완료가 막힌다.
_STAGE_ADVANCE: Dict[str, Tuple[str, str, str, bool]] = {
    "RECEIVED": ("REQUEST_MEASUREMENT", "RECEIVED", "MEASURE", True),
    "MEASURE": ("COMPLETE_MEASUREMENT", "MEASURE", "DRAWING", False),
    "CONFIRM": ("CUSTOMER_CONFIRM", "CONFIRM", "PRODUCTION", False),
}

# 전용 단추(도면 넘기기 · 고객컨펌 완료)로만 넘어가는 단계. 승인으로는 넘기지 않는다.
_COMMAND_REQUIRED_STAGES = frozenset({"DRAWING"})


def stage_advance_target(stage_code: Optional[str]) -> Optional[str]:
    """이 단계의 마지막 승인이 옮겨 갈 다음 단계. 옮기지 않으면 None.

    승인 단추에 "다음 단계로 넘어간다"고 적어도 되는지 이것으로 정한다. :data:`_STAGE_ADVANCE` 를 그대로 읽어 단추
    글과 실제 움직임이 어긋나지 않는다.

    :param stage_code: 영문 단계 이름(``MEASURE`` 등). 없거나 모르는 이름이면 None.
    :return: 다음 단계 이름 또는 None.
    """
    advance = _STAGE_ADVANCE.get(stage_code) if stage_code else None
    return advance[2] if advance else None


def is_command_required_stage(stage_code: Optional[str]) -> bool:
    """``stage_code`` 가 전용 command 로만 전이하는 단계(DRAWING)면 True.

    이 단계에서 quest approve API 는 409 ``COMMAND_REQUIRED`` 로 거부한다 — 표시 계층은
    승인 버튼 자체를 그리지 않아야 막다른 길이 생기지 않는다.
    """
    return stage_code in _COMMAND_REQUIRED_STAGES


def _find_stage_quest(
    sd: Dict[str, Any], stage: Optional[str], stage_code: str
) -> Optional[Dict[str, Any]]:
    """현 stage 의 quest dict 를 찾는다(영문 코드/한글명 모두 매칭). 없으면 None."""
    quests = sd.get("quests")
    if not isinstance(quests, list):
        return None
    # check_quest_approvals_complete 와 같은 이름들로 찾는다. 한글로 저장된 '고객컨펌'을 'CONFIRM' 으로만 찾으면
    # 할 일이 없는 것으로 보여 승인 없이 넘어간다.
    aliases = {
        stage, stage_code, STAGE_LABELS.get(stage_code, ""),
        STAGE_NAME_TO_CODE.get(stage or "", ""), STAGE_NAME_TO_CODE.get(stage_code, ""),
    } - {"", None}
    for quest in quests:
        if isinstance(quest, dict) and quest.get("stage") in aliases:
            return quest
    return None


def find_stage_quest_for_approve(
    sd: Dict[str, Any], stage_name: Optional[str], stage_code: str
) -> Tuple[Optional[Dict[str, Any]], int]:
    """승인할 지금 단계의 할 일과 ``quests`` 안의 자리. 없으면 ``(None, -1)``.

    같은 단계의 할 일이 여럿이면(단계를 강제로 바꾼 뒤 끝난 것 옆에 새것이 생긴 때 등) 화면의
    ``erp_quest_display.resolve_current_quest`` 와 같은 차례로 고른다. (1) OPEN · IN_PROGRESS 가운데 가장 최근 것,
    (2) 없으면 COMPLETED 가운데 가장 최근 것, (3) 그 밖은 처음 맞는 것. 화면이 단추를 그린 할 일을 서버도 골라야
    다시 넘기기로 잘못 빠지지 않는다.
    """
    quests = sd.get("quests") if isinstance(sd.get("quests"), list) else []
    aliases = {
        stage_name, stage_code, STAGE_LABELS.get(stage_code, ""),
        STAGE_NAME_TO_CODE.get(stage_name or "", ""), STAGE_NAME_TO_CODE.get(stage_code, ""),
    } - {"", None}
    matched = [(i, q) for i, q in enumerate(quests) if isinstance(q, dict) and q.get("stage") in aliases]
    status_of = lambda q: str(q.get("status", "OPEN")).upper()
    active = [(i, q) for i, q in matched if status_of(q) in ("OPEN", "IN_PROGRESS")]
    done = [(i, q) for i, q in matched if status_of(q) == "COMPLETED"]
    if active:  # 시각이 같으면 앞의 것을 고른다. 화면도 그렇다.
        i, q = max(active, key=lambda iq: iq[1].get("created_at") or iq[1].get("updated_at")
                   or "1970-01-01T00:00:00")
    elif done:
        i, q = max(done, key=lambda iq: iq[1].get("completed_at") or iq[1].get("updated_at")
                   or iq[1].get("created_at") or "1970-01-01T00:00:00")
    else:
        i, q = matched[0] if matched else (-1, None)
    return q, i


def _stage_quest_complete(sd: Dict[str, Any], stage: Optional[str], stage_code: str) -> bool:
    """지금 단계의 할 일이 없거나 승인이 끝났으면 True(넘어가도 된다), 덜 끝났으면 False.

    할 일이 아예 없으면 막지 않는다. 할 일이 생기기 전의 옛 주문이 갇히지 않게 하려는 것이다. 끝났는지는
    :func:`check_quest_approvals_complete` 하나로 본다.

    :param sd: 주문의 structured_data.
    :param stage: workflow.stage 에 적힌 값(영문 또는 한글).
    :param stage_code: 맞춘 영문 단계 이름.
    :return: 넘어가도 되면 True.
    """
    quest = _find_stage_quest(sd, stage, stage_code)
    if quest is None:
        return True
    return check_quest_approvals_complete(sd, stage_code)[0]


def _append_next_stage_quest(
    order: Order, target_stage_code: str, actor_user_id: int
) -> None:
    """단계를 옮긴 바로 뒤, 같은 저장 안에서 다음 단계의 할 일을 만든다.

    ``create_quest_from_template`` 를 쓴다. 만들 틀이 없으면 아무 일도 하지 않는다.

    :param order: 단계를 옮긴 주문.
    :param target_stage_code: 새 단계의 영문 이름(예: ``MEASURE``).
    :param actor_user_id: 단계를 옮긴 사람. 할 일의 담당으로 적는다.
    """
    sd = copy.deepcopy(order.structured_data or {})
    new_quest = create_quest_from_template(target_stage_code, str(actor_user_id or ""), sd)
    if not new_quest:
        return
    quests = sd.get("quests")
    if not isinstance(quests, list):
        quests = []
    quests.append(new_quest)
    sd["quests"] = quests
    order.structured_data = sd
    flag_modified(order, "structured_data")


def _advance_rule(order: Order) -> Optional[Tuple[str, str, str, bool]]:
    """이 주문을 어느 명령으로 어디로 옮길지(:data:`_STAGE_ADVANCE` 한 줄). 옮기지 않는 단계면 None.

    Raises:
        StandaloneStageAdvanceError: 전용 command 로만 옮기는 단계(DRAWING).
        QuestIncompleteError: 현 stage quest 가 있는데 필수 승인이 덜 됨.
    """
    sd = order.structured_data or {}
    stage = get_stage(sd)
    stage_code = STAGE_NAME_TO_CODE.get(stage, stage) if stage else None

    if stage_code in _COMMAND_REQUIRED_STAGES:
        raise StandaloneStageAdvanceError(
            f"{stage_code} 단계는 standalone quest 승인이 아니라 전용 command 로만 전이합니다."
        )
    advance = _STAGE_ADVANCE.get(stage_code) if stage_code else None
    if advance is not None and not _stage_quest_complete(sd, stage, stage_code):
        raise QuestIncompleteError(
            f"{stage_code} 단계 quest 의 필수 승인이 완료되지 않아 전이할 수 없습니다."
        )
    return advance


def advance_stage_on_quest_completion(
    session: Session,
    *,
    order_id: int,
    actor_user_id: int,
    scope_hash: str,
    request_hash: str,
    expected_version: Optional[int] = None,
    idempotency_key: Optional[str] = None,
    reason: Optional[str] = None,
    source_screen: Optional[str] = None,
    now: Optional[datetime.datetime] = None,
    drawing_gate_waived: bool = False,
) -> Optional[TransitionResult]:
    """현 stage quest 의 최종 승인이 stage 전이를 유발하면 :func:`transition_order` 로 전이한다.

    RECEIVED/MEASURE/CONFIRM 만 옮기고 필요하면 다음 단계의 quest 를 더한다. 나머지 인자는
    :func:`transition_order` 에 그대로 넘긴다. ``session.commit()`` 은 호출자가 한다.

    Returns:
        옮겼으면 :class:`TransitionResult`, 승인만 남기는 단계(PRODUCTION/CONSTRUCTION/CS/…)면 None.

    Raises:
        OrderNotFoundError: 주문이 없음(404).
        StandaloneStageAdvanceError · QuestIncompleteError: :func:`_advance_rule` 참고(409).
        TransitionError · RevisionError: 전이 엔진과 쓰기 문의 예외를 그대로 넘긴다.
    """
    order = session.get(Order, order_id)
    if order is None:
        raise OrderNotFoundError(f"order {order_id} not found.")
    advance = _advance_rule(order)
    if advance is None:
        return None

    command_id, expected_from, target_value, make_next_quest = advance
    result = transition_order(
        session, command_id=command_id, order_id=order_id, actor_user_id=actor_user_id,
        expected_from=expected_from, target_value=target_value,
        scope_hash=scope_hash, request_hash=request_hash,
        expected_version=expected_version, idempotency_key=idempotency_key,
        reason=reason, source_screen=source_screen, now=now, drawing_gate_waived=drawing_gate_waived,
    )
    if make_next_quest and not result.replayed:
        _append_next_stage_quest(order, target_value, actor_user_id)
    return result
