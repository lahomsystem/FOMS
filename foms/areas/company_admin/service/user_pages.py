"""사용자 관리 화면 셋을 그릴 때 쓰는 값을 모은다."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session, scoped_session

from foms.areas.company_admin.queries.users import count_admins, list_users, list_waiting_resets
from foms.areas.company_admin.service.menu_choice_form import edit_context
from foms.areas.company_admin.service.outcome import Outcome
from foms.core.auth import ROLES, TEAMS
from foms.services.construction.as_installer import account_as_installer
from foms.services.notifications.choice_catalog import read_off, shown_groups
from foms.services.production.factory_constants import (
    FACTORY_1,
    FACTORY_2,
    FACTORY_LABELS,
    account_production_factory,
    stored_production_factory,
)
from foms.services.production.part_constants import (
    PRODUCTION_PART_DEFS,
    account_production_lead,
    account_production_parts,
    production_parts_label,
    stored_production_parts,
)
from foms.services.security.account_requests import APPROVAL_ACTIVE, APPROVAL_PENDING
from foms.services.security.password_policy import (
    active_legacy_count,
    is_password_legacy,
    is_policy_enforced,
    legacy_counts_by_role,
)
from models import User

__all__ = ["add_page", "edit_page", "list_page", "team_line_label"]


def list_page(db: Session | scoped_session, policy: str | None) -> dict[str, Any]:
    """사용자 목록 화면. ``policy`` 가 ``legacy`` 면 옛 방식 비밀번호를 쓰는 사람만 보인다."""
    everyone = list_users(db, list(TEAMS))
    admins = count_admins(db)
    legacy_ids = {user.id for user in everyone if is_password_legacy(user)}
    shown = [user for user in everyone if policy != "legacy" or user.id in legacy_ids]
    waiting = [user for user in shown if _is_waiting(user)]
    # 꺼 둔 계정은 보이지 않는다.
    users = [user for user in shown if user.is_active and not _is_waiting(user)]
    return {
        "users": users,
        "user_groups": _by_team(users),
        "pending_users": waiting,
        "reset_requests": list_waiting_resets(db),
        "count_admin": admins,
        "ROLES": ROLES,
        "TEAMS": TEAMS,
        "legacy_user_ids": legacy_ids,
        "legacy_counts": legacy_counts_by_role(db, active_only=True),
        "legacy_active_total": active_legacy_count(db),
        "policy_enforced": is_policy_enforced(db),
        "policy_filter": policy,
        "production_part_labels": {
            user.id: label for user in users if (label := team_line_label(user))
        },
        "production_parts": PRODUCTION_PART_DEFS,
    }


def _is_waiting(user: User) -> bool:
    return (user.approval_status or APPROVAL_ACTIVE) == APPROVAL_PENDING


def _by_team(users: list[User]) -> list[tuple[str, str, list[User]]]:
    """(팀 열쇠, 팀 이름, 사람들). 사람이 없는 팀은 빼고, 팀이 없거나 모르는 팀인 사람은 맨 끝에 묶는다."""
    groups = [(key, name, [user for user in users if user.team == key]) for key, name in TEAMS.items()]
    groups.append(("", "팀 없음", [user for user in users if user.team not in TEAMS]))
    return [group for group in groups if group[2]]


def team_line_label(user: User) -> str | None:
    """목록에서 팀 이름 뒤에 붙일 글. 예: ``반장 · 재단 · 엣지 · 2공장``. 붙일 것이 없으면 None 이다."""
    words = (
        "반장" if account_production_lead(user) else "",
        "AS 담당" if account_as_installer(user) else "",
        production_parts_label(account_production_parts(user)),
        FACTORY_LABELS[FACTORY_2] if account_production_factory(user) == FACTORY_2 else "",
    )
    return " · ".join(word for word in words if word) or None


def add_page() -> dict[str, Any]:
    """사용자 추가 화면. 수정 화면과 함께 쓰는 칸에는 아무것도 고르지 않은 값을 넣는다."""
    return {
        **_choices(),
        "user": None,
        "user_parts": (),
        "user_factory": FACTORY_1,
    }


def _choices() -> dict[str, Any]:
    return {
        "roles": ROLES,
        "teams": TEAMS,
        "production_parts": PRODUCTION_PART_DEFS,
        "factory_labels": FACTORY_LABELS,
    }


def edit_page(
    db: Session | scoped_session, user: User, refused: Outcome | None = None
) -> dict[str, Any]:
    """사용자 수정 화면. 저장하지 못해 다시 그릴 때는 ``refused`` 에 든, 방금 고른 알림과 메뉴를 보인다."""
    picked_off = refused.notification_off if refused else None
    picked_menu = refused.menu_on if refused else None
    return {
        **_choices(),
        "user": user,
        "user_parts": stored_production_parts(user),
        "user_factory": stored_production_factory(user),
        "notification_groups": shown_groups(),
        "notification_off": read_off(user) if picked_off is None else picked_off,
        **edit_context(user, TEAMS, picked_menu),
        "is_last_admin": user.role == "ADMIN" and count_admins(db) <= 1,
    }
