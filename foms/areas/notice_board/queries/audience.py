"""공지를 받을 사람과 협력사 이름을 DB 에서 읽는다."""

from __future__ import annotations

from typing import Any, Iterable

from foms.areas.notice_board.schemas.audience import _account_on
from models import PartnerOrg, User


def audience_pool(db) -> dict[str, Any]:
    """받을 수 있는 사람 전부(한 번에 읽어 여러 공지에 쓴다).

    Returns:
        ``{"staff": [User], "partner": [User], "orgs": {id: PartnerOrg}}`` — 켜진 본사 직원 · 켜진 협력사의 켜진 직원 ·
        켜진 협력사. 정렬은 이름 → id.
    """
    orgs = {int(o.id): o for o in db.query(PartnerOrg).filter(PartnerOrg.is_active.is_(True)).all()}
    users = (
        db.query(User)
        .filter(User.is_active.is_(True))
        .order_by(User.name, User.id)
        .all()
    )
    staff = [u for u in users if u.partner_org_id is None and _account_on(u)]
    partner = [u for u in users if u.partner_org_id is not None and int(u.partner_org_id) in orgs and _account_on(u)]
    return {"staff": staff, "partner": partner, "orgs": orgs}


def _org_names(db, org_ids: Iterable[int]) -> dict[int, str]:
    ids = list(org_ids)
    if not ids:
        return {}
    return {int(o.id): o.name for o in db.query(PartnerOrg).filter(PartnerOrg.id.in_(ids)).all()}
