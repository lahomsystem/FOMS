"""AS 당번인 사람을 가린다."""

from __future__ import annotations

from typing import Any, Callable, Mapping

from sqlalchemy import func

from foms.areas.crew_pay.schemas.worker_key import norm_name
from foms.areas.crew_pay.service.settings_phone import linked_names_from_value
from foms.services.construction.as_installer import AS_INSTALLER_TEAM, account_as_installer
from models import User

__all__ = ["as_duty_keys", "without_as_duty"]


def as_duty_keys(db: Any, settings: Mapping[str, Any], canon: Callable[[str], str]) -> frozenset[str]:
    """목록에서 뺄 기사님 열쇠(지금 이름으로 맞춘 것). 쿼리 하나."""
    users = (db.query(User.id, User.name, User.team, User.is_active, User.as_installer)
             .filter(func.upper(func.trim(User.team)) == AS_INSTALLER_TEAM).all())
    if not any(account_as_installer(u) for u in users):
        return frozenset()
    by_id = {int(u.id): u for u in users}
    by_name: dict[str, list] = {}
    for u in users:
        key = norm_name(canon(str(u.name or "")))
        if key:
            by_name.setdefault(key, []).append(u)
    out = set()
    for key, group in by_name.items():
        active = [u for u in group if u.is_active] or group
        if all(account_as_installer(u) for u in active):
            out.add(key)
    for user_id, name in linked_names_from_value(settings).items():
        user = by_id.get(user_id)
        if user is None:
            continue
        key = norm_name(canon(name))
        if account_as_installer(user):
            out.add(key)
        else:
            out.discard(key)
    return frozenset(out)


def without_as_duty(keys: frozenset[str], canon: Callable[[str], str], people: list, checks: list,
                    notices: list) -> tuple[list, list, list]:
    """사람 · 확인 필요 · 알림에서 AS 담당 기사님 것을 뺀다(이름 없는 확인 필요는 그대로)."""
    if not keys:
        return people, checks, notices

    def keep(row: Mapping[str, Any]) -> bool:
        return norm_name(canon(str(row.get("worker") or ""))) not in keys

    return ([p for p in people if keep(p)], [c for c in checks if keep(c)], [n for n in notices if keep(n)])
