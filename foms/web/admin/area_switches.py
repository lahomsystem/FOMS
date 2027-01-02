"""구역 스위치 화면(``/admin/area-switches``). 관리자가 새 코드와 옛 코드를 바로 바꾼다.

이 화면은 어느 구역의 스위치에도 걸지 않는다. 구역이 깨져도 되돌릴 수 있어야 한다.
"""
from __future__ import annotations

from flask import current_app, flash, g, redirect, render_template, request, url_for
from werkzeug.wrappers import Response

from db import get_db
from foms.platform import area_return, area_switch, login_preview, new_areas
from foms.services.error_logging import words_for_screen
from foms.web.admin.routes import admin_bp
from foms.web.auth import log_access, login_required, role_required


@admin_bp.route("/admin/area-switches")
@login_required
@role_required(["ADMIN"])
def area_switches() -> str:
    """구역마다 지금 어느 코드로 도는지 보여 준다."""
    broken = {area: why.partition(":")[0] for area, why in new_areas.failures(current_app).items()}  # 오류 글에는 접속 주소가 섞일 수 있다
    return render_template("admin/area_switches.html", switches=area_switch.switches(), modes=area_switch.MODES,
                           has_page=area_switch.has_page, broken=broken, returned=area_return.returned(), has_new_login=_has_new_login(),
                           is_login_previewed=login_preview.is_on())


@admin_bp.route("/admin/area-switches", methods=["POST"])
@login_required
@role_required(["ADMIN"])
def turn_area_switch() -> Response:
    """스위치 하나를 바꾼다. 새 로그인 화면을 먼저 보는 단추도 여기로 온다."""
    if "login_preview" in request.form:
        return _preview_login(on=request.form["login_preview"] == "on")
    area, mode = request.form.get("area", ""), request.form.get("mode", "")
    try:
        before = area_switch.turn(get_db(), area, mode)
    except ValueError as err:
        flash(words_for_screen(err, "바꾸지 못했습니다. 잠시 뒤 다시 해 주세요.", "area-switch"), "error")
    else:
        log_access(f"구역 스위치 {area}: {area_switch.MODES.get(before, before)} → {area_switch.MODES[mode]}", g.current_user.id)
        flash("바꿨습니다. 몇 초 안에 모든 화면에 적용됩니다.", "success")
    return redirect(url_for("admin.area_switches"))


def _has_new_login() -> bool:
    """관리자가 먼저 볼 새 로그인 화면이 있는가. 바깥 틀만 새것이면 로그인 화면은 옛것이라 볼 것이 없다."""
    modes = {area: mode for area, _title, mode in area_switch.switches()}
    return modes.get("account", "old") != "old" and "admin" in [modes.get(area) for area in login_preview.AREAS]


def _preview_login(*, on: bool) -> Response:
    response = redirect(url_for("admin.area_switches"))
    login_preview.turn(response, on=on)
    log_access(f"새 로그인 화면 먼저 보기: {'켬' if on else '끔'}", g.current_user.id)
    flash("하루 동안 이 브라우저에서는 새 로그인 화면이 나옵니다. 로그아웃하면 바로 보입니다." if on
          else "이 브라우저에서도 이제 다른 사람과 같은 로그인 화면이 나옵니다.", "success")
    return response
