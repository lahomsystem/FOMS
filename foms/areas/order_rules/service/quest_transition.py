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


# stage(영문 코드) → (transition command, expected_from, target_value, 다음 stage quest 생성 여부).
# RECEIVED/MEASURE/CONFIRM 최종 승인만 stage 전이를 유발한다. DRAWING 은 _COMMAND_REQUIRED_STAGES,
# 나머지(PRODUCTION/CONSTRUCTION/CS/…)는 이 map 에 없어 prerequisite-only(no-op)로 처리된다.
#   RECEIVED→MEASURE: fresh MEASURE quest 생성(report line 330).
#   MEASURE→DRAWING: DRAWING quest 미생성 — DRAWING 은 command 전용(report line 331).
#   CONFIRM→PRODUCTION: PRODUCTION quest 미생성 — 만들면 생산 보드의 제작 완료 게이트
#     (production/orders.py _stage_quest_block(sd, "PRODUCTION")) 가 없는 승인 버튼 뒤로 잠긴다.
_STAGE_ADVANCE: Dict[str, Tuple[str, str, str, bool]] = {
    "RECEIVED": ("REQUEST_MEASUREMENT", "RECEIVED", "MEASURE", True),
    "MEASURE": ("COMPLETE_MEASUREMENT", "MEASURE", "DRAWING", False),
    "CONFIRM": ("CUSTOMER_CONFIRM", "CONFIRM", "PRODUCTION", False),
}

# 전용 command(도면 transfer·고객컨펌 완료)로만 전이하는 stage — standalone 승인 전이 거부.
_COMMAND_REQUIRED_STAGES = frozenset({"DRAWING"})


def stage_advance_target(stage_code: Optional[str]) -> Optional[str]:
    """``stage_code`` 의 quest 최종 승인이 옮겨 갈 다음 stage 코드. 옮기지 않으면 None.

    표시 계층(승인 버튼 문구)이 "다음 단계로 넘어간다"를 약속해도 되는지 판정하는 SSOT.
    :data:`_STAGE_ADVANCE` 를 그대로 읽으므로 전이 규칙과 문구가 갈라지지 않는다.

    :param stage_code: 영문 stage 코드(``MEASURE`` 등). None/미등록이면 None.
    :returns: 다음 stage 코드 또는 None(prerequisite-only·command 전용·미등록).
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
    # SSOT(check_quest_approvals_complete)와 같은 별칭 집합 — 한글 저장형('고객컨펌')을
    # 코드('CONFIRM')로 찾을 때 놓치면 '없음 → True' 로 새어 나간다.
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
    """승인 라우트가 잡을 현 단계 quest 와 원본 ``quests`` 인덱스. 없으면 ``(None, -1)``.
    같은 단계 quest 가 여럿(강제 단계 변경 뒤 COMPLETED 옆에 새 OPEN 등)이면 표시 SSOT
    (``erp_quest_display.resolve_current_quest``)와 같은 규칙 — (1) OPEN/IN_PROGRESS 중 created_at·
    updated_at 최신, (2) 없으면 COMPLETED 중 completed_at·updated_at·created_at 최신, (3) 그 밖은 첫
    일치. 화면이 버튼을 그린 quest 를 서버도 잡아야 재전이로 잘못 빠지지 않는다.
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
    if active:  # max 는 동률이면 앞선 것 — 표시 SSOT 의 안정 정렬(reverse=True)과 같은 답이다.
        i, q = max(active, key=lambda iq: iq[1].get("created_at") or iq[1].get("updated_at")
                   or "1970-01-01T00:00:00")
    elif done:
        i, q = max(done, key=lambda iq: iq[1].get("completed_at") or iq[1].get("updated_at")
                   or iq[1].get("created_at") or "1970-01-01T00:00:00")
    else:
        i, q = matched[0] if matched else (-1, None)
    return q, i


def _stage_quest_complete(sd: Dict[str, Any], stage: Optional[str], stage_code: str) -> bool:
    """현 stage quest 가 (a) 아예 없거나 (b) 최종 승인 완료면 True(전이 허용), 미완이면 False.

    quest 자체가 없으면 게이트하지 않는다(레거시/backfill 미완 lock-out 방지, STATE-PROD 선례).
    완료 판정은 :func:`check_quest_approvals_complete` (판정 SSOT — status COMPLETED·assignee·
    team 모드를 모두 안다) 한 곳에 위임한다. 여기서 모드를 다시 가르지 않는다.

    Args:
        sd: 대상 order 의 structured_data.
        stage: workflow.stage 원문(영문 코드 또는 한글명일 수 있음).
        stage_code: 정규화된 영문 stage 코드.

    Returns:
        전이해도 되면 True(quest 없음 또는 완료), 존재하나 미완이면 False.
    """
    quest = _find_stage_quest(sd, stage, stage_code)
    if quest is None:
        return True
    return check_quest_approvals_complete(sd, stage_code)[0]


def _append_next_stage_quest(
    order: Order, target_stage_code: str, actor_user_id: int
) -> None:
    """전이 직후 같은 tx 에서 다음 stage 의 fresh quest 를 structured_data 에 추가한다.

    ``create_quest_from_template`` 재사용(dynamic team 규칙 포함). 템플릿이 없으면 no-op.

    Args:
        order: 전이 완료된 order(structured_data 에 새 stage 반영됨).
        target_stage_code: 새 stage 영문 코드(예: ``MEASURE``).
        actor_user_id: 전이 actor(quest owner_person hint).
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
