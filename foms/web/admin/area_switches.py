"""구역 스위치 화면(``/admin/area-switches``). 관리자가 새 코드와 옛 코드를 바로 바꾼다.

이 화면은 어느 구역의 스위치에도 걸지 않는다. 구역이 깨져도 되돌릴 수 있어야 한다.
"""
from __future__ import annotations

from flask import flash, g, redirect, render_template, request, url_for
from werkzeug.wrappers import Response

from db import get_db
from foms.platform import area_switch
from foms.services.error_logging import words_for_screen
from foms.web.admin.routes import admin_bp
from foms.web.auth import log_access, login_required, role_required


@admin_bp.route("/admin/area-switches")
@login_required
@role_required(["ADMIN"])
def area_switches() -> str:
    """구역마다 지금 어느 코드로 도는지 보여 준다."""
    return render_template("admin/area_switches.html", switches=area_switch.switches(), modes=area_switch.MODES)


@admin_bp.route("/admin/area-switches", methods=["POST"])
@login_required
@role_required(["ADMIN"])
def turn_area_switch() -> Response:
    """스위치 하나를 바꾼다."""
    area, mode = request.form.get("area", ""), request.form.get("mode", "")
    try:
        before = area_switch.turn(get_db(), area, mode)
    except ValueError as err:
        flash(words_for_screen(err, "바꾸지 못했습니다. 잠시 뒤 다시 해 주세요.", "area-switch"), "error")
    else:
        log_access(f"구역 스위치 {area}: {area_switch.MODES.get(before, before)} → {area_switch.MODES[mode]}", g.current_user.id)
        flash("바꿨습니다. 몇 초 안에 모든 화면에 적용됩니다.", "success")
    return redirect(url_for("admin.area_switches"))
