"""설치 시공비 — 'AS 담당' 시공팀 계정(사장님 12-22 "시공>AS 담당은 시공비 정산 목록에서 아예 제외").

관리자 화면 '사용자 정보 수정'의 AS 담당 칸이 켜진 시공팀 기사님은 월급으로 일하므로 열린 달의 시공비 목록 · 합계 ·
확인 필요 · 마감 · 엑셀 어디에도 넣지 않는다. 칸을 끄면 다시 나온다. 같이 시공한 다른 분의 몫은 그대로다(나눈 뒤에 뺀다).
이미 마감한 달은 굳힌 사본 그대로 둔다.

사람 맞추기: 시공비 설정에서 이은 계정이 있으면 그 계정으로, 없으면 이름으로 본다. 이름이 같은 시공팀 계정이 여럿이면
모두 AS 담당일 때만 뺀다(다른 분을 잘못 빼지 않게). 쓰는 계정이 하나라도 있으면 끈 계정은 보지 않는다.
"""
from __future__ import annotations

from typing import Any, Callable, Mapping

from sqlalchemy import func

from foms.services.construction.as_installer import AS_INSTALLER_TEAM, account_as_installer
from foms.services.installer_pay.names import norm_name
from foms.services.installer_pay.settings_phone import linked_names_from_value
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
