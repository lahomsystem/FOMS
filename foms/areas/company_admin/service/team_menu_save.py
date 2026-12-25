"""팀 한 곳의 기본 메뉴를 검사하고 저장한다.

메뉴에서만 숨긴다. 주소를 바로 여는 길과 서버의 권한 검사는 그대로다.
"""

from __future__ import annotations

from collections.abc import Collection
from typing import Any

from sqlalchemy.orm import Session, scoped_session

from foms.areas.company_admin.service.team_menu_boxes import TEAM_NAMES, is_locked, list_members
from foms.core.auth import log_access
from foms.services.auth.freelancer_lists import is_list_freelancer
from foms.services.common import menu_choice
from foms.services.common.menu_choice import CONFLICT_MESSAGE, MENU_IDS, MenuChoiceError
from models import User

__all__ = ["TeamMenuRefusal", "save_team_menus"]


class TeamMenuRefusal(Exception):
    """저장하지 못했다. 글은 화면에 그대로 보인다.

    Attributes:
        status: 돌려줄 응답 번호.
        picked: 화면에 되돌려 줄, 방금 고른 줄. 그사이 다른 사람이 저장했으면 None 이다. 고른 것을 새 판 번호와 함께 돌려주면
            한 번 더 눌렀을 때 남이 저장한 것을 말없이 덮기 때문이다.
    """

    def __init__(self, message: str, status: int, picked: Collection[str] | None = None) -> None:
        super().__init__(message)
        self.status = status
        self.picked = picked


def save_team_menus(
    db: Session | scoped_session, team: str, menus: Any, base_version: Any, admin_id: int | None
) -> dict[str, Any]:
    """``menus`` 만 보이고 나머지는 숨기도록 저장한다.

    Args:
        menus: 받은 그대로의 고른 줄. 목록이 아니면 고른 것이 없는 것으로, 모르는 줄은 없는 것으로 본다.
        base_version: 화면을 그릴 때의 판 번호. 그 뒤로 누가 저장했으면 막는다.

    Returns:
        저장한 팀 · 새 판 번호 · 숨긴 줄 · 이번에 새로 보이거나 숨긴 줄.

    Raises:
        TeamMenuRefusal: 저장하지 않았다.
    """
    shown = _allowed_picks(team, menus)
    menu_choice.clear_cache()
    version, hidden_by_team = menu_choice.team_defaults_snapshot()
    if not menu_choice.version_matches(base_version, version):
        raise TeamMenuRefusal(CONFLICT_MESSAGE, 409)
    _refuse_empty_menu(db, team, shown)
    before = hidden_by_team.get(team, ())
    hidden = [menu for menu in MENU_IDS if menu not in shown]
    try:
        new_version, _ = menu_choice.save_team_defaults(db, {team: hidden}, base_version=base_version)
        change = {
            "newly_shown": [menu for menu in MENU_IDS if menu in before and menu not in hidden],
            "newly_hidden": [menu for menu in hidden if menu not in before],
        }
        if any(change.values()):
            _record(db, team, change, admin_id)
        db.commit()
    except MenuChoiceError as error:
        db.rollback()
        raise TeamMenuRefusal(str(error), error.status, None if error.status == 409 else shown) from error
    finally:
        menu_choice.clear_cache()
    return {"team": team, "version": new_version, "hidden": hidden, **change}


def _allowed_picks(team: str, menus: Any) -> set[str]:
    picked = menus if isinstance(menus, (list, tuple)) else ()
    return {menu for menu in MENU_IDS if menu in picked and not is_locked(team, menu)}


def _refuse_empty_menu(db: Session | scoped_session, team: str, shown: set[str]) -> None:
    """이대로 저장하면 보이는 메뉴가 하나도 없는 사람이 생기는지 본다. 때에 따라 보이는 줄은 세지 않는다."""
    if not menu_choice.countable_menu_ids(team, shown):
        raise TeamMenuRefusal("메뉴를 하나 이상 골라 주세요.", 400, shown)
    for user in list_members(db):
        if _uses_team_menu(user, team) and _sees_nothing(user, team, shown):
            name = (user.name or user.username or "").strip() or "이름 없는 사용자"
            raise TeamMenuRefusal(
                f"이렇게 저장하면 {name} 님에게 보이는 메뉴가 하나도 없습니다. 그 사람의 '보이는 메뉴'를 먼저 고쳐 주세요.",
                400,
                shown,
            )


def _uses_team_menu(user: User, team: str) -> bool:
    """협력사 계정과 영업 프리랜서는 팀 메뉴를 쓰지 않는다."""
    return (
        menu_choice.team_key_of(user) == team
        and user.partner_org_id is None
        and not is_list_freelancer(user)
    )


def _sees_nothing(user: User, team: str, shown: set[str]) -> bool:
    choice = menu_choice.read_choice(user)
    allowed = menu_choice.countable_menu_ids(team, menu_choice.allowed_menu_ids(user))
    return not ((shown | choice.add) - choice.remove) & allowed


def _record(
    db: Session | scoped_session, team: str, change: dict[str, list[str]], admin_id: int | None
) -> None:
    log_access(
        f"팀 기본 메뉴 저장: {TEAM_NAMES[team]}",
        admin_id,
        auto_commit=False,
        action="TEAM_MENU_UPDATE",
        target_type="team",
        detail={"team": TEAM_NAMES[team], "team_key": team, **change},
        db=db,
    )
