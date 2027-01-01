"""관리자 Blueprint.

/admin - 관리자 페이지
/admin/update_menu - 메뉴 구성 업데이트
/admin/notifications - 공지/알림 발송 화면
"""

import os

from flask import Blueprint, jsonify, redirect, render_template, request, session, url_for, flash

from foms.web.auth import get_user_by_id, log_access, login_required, role_required
from db import get_db
from foms.services.error_logging import log_handled_exception
from foms.services.menu_config import invalidate_menu_config_cache
from models import User

admin_bp = Blueprint("admin", __name__, url_prefix="")


@admin_bp.route("/admin")
@login_required
@role_required(["ADMIN"])
def admin():
    """관리자 페이지."""
    return render_template("admin/admin.html")


@admin_bp.route("/admin/update_menu", methods=["POST"])
@login_required
@role_required(["ADMIN"])
def update_menu():
    """메뉴 구성 업데이트."""
    try:
        menu_config = request.form.get("menu_config")
        if menu_config:
            os.makedirs("data/admin", exist_ok=True)
            with open("data/admin/menu_config.json", "w", encoding="utf-8") as file_obj:
                file_obj.write(menu_config)

            invalidate_menu_config_cache()

            user_for_log = get_user_by_id(session.get("user_id"))
            user_name_for_log = user_for_log.name if user_for_log else "Unknown user"
            log_access(
                f"메뉴 설정 업데이트 - 담당자: {user_name_for_log} (ID: {session.get('user_id')})",
                session.get("user_id"),
            )

            flash("메뉴 구성이 업데이트되었습니다.", "success")
        else:
            flash("메뉴 구성을 입력해주세요.", "error")
    except Exception:
        log_handled_exception("admin menu save")
        flash("메뉴를 저장하지 못했습니다. 고친 내용을 다시 적고 저장해 주세요.", "error")

    return redirect(url_for("admin.admin"))


@admin_bp.route("/admin/notifications")
@login_required
@role_required(["ADMIN", "MANAGER"])
def admin_notifications():
    """공지/알림 발송 페이지."""
    return render_template("admin/notifications_send.html")


@admin_bp.route("/admin/api/users", methods=["GET"])
@login_required
@role_required(["ADMIN", "MANAGER"])
def admin_api_users():
    """사용자 목록 API (알림 발송 대상 선택용)."""
    try:
        db = get_db()
        users = db.query(User.id, User.name, User.team, User.role).order_by(User.name).limit(500).all()
        return jsonify(
            {
                "success": True,
                "users": [
                    {"id": user.id, "name": user.name, "team": user.team, "role": user.role}
                    for user in users
                ],
            }
        )
    except Exception:
        log_handled_exception("users")
        return jsonify({"success": False, "message": "사용자 목록을 불러오지 못했습니다. 잠시 뒤 다시 해 주세요."}), 500
