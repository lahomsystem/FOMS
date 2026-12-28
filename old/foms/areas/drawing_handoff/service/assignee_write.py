"""도면 담당 적기의 규칙."""

from __future__ import annotations

from datetime import datetime
from types import SimpleNamespace
from typing import Iterable, Optional

from sqlalchemy.orm import Session

from foms.areas.drawing_handoff.queries.draftsman import add_assignee_event
from foms.services.orders.erp_policy_permissions import get_assignee_ids
from models import User

#: 이벤트 줄에 남기는, 마법사가 스스로 지정했다는 표시.
WIZARD_AUTO_ASSIGN_METHOD = 'WIZARD_AUTO'


def apply_drawing_assignees(sd: dict, assigned_users: Iterable, *, user_ids: list,
                            actor_name: str, note: str) -> dict:
    """``sd`` 에 도면 담당을 적고, 적기 전의 담당을 돌려준다.

    :param sd: 부르는 쪽이 깊이 베껴 둔 주문 문서. 여기에 바로 적는다.
    :param assigned_users: 지정할 :class:`~models.User` 목록(id·name·team).
    :param user_ids: ``assignments.drawing_assignee_user_ids`` 에 그대로 넣을 id 목록.
    :param actor_name: 이력의 ``updated_by``.
    :param note: 이력 문장(예 ``도면 담당자 지정: 홍길동``).
    :returns: ``{'old_names': [...], 'old_ids': [...], 'names': 'a, b'}``.
    """
    users = list(assigned_users)
    old_assignees = sd.get('drawing_assignees') or []
    old_names = [a.get('name', '') for a in old_assignees if isinstance(a, dict)]
    assignments = sd.get('assignments')
    old_ids = assignments.get('drawing_assignee_user_ids', []) if isinstance(assignments, dict) else []

    if not isinstance(assignments, dict):
        assignments = {}
        sd['assignments'] = assignments
    assignments['drawing_assignee_user_ids'] = user_ids

    sd['drawing_assignees'] = [{'id': u.id, 'name': u.name, 'team': u.team} for u in users]

    shipment = sd.get('shipment')
    if not isinstance(shipment, dict):
        shipment = {}
    shipment['drawing_managers'] = [u.name for u in users]
    sd['shipment'] = shipment

    wf = sd.get('workflow')
    if not isinstance(wf, dict):
        wf = {}
    hist = wf.get('history')
    if not isinstance(hist, list):
        hist = []
    hist.append({
        'stage': wf.get('stage', 'DRAWING'),
        'updated_at': datetime.now().isoformat(),
        'updated_by': actor_name or 'Unknown',
        'note': note,
    })
    wf['history'] = hist
    sd['workflow'] = wf

    return {'old_names': old_names, 'old_ids': old_ids,
            'names': ', '.join(u.name for u in users)}


def should_auto_assign_wizard_saver(sd: dict, user: User | None) -> bool:
    """도면 담당이 비었고 ``user`` 가 도면팀 활성 사용자이면 참."""
    if user is None or not getattr(user, 'is_active', False):
        return False
    if (getattr(user, 'team', None) or '').strip() != 'DRAWING':
        return False
    return not get_assignee_ids(SimpleNamespace(structured_data=sd), 'DRAWING_DOMAIN')


def maybe_auto_assign_wizard_saver(session: Session, order_id: int, sd: dict, user: User | None) -> Optional[dict]:
    """도면 담당이 없는 주문을 도면팀이 마법사로 저장하면 그 사람을 담당으로 적고 이벤트 줄을 더한다.

    잠근 주문에서 읽은 ``sd`` 를 넘겨야 한다. 손으로 지정할 때처럼 알림은 보내지 않는다.

    :returns: 지정했으면 ``{'user_id', 'name'}``, 아니면 None.
    """
    if not should_auto_assign_wizard_saver(sd, user):
        return None
    before = apply_drawing_assignees(
        sd, [user], user_ids=[int(user.id)], actor_name=user.name,
        note=f'도면 담당자 자동 지정: {user.name} (마법사 저장)',
    )
    add_assignee_event(session, int(order_id), int(user.id), {
        'before': ', '.join(before['old_names']) if before['old_names'] else 'None',
        'after': user.name,
        'before_ids': before['old_ids'],
        'after_ids': [int(user.id)],
        'assignee_names': [user.name],
        'assignee_user_ids': [int(user.id)],
        'change_method': WIZARD_AUTO_ASSIGN_METHOD,
        'source_screen': 'drawing_wizard',
        'reason': '도면 담당자 자동 지정(마법사 저장)',
    })
    return {'user_id': int(user.id), 'name': user.name}
