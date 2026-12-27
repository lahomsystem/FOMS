"""새 제안을 받아들일 사람에게 폰 알림을 만든다."""

from __future__ import annotations

import logging
from typing import Any, Iterable

from sqlalchemy import func, or_

from foms.areas.order_inbox.queries.notify import users_by_id
from foms.areas.order_inbox.service.access import can_run, can_settle
from foms.areas.order_inbox.service.registry import ACTIONS, ActionSpec
from foms.areas.order_rules.service.manager_names import order_manager_names
from foms.services.ai_staff.registry import agent_of
from foms.services.graft_flags import enabled_global
from foms.services.notifications.erp_action_push import (
    ERP_ACTION_PROPOSAL_TYPE,
    ERP_ACTION_PUSH_TITLE,
    erp_action_message,
)
from foms.services.notifications.recipients import (
    broad_recipient_ids,
    fan_out_new_notification,
    manager_name_recipient_ids,
    team_condition,
)
from models import Notification, Order, User

logger = logging.getLogger("foms.services.erp_actions.notify")  # 운영 기록에 남는 이름을 옛것과 같게 둔다
MAX_RECIPIENTS = 20

#: 할 일 팀과 상관없이 모든 제안 알림을 받는 역할('관리자는 전부').
ADMIN_ROLE = "ADMIN"

#: 커밋 뒤 폰으로 보낼 알림 번호를 쌓아 두는 세션 ``info`` 열쇠.
PENDING_KEY = "foms_erp_action_push_pending"


def _deciders(session: Any, ids: Iterable[int], spec: ActionSpec, order: Any) -> list[int]:
    """번호들 가운데 이 제안을 볼 · 승인할 수 있는 사람(번호 순) — 사용자 줄은 한 질의로 읽는다."""
    users = users_by_id(session, ids)
    return [uid for uid in sorted(users) if can_run(users[uid], spec, order)]


def _team_ids(session: Any, teams: Iterable[str]) -> set[int]:
    """할 일 팀들 가운데 한 팀이라도 맞는 켜진 우리 직원 번호(팀 표기는 :func:`team_condition` 이 정규화한다) — 한 질의.

    Args:
        session: DB 세션.
        teams: 할 일의 ``notify_teams``.

    Returns:
        사용자 번호 집합(팀이 없으면 빈 집합).
    """
    conditions = [condition for condition in (team_condition(team) for team in teams) if condition is not None]
    return broad_recipient_ids(session, or_(*conditions)) if conditions else set()


def _in_order(*groups: list[int]) -> list[int]:
    """무리 차례대로 잇되 앞 무리에 이미 있는 사람은 다시 넣지 않는다."""
    ordered: list[int] = []
    for group in groups:
        for uid in group:
            if uid not in ordered:
                ordered.append(uid)
    return ordered


def recipients(session: Any, proposal: Any) -> list[int]:
    """폰 알림을 받을 사람 번호 — 주문 담당 → 관리자 → (결정할 수 있는 담당이 없을 때만) 할 일의 팀들.

    모두 :func:`.access.can_run` 을 지나야 한다. '결정할 수 있는 담당'은 :func:`.access.can_settle`(감싼 본체도 받는 담당) —
    도면 담당 맡기기처럼 담당 영업이 결정할 수 없는 할 일은 담당이 있어도 팀(도면팀)이 받는다. 겹친 사람은 처음 나온
    무리에 한 번만. :data:`MAX_RECIPIENTS` 명까지 — 상한에 닿으면 뒤 무리(팀)부터 빠진다.

    Args:
        session: DB 세션.
        proposal: 방금 만든 제안 줄(``action`` · ``order_id``).

    Returns:
        사용자 번호 목록(무리 차례 · 무리 안은 번호 순). 할 일 · 주문이 없거나 아무도 승인할 수 없으면 빈 목록.
    """
    spec = ACTIONS.get(getattr(proposal, "action", None))
    order = session.get(Order, proposal.order_id) if getattr(proposal, "order_id", None) is not None else None
    if spec is None or order is None:
        return []
    names = order_manager_names(order.structured_data, getattr(order, "manager_name", None))
    people = users_by_id(session, manager_name_recipient_ids(session, names, order.id) if names else ())
    managers = [uid for uid in sorted(people) if can_run(people[uid], spec, order)]
    settled = any(can_settle(people[uid], spec, order) for uid in managers)
    admins = _deciders(session, broad_recipient_ids(session, func.upper(User.role) == ADMIN_ROLE), spec, order)
    team = [] if settled else _deciders(session, _team_ids(session, spec.notify_teams), spec, order)
    return _in_order(managers, admins, team)[:MAX_RECIPIENTS]


# ── 알림 줄 ──────────────────────────────────────────────────────────────
def _notify_one(session: Any, proposal: Any, spec: ActionSpec, user_id: int) -> int:
    """한 사람 몫 알림 줄 + 받는 사람 상태. 만든 알림 번호."""
    agent = agent_of(proposal.proposed_by)
    notif = Notification(
        notification_type=ERP_ACTION_PROPOSAL_TYPE, target_type="USER", target_user_id=int(user_id),
        order_id=proposal.order_id, is_urgent=False, title=ERP_ACTION_PUSH_TITLE,
        message=erp_action_message(spec.label, int(proposal.order_id), int(proposal.id)),
        created_by_user_id=None, created_by_name=agent.label if agent else None, is_read=False)
    session.add(notif)
    session.flush()
    fan_out_new_notification(session, notif)
    return int(notif.id)


def proposal_created(session: Any, proposal: Any) -> int:
    """새 제안 하나의 폰 알림 — 받는 사람마다 알림 줄을 만들고, 폰 보내기는 커밋 뒤로 미룬다(커밋은 부르는 쪽).

    Args:
        session: :func:`.lifecycle.propose` 의 세션.
        proposal: 방금 만든(flush 된) 제안 줄.

    Returns:
        만든 알림 줄 수 — 스위치 끔 · 받는 사람 0 명 · 실패면 0.
    """
    if not enabled_global("push"):
        return 0
    spec = ACTIONS.get(getattr(proposal, "action", None))
    try:
        with session.begin_nested():
            people = recipients(session, proposal) if spec is not None else []
            ids = [_notify_one(session, proposal, spec, uid) for uid in people]
    except Exception as exc:  # noqa: BLE001 — 알림 실패가 제안 만들기를 되돌리지 않는다(저장점만 되감긴다)
        logger.warning("[ERP-ACTION-PUSH] 알림 줄 못 만듦 proposal=%s error=%s",
                       getattr(proposal, "id", None), type(exc).__name__)
        return 0
    if ids:
        session.info.setdefault(PENDING_KEY, []).extend(ids)
    return len(ids)
