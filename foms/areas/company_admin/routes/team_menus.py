"""팀 기본 메뉴 화면의 주소."""

from __future__ import annotations

from typing import Any

from flask import redirect, render_template, request, session, url_for
from flask.typing import ResponseReturnValue

from foms.areas.company_admin.service.team_menu_boxes import (
    TEAM_NAMES,
    BoxNote,
    saved_note,
    team_menus_page,
)
from foms.areas.company_admin.service.team_menu_save import TeamMenuRefusal, save_team_menus
from foms.core.answers import done, refused
from foms.core.auth import login_required, role_required
from foms.core.db import get_db

__all__ = ["NEW_VIEWS"]


@login_required
@role_required(["ADMIN"])
def show_team_menus() -> str:
    """팀마다 보여 줄 메뉴를 고르는 화면."""
    return _draw(saved_note(request.args.get("saved", "")))


@login_required
@role_required(["ADMIN"])
def save_one_team() -> ResponseReturnValue:
    """팀 한 곳을 저장한다. 양식으로 받으면 화면을, JSON 으로 받으면 JSON 을 돌려준다."""
    if request.is_json:
        body: Any = request.get_json(silent=True)
        body = {} if body is None else body
        menus = body.get("menus")
    else:
        body = request.form
        menus = request.form.getlist("menu")
    team = str(body.get("team") or "").strip()
    if team not in TEAM_NAMES:
        return refused("알 수 없는 팀입니다.", 400) if request.is_json else redirect(url_for("team_menus.team_menus_page"))
    try:
        saved = save_team_menus(get_db(), team, menus, body.get("base_version"), session.get("user_id"))
    except TeamMenuRefusal as refusal:
        if request.is_json:
            return refused(str(refusal), refusal.status)
        return _draw(BoxNote(team, str(refusal), "error", refusal.picked)), refusal.status
    if request.is_json:
        return done(saved)
    return redirect(url_for("team_menus.team_menus_page", saved=team, _anchor=f"team-{team}"))


def _draw(note: BoxNote | None) -> str:
    return render_template("company_admin/team_menus.html", **team_menus_page(get_db(), note))


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "team_menus.team_menus_page": show_team_menus,
    "team_menus.team_menus_save": save_one_team,
}
