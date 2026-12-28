"""체크리스트가 바뀐 것을 알릴 시공팀 기사님."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from foms.core.notify_people import manager_name_recipient_ids, team_condition
from foms.services.orders.manager_names import MANAGER_NAMES_SEPARATOR
from models import User


def crew_named(db: Any, names: Iterable[str], order_id: int) -> list[User]:
    """이름이 같은, 켜져 있는 시공팀 계정."""
    ids = manager_name_recipient_ids(db, MANAGER_NAMES_SEPARATOR.join(names), order_id)
    if not ids:
        return []
    return db.query(User).filter(User.id.in_(sorted(ids)), team_condition("CONSTRUCTION")).order_by(User.id).all()
