"""관리자가 알림을 보내는 화면과 받을 사람 목록."""

from flask import jsonify, render_template

from foms.core.auth import login_required
from foms.core.db import get_db
from foms.web.auth import role_required
from models import User


@login_required
@role_required(["ADMIN", "MANAGER"])
def admin_notifications():
    """공지/알림 발송 페이지."""
    return render_template("admin/notifications_send.html")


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
    except Exception as exc:
        return jsonify({"success": False, "message": str(exc)}), 500
