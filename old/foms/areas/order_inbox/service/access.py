"""누가 제안을 보고 받아들일 수 있는지 가린다."""

from __future__ import annotations

from typing import Any, Optional

from foms.areas.order_inbox.service.registry import ACTIONS, ActionSpec
from foms.areas.order_rules.service.permissions import can_modify_domain
from foms.areas.order_rules.service.policy import (
    POLICY_REGISTRY,
    evaluate_policy,
    user_can_read_order,
)
from foms.areas.order_rules.service.quest_approve_authz import QUEST_APPROVE_ROLES
from foms.services.brain.scope import viewer_of
from foms.services.erp_actions.registry import MODE_HUMAN
from foms.services.erp_permissions import can_edit_erp
from foms.services.graft_flags import enabled


def internal_user(user: Any) -> bool:
    """켜진 내부 계정인가(없음 · 꺼짐 · 협력사 계정 · 협력사 직원은 아니다 — 회사 지식 보기 판정과 같다)."""
    viewer = viewer_of(user)
    return viewer.internal and viewer.user_id is not None


def policy_allows(user: Any, spec: ActionSpec) -> bool:
    """그 할 일의 ``policy_id`` 를 지나는가(사람만 할 일 · 정책 없는 할 일 · 조회 전용 계정은 거짓).

    조회 전용(VIEWER)은 정책과 상관없이 거짓이다 — 할 일은 모두 주문을 바꾸는 일인데, 문지기 함수가 있는 정책
    (``CONSTRUCTION_SCHEDULE_EDIT``)은 엔진에서 VIEWER 막기보다 먼저 돌아 CS · 영업 팀 VIEWER 를 통과시킨다.

    Args:
        user: 로그인 사용자.
        spec: 할 일(:data:`.registry.ACTIONS` 의 값).

    Returns:
        감싼 길과 같은 정책 판정(:func:`evaluate_policy`)이 허용이면 True.
    """
    if spec.mode == MODE_HUMAN or not spec.policy_id:
        return False
    if str(getattr(user, "role", "") or "").strip().upper() == "VIEWER":
        return False
    policy = POLICY_REGISTRY.get(spec.policy_id)
    return policy is not None and evaluate_policy(policy, user).allowed


def runnable_actions(user: Any) -> tuple[str, ...]:
    """이 사람이 실행할 수 있는 할 일 이름(목록 차례) — 내부 계정이 아니면 빈 묶음."""
    if not internal_user(user):
        return ()
    return tuple(name for name, spec in ACTIONS.items() if policy_allows(user, spec))


def actions_viewer(user: Any) -> bool:
    """ERP 할 일 제안을 볼 수 있는 사람인가 — 켜진 내부 계정 + ``actions`` 스위치 + 통과하는 정책이 하나라도.

    Args:
        user: 로그인 사용자(없으면 ``None``).

    Returns:
        새 API · 승인 대기 'AI 할 일 제안' 칸을 열어도 되면 True. 스위치가 꺼졌으면 늘 거짓(지금과 같다).
    """
    if not internal_user(user) or not enabled("actions", user):
        return False
    return bool(runnable_actions(user))


def scoped_reader(user: Any) -> Optional[int]:
    """주문 읽기 범위 — 모든 주문을 읽는 사람이면 ``None``, 연결 표로 좁혀 읽는 사람(켜진 프리랜서)이면 사용자 번호.

    :func:`user_can_read_order` 는 주문 없이 물으면 전역으로 읽는 사람에게만 참이다(협력사 · 프리랜서는 주문마다 판정).
    협력사는 :func:`internal_user` 에서 이미 빠지므로 여기서 거짓이면 프리랜서다.
    """
    return None if user_can_read_order(user, None) else int(getattr(user, "id"))


def can_decide(user: Any, spec: ActionSpec, order: Any) -> bool:
    """이 주문의 이 할 일 제안을 결정(승인 · 거절 · 나중에)할 수 있나 — 사람별 화면 스위치는 보지 않는다.

    Args:
        user: 결정하는 로그인 사용자.
        spec: 할 일.
        order: 대상 주문(없으면 거짓 — 지워진 주문의 제안은 아무도 결정하지 않는다).

    Returns:
        켜진 내부 계정 + 정책 통과 + 그 주문 읽기 권한이면 True.
    """
    if order is None or not internal_user(user) or not policy_allows(user, spec):
        return False
    return bool(user_can_read_order(user, order))


def can_run(user: Any, spec: ActionSpec, order: Any) -> bool:
    """이 주문의 이 할 일 제안을 볼 · 실행할 수 있나 — :func:`actions_viewer` + :func:`can_decide`."""
    return actions_viewer(user) and can_decide(user, spec, order)


def _drawing_body(user: Any, order: Any) -> bool:
    """도면 담당 지정 본체(``assign_draftsman_from_payload``)의 잣대 — 관리자 · 도면팀 · 그 주문 도면 담당(긴급 뚫기 없이)."""
    return (getattr(user, "role", None) == "ADMIN" or (getattr(user, "team", None) or "").strip() == "DRAWING"
            or can_modify_domain(user, order, "DRAWING_DOMAIN"))


#: 감싼 본체가 정책 뒤에서 사람을 한 번 더 가르는 할 일 → 본체와 같은 잣대(없으면 정책 판정이 곧 결정할 수 있음).
BODY_GATES = {
    "assign_draftsman": _drawing_body,
    "advance_stage": lambda user, order: getattr(user, "role", None) in QUEST_APPROVE_ROLES,  # 길의 role_required 와 같은 비교
    "move_measurement": lambda user, order: can_edit_erp(user),  # 칸 고치기 본체의 실측일 · 시공일 쓰기 팀
}


def can_settle(user: Any, spec: ActionSpec, order: Any) -> bool:
    """이 주문의 이 할 일 제안을 볼 · 승인할 수 있고 감싼 본체도 그 사람을 받나(누르면 막히지 않나) — 폰 알림 '담당 먼저'의 잣대.

    Args:
        user: 사람. spec: 할 일. order: 대상 주문.

    Returns:
        :func:`can_run` 이 참이고 :data:`BODY_GATES` 의 그 할 일 잣대(있으면)도 참이면 True.
    """
    if not can_run(user, spec, order):
        return False
    gate = BODY_GATES.get(spec.name)
    return gate is None or bool(gate(user, order))
