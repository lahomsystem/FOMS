"""수수료 설정 화면이 받는 한 덩어리: 지금 프리랜서와 새로 고를 수 있는 계정."""

from __future__ import annotations

from typing import Any, Optional

from foms.areas.commission.queries.people import sales_staff, users_by_id
from foms.services.datetime_kst import get_today_kst
from foms.services.sales_commission.settings import TAX_TYPES, load_settings
from models import User


def _freelancer(config: Any, user: Optional[User], month: str) -> dict[str, Any]:
    current = config.rate_for(month)
    return {
        **config.as_dict(),
        "name": user.name if user is not None else "",
        "username": user.username if user is not None else "",
        "user_active": bool(user.is_active) if user is not None else False,
        "current_rate": current.as_dict() if current is not None else None,
    }


def settings_state(db: Any) -> dict[str, Any]:
    version, configs = load_settings(db)
    month = get_today_kst().strftime("%Y-%m")
    users = users_by_id(db, configs)
    return {
        "version": version,
        "month": month,
        "tax_types": list(TAX_TYPES),
        "freelancers": [_freelancer(config, users.get(uid), month)
                        for uid, config in sorted(configs.items(), key=lambda kv: kv[1].match_name)],
        "candidates": [{"user_id": u.id, "name": u.name, "username": u.username}
                       for u in sales_staff(db) if u.id not in configs],
    }
