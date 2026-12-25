"""협력사 단가표를 읽고 들여오고 저장한다 — DB 읽고 쓰기."""

from __future__ import annotations

from typing import Optional

from models import PartnerPriceList


# --------------------------------------------------------------------------
# 판 읽기 · 저장
# --------------------------------------------------------------------------
def active_price_list(db, org_id: int) -> Optional[PartnerPriceList]:
    return (db.query(PartnerPriceList)
            .filter(PartnerPriceList.partner_org_id == org_id, PartnerPriceList.status == "ACTIVE")
            .first())


def list_versions(db, org_id: int) -> list[PartnerPriceList]:
    return (db.query(PartnerPriceList).filter(PartnerPriceList.partner_org_id == org_id)
            .order_by(PartnerPriceList.version.desc()).all())
