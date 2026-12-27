"""메뉴 열한 줄의 이름과 차례, 팀 가르기, 사람이 따로 고른 줄."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any, NamedTuple, Optional

from foms.areas.frame.nav_rules import ERP_TAB_IDS

#: 화면에 서는 차례. 탭 아홉 줄(``ERP_TAB_IDS``) 뒤에 정산 · 협력사 명세서를 덧붙인다.
MENU_IDS: tuple[str, ...] = (*ERP_TAB_IDS, "settlement", "partner_statements")

#: 폰 · 태블릿 이름. 관리자가 메뉴를 고르는 화면에서도 쓴다.
MENU_LABELS: dict[str, str] = {
    "dashboard": "대시보드",
    "measurement": "실측",
    "drawing_workbench": "도면",
    "production": "생산",
    "shipment": "출고",
    "as": "AS",
    "construction": "시공",
    "completion": "완료",
    "history": "이력",
    "settlement": "정산",
    "partner_statements": "협력사 명세서",
}

#: PC 둘째 줄 이름. 폰 · 태블릿 이름과 다른 세 줄만 적는다.
MENU_PC_LABELS: dict[str, str] = {
    "drawing_workbench": "도면작업실",
    "completion": "시공 완료",
    "history": "과거 이력 검색",
}

#: 사용자 목록 화면이 묶는 팀 열쇠(``foms.web.auth.routes.TEAMS``)와 같다.
TEAM_KEYS: tuple[str, ...] = ("CS", "SALES", "DRAWING", "PRODUCTION", "CONSTRUCTION", "SHIPMENT", "ACCOUNTING")

#: ``TEAM_KEYS`` 에 없는 팀(팀 없음 · 옛 팀 값)을 묶는 열쇠.
NO_TEAM = "_NONE"
_ALL_TEAM_KEYS: tuple[str, ...] = (*TEAM_KEYS, NO_TEAM)

#: 처음 기본값: 팀마다 안 보이는 줄. 여기 없는 팀은 숨기는 줄이 없다.
FIRST_TEAM_HIDDEN: dict[str, tuple[str, ...]] = {
    "CONSTRUCTION": ("dashboard", "measurement", "drawing_workbench", "production", "history", "settlement",
                     "partner_statements"),
    "PRODUCTION": ("dashboard", "measurement", "history"),
}

#: 시공팀이 고를 수 없는 줄. 서버가 그 주소를 막는다.
_CONSTRUCTION_LOCKED: frozenset[str] = frozenset(
    {"dashboard", "measurement", "drawing_workbench", "history", "settlement", "partner_statements"})

#: 팀에 따라 보일 때도 안 보일 때도 있는 줄. "보이는 메뉴가 하나 이상"을 볼 때는 없는 것으로 친다.
_CONDITIONAL_IDS: dict[str, frozenset[str]] = {"CONSTRUCTION": frozenset({"as"})}
_MENU_ID_SET: frozenset[str] = frozenset(MENU_IDS)


class MenuChoice(NamedTuple):
    """한 사람이 따로 고른 줄 — 팀 기본값에 더한 줄과 뺀 줄."""

    add: frozenset[str]
    remove: frozenset[str]


def _ordered(ids: Iterable[str]) -> tuple[str, ...]:
    """메뉴 차례대로 세운 id. 모르는 id 는 버린다."""
    wanted = set(ids)
    return tuple(menu_id for menu_id in MENU_IDS if menu_id in wanted)


def _known(value: Any) -> frozenset[str]:
    """목록에서 아는 줄 id 만 고른다. 목록이 아니면 빈 집합."""
    if not isinstance(value, (list, tuple, set, frozenset)):
        return frozenset()
    return frozenset(item for item in value if isinstance(item, str) and item in _MENU_ID_SET)


def team_key_of(user: Any) -> str:
    """``user.team`` 이 아는 팀이면 그 팀, 아니면 :data:`NO_TEAM`. 사용자 목록 화면이 묶는 방식과 같다.

    앞뒤 빈칸과 대소문자를 다듬지 않는다. 다른 곳은 모두 저장된 글자 그대로 견주므로, 여기서만 다듬으면 같은 사람이
    화면마다 다른 팀이 된다.
    """
    team = str(getattr(user, "team", None) or "")
    return team if team in TEAM_KEYS else NO_TEAM


def countable_menu_ids(team_key: str, ids: Iterable[str]) -> frozenset[str]:
    """"보이는 메뉴가 하나 이상"을 볼 때 세는 줄. 시공팀 AS 처럼 늘 보이지는 않는 줄은 뺀다."""
    return frozenset(ids) - _CONDITIONAL_IDS.get(team_key, frozenset())


def first_default_ids(team_key: str) -> tuple[str, ...]:
    """그 팀의 처음 기본값(열한 줄에서 처음에 안 보이는 줄을 뺀 것)."""
    hidden = set(FIRST_TEAM_HIDDEN.get(team_key, ()))
    return tuple(menu_id for menu_id in MENU_IDS if menu_id not in hidden)


def read_choice(user: Any) -> MenuChoice:
    """이 사람이 따로 고른 줄. 칸이 비었거나 꼴이 이상하면 둘 다 빈 집합이고, 모르는 id 는 버린다."""
    raw = getattr(user, "menu_choice", None)
    if not isinstance(raw, dict):
        return MenuChoice(frozenset(), frozenset())
    return MenuChoice(_known(raw.get("add")), _known(raw.get("remove")))


def normalize_choice(add: Iterable[Any], remove: Iterable[Any], *,
                     team_hidden: Optional[Iterable[str]] = None) -> Optional[dict[str, list[str]]]:
    """저장할 값을 만든다. 팀 기본값과 다른 것이 없으면 ``None``(칸을 비우면 팀 기본값 그대로다).

    ``team_hidden``(그 팀의 안 보이는 줄)을 주면 이미 보이는 줄을 더하거나 이미 안 보이는 줄을 빼는 것은 버린다.
    같은 id 가 더함과 뺌에 함께 있으면 뺌이 이긴다.
    """
    added, removed = _known(list(add or ())), _known(list(remove or ()))
    added -= removed
    if team_hidden is not None:
        hidden = set(team_hidden)
        added &= hidden
        removed -= hidden
    if not added and not removed:
        return None
    return {"add": list(_ordered(added)), "remove": list(_ordered(removed))}
