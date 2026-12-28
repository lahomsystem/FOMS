"""급한 호출로 부를 수 있는 사람을 고른다."""

from __future__ import annotations

from typing import Any

from foms.areas.alerts.queries.urgent import active_staff
from foms.areas.notify.service.shared import is_notification_muted
from foms.core.auth import TEAMS
from foms.services.auth.freelancer_lists import is_list_freelancer
from foms.services.auth.freelancer_scope import (
    FREELANCER_URGENT_TARGET_MSG,
    FREELANCER_URGENT_TARGET_TEAMS,
)
from foms.services.integrations.naver_commerce.constants import (
    ACTOR_USERNAME,
    OWNER_USERNAME,
)
from models import User


def urgent_targets(db: Any, user_id: Any, *, freelancer: bool) -> list[dict[str, Any]]:
    """나를 뺀 부를 수 있는 사람을 팀 차례, 이름 차례로 준다. 화면은 이 차례대로 팀을 묶는다.

    프리랜서에게는 자기 주문을 맡는 팀 직원만 주고 직급은 뺀다. 직원 명단이 바깥 사람에게 다 나가지 않게 한다.
    """
    targets = [
        _shown(u)
        for u in active_staff(db)
        if u.id != user_id and not is_notification_muted(u)
        and (not freelancer or _freelancer_may_call(u))
    ]
    if freelancer:
        for t in targets:
            t.pop("role", None)
    # 우리가 모르는 팀은 맨 뒤로 보낸다.
    team_index = {code: idx for idx, code in enumerate(TEAMS)}
    targets.sort(key=lambda t: (
        team_index.get(t["selection_team"], len(team_index)),
        str(t["name"] or ""),
    ))
    return targets


def why_not_callable(sender: User, targets: list[User]) -> str | None:
    """이 사람들을 부를 수 없는 까닭. 모두 부를 수 있으면 None 이다."""
    if any(not u.is_active for u in targets):
        return "비활성 사용자에게는 호출할 수 없습니다."
    if any(u.partner_org_id is not None for u in targets):
        return "내부 직원에게만 긴급 호출을 보낼 수 있습니다."
    if any(is_notification_muted(u) for u in targets):
        return "시공팀은 알림을 받지 않아 긴급 호출을 보낼 수 없습니다."
    if is_list_freelancer(sender) and not all(_freelancer_may_call(u) for u in targets):
        return FREELANCER_URGENT_TARGET_MSG
    return None


def _shown(u: User) -> dict[str, Any]:
    selection_team = "_ETC" if u.username in (ACTOR_USERNAME, OWNER_USERNAME) else u.team
    return {"id": u.id, "name": u.name, "team": u.team, "role": u.role,
            "selection_team": selection_team, "team_label": TEAMS.get(selection_team) or "기타"}


def _freelancer_may_call(u: User) -> bool:
    return (str(u.team or "").strip().upper() in FREELANCER_URGENT_TARGET_TEAMS
            and u.username not in (ACTOR_USERNAME, OWNER_USERNAME))
