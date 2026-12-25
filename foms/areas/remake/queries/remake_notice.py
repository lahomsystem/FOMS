"""재시공 알림을 받을 반장을 읽는다."""

from __future__ import annotations

from typing import Any

from foms.areas.production_base.service.part_access import is_production_lead
from models import User


def lead_ids(db: Any) -> list[int]:
    """생산 반장 계정(관리자가 반장으로 체크한 생산팀 STAFF · MANAGER)."""
    users = db.query(User).filter(User.production_lead.is_(True)).all()
    return [int(u.id) for u in users if is_production_lead(u)]
