"""사용자 수정 화면의 '보이는 메뉴' 칸. 팀 기본값과 견줘 더한 줄과 뺀 줄만 저장한다."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any

from werkzeug.datastructures import MultiDict

from foms.areas.company_admin.service.outcome import Refusal
from foms.services.common import menu_choice
from foms.services.common.menu_choice import MENU_IDS, MENU_LABELS
from models import User

__all__ = [
    "TEAM_CHANGED_MESSAGE",
    "MenuPick",
    "audit_text",
    "edit_context",
    "read_menu_pick",
    "stored_value",
]

#: 화면에 이 칸이 있다는 표지. 표지가 없으면 저장된 값을 그대로 둔다.
PRESENT_FIELD = "menu_form_present"
CHECK_FIELD = "menu_on"

ZERO_MESSAGE = "보이는 메뉴를 하나 이상 남겨 주세요."
TEAM_CHANGED_MESSAGE = "팀이 바뀌어 따로 고른 메뉴를 지웠습니다. 새 팀 기본 메뉴를 따릅니다."
_NO_CHOICE = "팀 기본값 그대로"

#: (글, 색 이름)
_NOTE_NO_PERMISSION = ("권한이 없어 보이지 않습니다.", "red")
_NOTE_CONSTRUCTION_LOCKED = ("시공팀은 열 수 없는 화면입니다.", "red")
_NOTE_CONSTRUCTION_AS = ("AS 담당이거나 본인에게 온 AS 가 있을 때만 보입니다.", "blue")


@dataclass(frozen=True)
class MenuPick:
    """'보이는 메뉴' 칸에서 고른 것.

    Attributes:
        is_shown: 화면에 이 칸이 있었는지.
        value: 저장할 값. None 이면 팀 기본값을 따른다.
        is_team_changed: 팀이 바뀌어 따로 고른 것을 비웠는지.
    """

    is_shown: bool
    value: dict[str, list[str]] | None = None
    is_team_changed: bool = False


def audit_text(value: Mapping[str, list[str]] | None) -> str:
    """기록에 적을 글. ``팀 기본값 그대로`` 또는 ``더함: 이력 / 뺌: 대시보드 · 실측``."""
    parts = []
    for key, label in (("add", "더함"), ("remove", "뺌")):
        names = [MENU_LABELS.get(menu_id, menu_id) for menu_id in ((value or {}).get(key) or [])]
        if names:
            parts.append(f"{label}: {' · '.join(names)}")
    return " / ".join(parts) or _NO_CHOICE


def stored_value(user: User) -> dict[str, list[str]] | None:
    """이 사람이 따로 고른 줄. 팀 기본값과 다른 것이 없으면 None 이다."""
    choice = menu_choice.read_choice(user)
    return menu_choice.normalize_choice(choice.add, choice.remove)


def read_menu_pick(
    form: MultiDict[str, str],
    user: User,
    *,
    role: str,
    team: str | None,
    is_active: bool,
    as_installer: bool | None,
) -> MenuPick:
    """체크칸에서 저장할 값을 만든다. 팀을 바꾸면 따로 고른 줄을 비우고 새 팀 기본값을 따른다.

    Args:
        user: 고칠 사용자. 아직 아무 칸도 고치지 않았어야 한다.
        role: 함께 저장할 역할. ``team`` · ``is_active`` · ``as_installer`` 도 함께 저장할 값이다.

    Raises:
        Refusal: 보이는 메뉴가 하나도 남지 않는다.
    """
    if form.get(PRESENT_FIELD) != "1":
        return MenuPick(is_shown=False)
    if (user.team or None) != team:
        return MenuPick(is_shown=True, is_team_changed=True)
    after_saving = SimpleNamespace(
        id=user.id, username=user.username, name=user.name, role=role, team=team,
        is_active=is_active, as_installer=as_installer, partner_org_id=None,
    )
    selectable = menu_choice.allowed_menu_ids(after_saving)
    turned_on = frozenset(form.getlist(CHECK_FIELD)) & frozenset(MENU_IDS) & selectable
    team_key = menu_choice.team_key_of(after_saving)
    # 때에 따라 보이는 줄만 남으면 메뉴가 하나도 없는 날이 생기므로, 그 줄은 세지 않는다.
    if not menu_choice.countable_menu_ids(team_key, turned_on):
        raise Refusal(ZERO_MESSAGE, menu_on=turned_on)
    return MenuPick(is_shown=True, value=_difference(user, team_key, selectable, turned_on))


def _difference(
    user: User, team_key: str, selectable: frozenset[str], turned_on: frozenset[str]
) -> dict[str, list[str]] | None:
    """팀 기본값에서 더한 줄과 뺀 줄."""
    default = set(menu_choice.team_default_ids(team_key))
    value = menu_choice.normalize_choice(
        turned_on - default,
        (default & selectable) - turned_on,
        team_hidden=set(MENU_IDS) - default,
    )
    # 지금 고를 수 없는 줄은 화면에 체크칸이 없다. 거기 저장된 것은 끈 것이 아니므로 지킨다.
    kept = menu_choice.read_choice(user)
    kept_add, kept_remove = kept.add - selectable, kept.remove - selectable
    if not (kept_add or kept_remove):
        return value
    picked = value or {}
    return menu_choice.normalize_choice(
        set(picked.get("add", ())) | kept_add, set(picked.get("remove", ())) | kept_remove
    )


def edit_context(
    user: User, teams: Mapping[str, str], chosen: frozenset[str] | None = None
) -> dict[str, Any]:
    """사용자 수정 화면의 '보이는 메뉴' 칸에 쓸 값.

    Args:
        teams: 팀 열쇠 → 팀 이름.
        chosen: 저장하지 못해 다시 그릴 때 방금 켠 줄. None 이면 저장된 값을 보인다.
    """
    team_key = menu_choice.team_key_of(user)
    default = frozenset(menu_choice.team_default_ids(team_key))
    selectable = menu_choice.allowed_menu_ids(user)
    if chosen is None:
        choice = menu_choice.read_choice(user)
        chosen = (default | choice.add) - choice.remove
    rows = [_row(menu_id, team_key, default, selectable, chosen) for menu_id in MENU_IDS]
    countable = menu_choice.countable_menu_ids(team_key, MENU_IDS)
    return {
        "menu_rows": rows,
        "menu_team_name": teams.get(team_key, "팀 없음"),
        "menu_default_ids": [one for one in MENU_IDS if one in default and one in selectable],
        "menu_total": len(MENU_IDS),
        "menu_shown": sum(1 for row in rows if row["checked"]),
        "menu_differs": any(row["mark"] for row in rows),
        # 하나 이상 켰는지 볼 때 세지 않는 줄. 화면도 같은 검사를 한다.
        "menu_conditional": [menu_id for menu_id in MENU_IDS if menu_id not in countable],
    }


def _row(
    menu_id: str,
    team_key: str,
    default: frozenset[str],
    selectable: frozenset[str],
    chosen: frozenset[str],
) -> dict[str, Any]:
    """메뉴 한 줄. ``mark`` 는 팀 기본값보다 더했으면 plus, 뺐으면 minus 다."""
    can_pick = menu_id in selectable
    is_on = can_pick and menu_id in chosen
    mark = ""
    if can_pick and is_on != (menu_id in default):
        mark = "plus" if is_on else "minus"
    note, color = _row_note(menu_id, team_key, can_pick)
    return {
        "id": menu_id, "label": MENU_LABELS[menu_id], "selectable": can_pick, "checked": is_on,
        "mark": mark, "note": note, "note_color": color,
    }


def _row_note(menu_id: str, team_key: str, can_pick: bool) -> tuple[str, str]:
    """줄 아래 작은 글과 그 색. 적을 것이 없으면 둘 다 빈 글이다."""
    if team_key == "CONSTRUCTION" and menu_id in menu_choice._CONSTRUCTION_LOCKED:
        return _NOTE_CONSTRUCTION_LOCKED
    if team_key == "CONSTRUCTION" and menu_id == "as":
        return _NOTE_CONSTRUCTION_AS
    return ("", "") if can_pick else _NOTE_NO_PERMISSION
