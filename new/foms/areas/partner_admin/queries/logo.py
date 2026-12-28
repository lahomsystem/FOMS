"""협력사 로고를 올리고 읽는다 — DB 읽고 쓰기."""

from __future__ import annotations

from typing import Any

from models import PartnerOrg


def partner_org_of(db, order: Any) -> PartnerOrg | None:
    org_id = getattr(order, "partner_org_id", None)
    if org_id is None:
        return None
    return db.query(PartnerOrg).filter(PartnerOrg.id == org_id).first()
