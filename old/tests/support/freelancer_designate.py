"""프리랜서 지정(match_name) 저장 — 두 시험 파일의 같은 복사본을 모았다."""

from __future__ import annotations

from db import db_session
from foms.services.sales_commission.links import clear_snapshot_cache
from foms.services.sales_commission.settings import load_settings, save_freelancer


def designate(user_id: int, match: str, *, active: bool = True) -> None:
    save_freelancer(db_session, user_id, {"match_name": match, "start_month": "2020-01", "tax_type": "NONE",
                                          "active": active},
                    base_version=load_settings(db_session)[0], actor_user_id=None)
    db_session.commit()
    clear_snapshot_cache(db_session)
