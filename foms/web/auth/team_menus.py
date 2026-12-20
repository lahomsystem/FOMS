"""팀 기본 메뉴 화면 — 관리자가 팀마다 보여 줄 메뉴를 고른다(설계서 docs/specs/2026-12-20-team-menu-choice_SPEC.md 6 · 7 · 8 · 9절).

* ``GET  /admin/team-menus``       팀 여덟 곳(7팀 + 팀 없음)의 상자를 그린다.
* ``POST /admin/team-menus/save``  팀 한 곳의 기본값을 저장한다. 폼 전송이 기본이고, JSON 요청이면 ``{success, data, error}`` 로 답한다.

판정 · 저장은 ``foms.services.common.menu_choice`` 가 한다. 여기서는 그 함수가 하지 않는 검사를 맡는다.
시공팀이 못 여는 줄은 보내온 값과 상관없이 숨김으로 저장하고, 고른 줄이 없거나 그 팀의 누군가에게 보이는 메뉴가 하나도 없게 되면 막는다(8절).
메뉴에서만 숨길 뿐이라 주소를 직접 여는 길과 서버의 권한 검사는 건드리지 않는다.
"""
from __future__ import annotations

from typing import Any, Optional

from flask import Blueprint, g, jsonify, redirect, render_template, request, url_for

from db import get_db
from foms.services.auth.freelancer_lists import is_list_freelancer
from foms.services.common import menu_choice
from foms.services.common.menu_choice import (
    CONFLICT_MESSAGE,
    MENU_IDS,
    MENU_LABELS,
    NO_TEAM,
    MenuChoiceError,
    allowed_menu_ids,
    countable_menu_ids,
    first_default_ids,
    read_choice,
    save_team_defaults,
    team_defaults_snapshot,
    team_key_of,
    version_matches,
)
from foms.services.security.account_requests import APPROVAL_ACTIVE, APPROVAL_PENDING
from foms.web.auth.routes import TEAMS, log_access, login_required, role_required
from models import User

team_menus_bp = Blueprint("team_menus", __name__)

NO_TEAM_NAME = "팀 없음"
_ZERO_MSG = "메뉴를 하나 이상 골라 주세요."
_SAVED_MSG = "{team} 기본 메뉴를 저장했습니다. 직원 화면에는 30초쯤 뒤부터 바뀝니다."
_SOMEONE_ZERO_MSG = "이렇게 저장하면 {name} 님에게 보이는 메뉴가 하나도 없습니다. 그 사람의 '보이는 메뉴'를 먼저 고쳐 주세요."

#: 시공팀 상자에서 흐리게 하는 줄(서버 문이 막는 화면) — 판정 모듈의 정본을 그대로 쓴다.
_CONSTRUCTION_LOCKED = menu_choice._CONSTRUCTION_LOCKED  # noqa: SLF001 - 비공개 상수지만 정본은 한 곳

#: 상자 순서와 이름: 사용자 목록의 팀 순서(``TEAMS``) 다음에 팀 없음.
_TEAM_ORDER: tuple[tuple[str, str], ...] = (*TEAMS.items(), (NO_TEAM, NO_TEAM_NAME))
_TEAM_NAMES: dict[str, str] = dict(_TEAM_ORDER)


def _locked(team_key: str, menu_id: str) -> bool:
    return team_key == "CONSTRUCTION" and menu_id in _CONSTRUCTION_LOCKED


def _note_kind(team_key: str, menu_id: str) -> str:
    """줄 밑에 붙이는 안내 종류 — ``locked``(빨강) · ``as``(파랑) · ``perm``(파랑) · 없으면 빈 글."""
    if _locked(team_key, menu_id):
        return "locked"
    if team_key == "CONSTRUCTION" and menu_id == "as":
        return "as"
    if menu_id in ("settlement", "partner_statements"):
        return "perm"
    return ""


def _members(db: Any) -> list[User]:
    """사용자 목록 화면이 세는 사람 — 쓰는 계정이고 가입 승인 대기가 아닌 사람."""
    users = db.query(User).filter(User.is_active.is_(True)).all()
    return [u for u in users if (getattr(u, "approval_status", None) or APPROVAL_ACTIVE) != APPROVAL_PENDING]


def _hidden_from_checked(team_key: str, checked: set[str]) -> tuple[str, ...]:
    """고른 줄(보임) → 안 보이는 줄. 시공팀의 막힌 줄은 고른 값과 상관없이 숨김이다."""
    shown = {m for m in checked if m in MENU_IDS and not _locked(team_key, m)}
    return tuple(m for m in MENU_IDS if m not in shown)


def _someone_left_empty(team_key: str, members: list[User], visible: set[str]) -> Optional[User]:
    """새 기본값으로 보이는 메뉴가 하나도 없게 되는 사람 — 없으면 ``None``.

    사람이 따로 더하고 뺀 줄과 권한(``allowed_menu_ids``)까지 따져 센다. 협력사 계정과 켜진 영업 프리랜서는 이 메뉴를 쓰지 않아 뺀다.
    시공팀의 AS 는 때에 따라 보이는 줄이라 없는 것으로 친다.
    """
    for user in members:
        if team_key_of(user) != team_key or getattr(user, "partner_org_id", None) is not None:
            continue
        if is_list_freelancer(user):
            continue
        allowed = countable_menu_ids(team_key, allowed_menu_ids(user))
        choice = read_choice(user)
        if not (((visible | choice.add) - choice.remove) & allowed):
            return user
    return None


def _build_boxes(db: Any, *, overrides: Optional[dict[str, dict[str, Any]]] = None) -> list[dict[str, Any]]:
    """화면에 그릴 팀 상자 목록. ``overrides[팀]`` 은 ``{"checked": 방금 고른 줄, "message": {...}}``(오류 뒤 다시 그릴 때)."""
    overrides = overrides or {}
    _version, hidden_by_team = team_defaults_snapshot()
    members = _members(db)
    people: dict[str, int] = {}
    own: dict[str, int] = {}
    for user in members:
        key = team_key_of(user)
        people[key] = people.get(key, 0) + 1
        choice = read_choice(user)
        if choice.add or choice.remove:
            own[key] = own.get(key, 0) + 1
    boxes: list[dict[str, Any]] = []
    for key, name in _TEAM_ORDER:
        over = overrides.get(key) or {}
        if "checked" in over:
            on = {m for m in over["checked"] if m in MENU_IDS}
        else:
            on = {m for m in MENU_IDS if m not in set(hidden_by_team.get(key, ()))}
        rows = []
        for menu_id in MENU_IDS:
            locked = _locked(key, menu_id)
            rows.append({
                "id": menu_id,
                "label": MENU_LABELS[menu_id],
                "locked": locked,
                "checked": (menu_id in on) and not locked,
                "note": _note_kind(key, menu_id),
            })
        boxes.append({
            "key": key,
            "name": name,
            "people": people.get(key, 0),
            "own": own.get(key, 0),
            "rows": rows,
            "count": sum(1 for row in rows if row["checked"]),
            "total": len(MENU_IDS),
            "first_ids": [m for m in first_default_ids(key) if not _locked(key, m)],
            "message": over.get("message"),
        })
    return boxes


def _render(db: Any, *, overrides: Optional[dict[str, dict[str, Any]]] = None, status: int = 200):
    menu_choice.clear_cache()  # 다른 프로세스가 저장한 값을 바로 보도록(관리자 화면이라 가볍다)
    version, _hidden = team_defaults_snapshot()
    html = render_template(
        "auth/team_menus.html",
        boxes=_build_boxes(db, overrides=overrides),
        version=version,
    )
    return html, status


def _json_error(message: str, status: int):
    return jsonify({"success": False, "data": None, "error": message}), status


@team_menus_bp.route("/admin/team-menus")
@login_required
@role_required(["ADMIN"])
def team_menus_page():
    db = get_db()
    menu_choice.clear_cache()
    saved = request.args.get("saved", "")
    overrides: dict[str, dict[str, Any]] = {}
    if saved in _TEAM_NAMES:
        overrides[saved] = {"message": {"kind": "ok", "text": _SAVED_MSG.format(team=_TEAM_NAMES[saved])}}
    return _render(db, overrides=overrides)


@team_menus_bp.route("/admin/team-menus/save", methods=["POST"])
@login_required
@role_required(["ADMIN"])
def team_menus_save():
    db = get_db()
    wants_json = request.is_json
    payload: Any = request.get_json(silent=True) if wants_json else request.form
    payload = payload if payload is not None else {}
    team_key = str(payload.get("team") or "").strip()
    if team_key not in _TEAM_NAMES:
        if wants_json:
            return _json_error("알 수 없는 팀입니다.", 400)
        return redirect(url_for("team_menus.team_menus_page"))
    team_name = _TEAM_NAMES[team_key]
    raw_checked = payload.get("menus") if wants_json else payload.getlist("menu")
    checked_list = raw_checked if isinstance(raw_checked, (list, tuple)) else []
    checked = {m for m in checked_list if isinstance(m, str) and m in MENU_IDS}  # 모르는 줄은 버린다
    shown = {m for m in checked if not _locked(team_key, m)}
    base_version = payload.get("base_version")

    def fail(message: str, status: int):
        if wants_json:
            return _json_error(message, status)
        overrides = {team_key: {"checked": shown, "message": {"kind": "error", "text": message}}}
        return _render(db, overrides=overrides, status=status)

    def conflict(message: str):
        """그사이 다른 사람이 저장했다 — 이 팀 상자도 저장된 값 · 새 version 으로 다시 그린다.

        방금 고른 체크를 새 version 과 함께 되돌려 주면 [저장] 을 한 번 더 눌렀을 때 남의 저장을 말없이 덮는다.
        """
        if wants_json:
            return _json_error(message, 409)
        menu_choice.clear_cache()
        overrides = {team_key: {"message": {"kind": "error", "text": message}}}
        return _render(db, overrides=overrides, status=409)

    menu_choice.clear_cache()
    if not version_matches(base_version, team_defaults_snapshot()[0]):  # 검사 앞서 한 번 더 — 낡은 화면의 체크가 새 version 으로 돌아가지 않게
        return conflict(CONFLICT_MESSAGE)
    if not countable_menu_ids(team_key, shown):  # 시공팀 AS 는 때에 따라 보이는 줄이라 세지 않는다(설계서 8절)
        return fail(_ZERO_MSG, 400)
    left_empty = _someone_left_empty(team_key, _members(db), shown)
    if left_empty is not None:
        who = (left_empty.name or left_empty.username or "").strip() or "이름 없는 사용자"
        return fail(_SOMEONE_ZERO_MSG.format(name=who), 400)

    _old_version, old_hidden_by_team = team_defaults_snapshot()
    new_hidden = _hidden_from_checked(team_key, shown)
    try:
        version, _value = save_team_defaults(db, {team_key: new_hidden}, base_version=base_version)
        old_hidden = set(old_hidden_by_team.get(team_key, ()))
        newly_shown = [m for m in MENU_IDS if m in old_hidden and m not in new_hidden]
        newly_hidden = [m for m in MENU_IDS if m not in old_hidden and m in new_hidden]
        if newly_shown or newly_hidden:  # 바뀐 줄이 없으면 감사 기록을 남기지 않는다(설계서 9절)
            log_access(
                f"팀 기본 메뉴 저장: {team_name}",
                getattr(g.get("current_user"), "id", None),
                auto_commit=False,
                action="TEAM_MENU_UPDATE",
                target_type="team",
                detail={
                    "team": team_name,
                    "team_key": team_key,
                    "newly_shown": newly_shown,
                    "newly_hidden": newly_hidden,
                },
                db=db,
            )
        db.commit()
    except MenuChoiceError as exc:
        db.rollback()
        menu_choice.clear_cache()
        if exc.status == 409:
            return conflict(str(exc))
        return fail(str(exc), exc.status)
    menu_choice.clear_cache()
    if wants_json:
        return jsonify({
            "success": True,
            "data": {"team": team_key, "version": version, "hidden": list(new_hidden),
                     "newly_shown": newly_shown, "newly_hidden": newly_hidden},
            "error": None,
        })
    return redirect(url_for("team_menus.team_menus_page", saved=team_key) + f"#team-{team_key}")
