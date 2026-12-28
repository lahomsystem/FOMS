"""팀 기본 메뉴 화면에 그릴 팀 상자를 만든다."""

from __future__ import annotations

from collections import Counter
from collections.abc import Collection
from dataclasses import dataclass
from typing import Any, Literal

from sqlalchemy.orm import Session, scoped_session

from foms.areas.company_admin.queries.users import list_active_users
from foms.core.auth import TEAMS
from foms.services.common import menu_choice
from foms.services.common.menu_choice import MENU_IDS, MENU_LABELS, NO_TEAM
from foms.services.security.account_requests import APPROVAL_PENDING
from models import User

__all__ = ["TEAM_NAMES", "BoxNote", "is_locked", "list_members", "saved_note", "team_menus_page"]

#: 팀 코드 → 이름. 상자를 이 차례로 그린다. 팀이 없는 사람의 상자가 맨 뒤다.
TEAM_NAMES: dict[str, str] = {**TEAMS, NO_TEAM: "팀 없음"}


@dataclass(frozen=True)
class BoxNote:
    """팀 상자 하나를 저장된 값과 다르게 그릴 것.

    Attributes:
        team: 팀 코드.
        text: 상자 위에 띄울 글.
        kind: 잘 됐다는 글이면 ``ok``, 막혔다는 글이면 ``error`` 다.
        picked: 방금 고른 줄. None 이면 저장된 값을 보인다.
    """

    team: str
    text: str
    kind: Literal["ok", "error"]
    picked: Collection[str] | None = None


def saved_note(team: str) -> BoxNote | None:
    """저장을 마치고 돌아온 화면에 띄울 안내. 모르는 팀이면 None 이다."""
    if team not in TEAM_NAMES:
        return None
    text = f"{TEAM_NAMES[team]} 기본 메뉴를 저장했습니다. 직원 화면에는 30초쯤 뒤부터 바뀝니다."
    return BoxNote(team, text, "ok")


def team_menus_page(db: Session | scoped_session, note: BoxNote | None = None) -> dict[str, Any]:
    """화면에 넣을 값. 다른 서버 프로세스가 저장한 값도 바로 보이도록 저장소에서 새로 읽는다."""
    menu_choice.clear_cache()
    version, hidden_by_team = menu_choice.team_defaults_snapshot()
    members = list_members(db)
    people = Counter(menu_choice.team_key_of(user) for user in members)
    own = Counter(menu_choice.team_key_of(user) for user in members if _has_own_choice(user))
    boxes = []
    for team, name in TEAM_NAMES.items():
        noted = note if note and note.team == team else None
        rows = _rows(team, _shown(noted, hidden_by_team.get(team, ())))
        boxes.append({
            "key": team,
            "name": name,
            "people": people[team],
            "own": own[team],
            "rows": rows,
            "count": sum(row["checked"] for row in rows),
            "total": len(MENU_IDS),
            "first_ids": [menu for menu in menu_choice.first_default_ids(team) if not is_locked(team, menu)],
            "message": noted,
        })
    return {"boxes": boxes, "version": version}


def list_members(db: Session | scoped_session) -> list[User]:
    """팀 사람으로 세는 사용자. 꺼진 계정과 가입 승인을 기다리는 사람은 빼며, 사용자 목록 화면도 똑같이 센다."""
    return [user for user in list_active_users(db) if user.approval_status != APPROVAL_PENDING]


def is_locked(team: str, menu: str) -> bool:
    """시공팀이 열 수 없는 화면의 줄인지 본다. 이런 줄은 고를 수 없고 늘 숨긴다."""
    return team == "CONSTRUCTION" and menu in menu_choice._CONSTRUCTION_LOCKED


def _has_own_choice(user: User) -> bool:
    choice = menu_choice.read_choice(user)
    return bool(choice.add or choice.remove)


def _shown(note: BoxNote | None, hidden: Collection[str]) -> set[str]:
    if note and note.picked is not None:
        return set(note.picked)
    return set(MENU_IDS) - set(hidden)


def _rows(team: str, shown: set[str]) -> list[dict[str, Any]]:
    return [
        {
            "id": menu,
            "label": MENU_LABELS[menu],
            "locked": is_locked(team, menu),
            "checked": menu in shown and not is_locked(team, menu),
            "note": _note_kind(team, menu),
        }
        for menu in MENU_IDS
    ]


def _note_kind(team: str, menu: str) -> str:
    """줄 밑에 붙일 안내의 종류. 없으면 빈 글이다."""
    if is_locked(team, menu):
        return "locked"
    if team == "CONSTRUCTION" and menu == "as":
        return "as"
    return "perm" if menu in ("settlement", "partner_statements") else ""
