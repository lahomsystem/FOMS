"""사용자 수정 화면 '보이는 메뉴' 칸 — 폼 읽기 · 화면 줄 만들기(설계서 2026-12-20 팀별 메뉴 고르기 6 · 7-2 · 8절).

'받을 알림' 칸(``_notification_off_from_form``)과 같은 틀이다. 숨은 칸 ``menu_form_present`` 가 있을 때만 이 칸을 다루고(칸이 없는 옛 폼은
지금 값을 지킨다), 체크칸 이름은 ``menu_on``(보이게 켠 줄 id 들). 서버가 팀 기본값과 견줘 더한 줄 · 뺀 줄만 저장한다.
"""
from __future__ import annotations

from types import SimpleNamespace
from typing import Any, Mapping, Optional

# 주의: 판정 함수 모듈(foms.services.common.menu_choice)은 함수 안에서 불러온다. 이 모듈은 foms.web.auth.routes 가 맨 위에서 불러 오는데,


#: 폼에 이 칸이 있다는 표지(숨은 칸 이름).
PRESENT_FIELD = "menu_form_present"
#: 보이게 켠 줄 id 들(체크칸 이름).
CHECK_FIELD = "menu_on"

ZERO_MESSAGE = "보이는 메뉴를 하나 이상 남겨 주세요."
TEAM_CHANGED_MESSAGE = "팀이 바뀌어 따로 고른 메뉴를 지웠습니다. 새 팀 기본 메뉴를 따릅니다."
NOTE_NO_PERMISSION = "권한이 없어 보이지 않습니다."
NOTE_CONSTRUCTION_LOCKED = "시공팀은 열 수 없는 화면입니다."
NOTE_CONSTRUCTION_AS = "AS 담당이거나 본인에게 온 AS 가 있을 때만 보입니다."


def _mc():
    """판정 함수 모듈(함수 안에서 불러온다 — 위 주의)."""
    from foms.services.common import menu_choice
    return menu_choice


def audit_text(value: Any) -> str:
    """감사 글에 적는 모습 — ``팀 기본값 그대로`` 또는 ``더함: 이력 / 뺌: 대시보드 · 실측``."""
    if not value:
        return "팀 기본값 그대로"
    parts = []
    for key, label in (("add", "더함"), ("remove", "뺌")):
        names = [_mc().MENU_LABELS.get(menu_id, menu_id) for menu_id in (value.get(key) or [])]
        if names:
            parts.append(f"{label}: {' · '.join(names)}")
    return " / ".join(parts) or "팀 기본값 그대로"


def stored_value(user: Any) -> Optional[dict[str, list[str]]]:
    """감사 스냅샷에 넣는 값 — 사람이 따로 고른 줄(없거나 차이가 없으면 ``None``)."""
    mc = _mc()
    choice = mc.read_choice(user)
    return mc.normalize_choice(choice.add, choice.remove)


def _saving_user(user: Any, role: Optional[str], team: Optional[str], is_active: bool, as_installer: Any) -> Any:
    """저장할 값으로 채운 모습(행은 건드리지 않는다) — 권한으로 열 수 있는 줄을 가릴 때만 쓴다."""
    return SimpleNamespace(id=user.id, username=user.username, name=user.name, role=role, team=team,
                           is_active=is_active, as_installer=as_installer, partner_org_id=None)


def menu_choice_from_form(form: Mapping[str, Any], user: Any, *, role: Optional[str], team: Optional[str],
                          is_active: bool, as_installer: Any) -> tuple[bool, Optional[dict[str, list[str]]], Optional[str],
                                                                       frozenset[str], bool]:
    """폼의 '보이는 메뉴' 체크칸들 → 저장할 값.

    :param form: ``request.form`` (``getlist`` 를 가진 것).
    :param user: 고칠 사용자 행(아직 건드리기 전).
    :param role: 이번에 저장할 역할.
    :param team: 이번에 저장할 팀 글(NULL = 팀 없음).
    :param is_active: 이번에 저장할 활성 여부.
    :param as_installer: 이번에 저장할 AS 담당 칸.
    :return: ``(이 칸을 다루는지, 저장할 값 또는 None = 팀 기본값 그대로, 막는 이유 글 또는 None, 관리자가 켠 줄, 팀이 바뀌어 비웠는지)``.
    """
    if form.get(PRESENT_FIELD) != "1":
        return False, None, None, frozenset(), False
    mc = _mc()
    MENU_IDS = mc.MENU_IDS
    turned_on = frozenset(form.getlist(CHECK_FIELD)) & frozenset(MENU_IDS)
    if (user.team or None) != (team or None):  # 팀을 바꿨다 — 따로 고른 줄은 지우고 새 팀 기본값을 따른다
        return True, None, None, turned_on, True
    saving = _saving_user(user, role, team, is_active, as_installer)
    selectable = mc.allowed_menu_ids(saving)
    turned_on &= selectable  # 못 고르는 줄은 값이 와도 무시한다
    team_key = mc.team_key_of(saving)
    if not mc.countable_menu_ids(team_key, turned_on):  # 때에 따라 보이는 줄(시공팀 AS)만 남아도 0개로 친다(설계서 8절)
        return True, None, ZERO_MESSAGE, turned_on, False
    default = set(mc.team_default_ids(team_key))
    team_hidden = set(MENU_IDS) - default
    add = turned_on - default
    remove = (default & selectable) - turned_on
    value = mc.normalize_choice(add, remove, team_hidden=team_hidden)
    # 지금 못 고르는 줄(AS 가 안 보이는 때의 시공팀 AS · 권한이 잠깐 빠진 정산 등)은 화면에 체크칸이 없다. 거기 이미 적힌 더함 · 뺌은 그대로 둔다.
    kept = mc.read_choice(user)
    kept_add, kept_remove = kept.add - selectable, kept.remove - selectable
    if kept_add or kept_remove:
        value = mc.normalize_choice(set((value or {}).get("add", ())) | kept_add, set((value or {}).get("remove", ())) | kept_remove)
    return True, value, None, turned_on, False


def _row_note(menu_id: str, team_key: str, selectable: bool, locked_ids: Any) -> tuple[str, str]:
    """줄 아래 작은 글 → ``(글, 색 이름)``. 글이 없으면 빈 글."""
    if team_key == "CONSTRUCTION" and menu_id in locked_ids:
        return NOTE_CONSTRUCTION_LOCKED, "red"
    if team_key == "CONSTRUCTION" and menu_id == "as":
        return NOTE_CONSTRUCTION_AS, "blue"
    if not selectable:
        return NOTE_NO_PERMISSION, "red"
    return "", ""


def edit_context(user: Any, teams: Mapping[str, str], chosen: Optional[frozenset[str]] = None) -> dict[str, Any]:
    """사용자 수정 화면에 넘기는 '보이는 메뉴' 칸 재료.

    :param user: 고칠 사용자 행.
    :param teams: 팀 열쇠 → 팀 이름.
    :param chosen: 저장을 막고 다시 그릴 때 관리자가 방금 켠 줄(없으면 저장된 값에서 센다).
    :return: ``menu_rows``(줄마다 dict) · ``menu_team_name`` · ``menu_default_ids`` · ``menu_total`` · ``menu_shown`` · ``menu_differs`` · ``menu_conditional``.
    """
    mc = _mc()
    MENU_IDS = mc.MENU_IDS
    team_key = mc.team_key_of(user)
    default = frozenset(mc.team_default_ids(team_key))
    selectable = mc.allowed_menu_ids(user)
    if chosen is None:
        choice = mc.read_choice(user)
        chosen = ((default | choice.add) - choice.remove) & selectable
    rows = []
    differs = False
    for menu_id in MENU_IDS:
        can = menu_id in selectable
        on = can and menu_id in chosen
        mark = ""
        if can and on != (menu_id in default):
            mark = "plus" if on else "minus"
            differs = True
        note, color = _row_note(menu_id, team_key, can, mc._CONSTRUCTION_LOCKED)
        rows.append({"id": menu_id, "label": mc.MENU_LABELS[menu_id], "selectable": can, "checked": on, "mark": mark,
                     "note": note, "note_color": color})
    return {
        "menu_rows": rows,
        "menu_team_name": teams.get(team_key, "팀 없음"),
        "menu_default_ids": [menu_id for menu_id in MENU_IDS if menu_id in default and menu_id in selectable],
        "menu_total": len(MENU_IDS),
        "menu_shown": sum(1 for row in rows if row["checked"]),
        "menu_differs": differs,
        # "하나 이상" 검사에서 세지 않는 줄(때에 따라 보이는 줄) — 화면 스크립트가 같은 검사를 한다.
        "menu_conditional": [menu_id for menu_id in MENU_IDS if menu_id not in mc.countable_menu_ids(team_key, MENU_IDS)],
    }
