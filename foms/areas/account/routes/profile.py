"""내 정보 화면의 주소."""

from flask import flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from foms.core.db import get_db
from foms.services.auth.freelancer_edit_guards import freelancer_profile_name
from foms.services.security.password_policy import set_strong_password, validate_password_strength
from foms.services.security.session_guard import SESSION_VERSION_KEY, user_session_version
from foms.web.auth.routes import log_access, login_required
from models import User


@login_required
def profile():
    """프로필 페이지 - 사용자 정보 및 비밀번호 변경."""
    user_id = session.get("user_id")
    db = get_db()
    user = db.query(User).filter(User.id == user_id).first()

    if not user:
        session.clear()
        flash("사용자를 찾을 수 없습니다. 다시 로그인해주세요.", "error")
        return redirect(url_for("auth.login"))

    if request.method == "POST":
        current_password = request.form.get("current_password")
        new_password = request.form.get("new_password")
        confirm_password = request.form.get("confirm_password")
        # J8 · 검토 A1: 켜진 프리랜서는 이름을 못 바꾼다(비밀번호는 바꾼다).
        name = freelancer_profile_name(user, request.form.get("name"))

        if not name:
            flash("이름을 입력해주세요.", "error")
            return render_template("auth/profile.html", user=user)

        try:
            user.name = name
            db.commit()

            if current_password and new_password and confirm_password:
                if not check_password_hash(user.password, current_password):
                    flash("현재 비밀번호가 일치하지 않습니다.", "error")
                    return render_template("auth/profile.html", user=user)

                if new_password != confirm_password:
                    flash("새 비밀번호가 일치하지 않습니다.", "error")
                    return render_template("auth/profile.html", user=user)

                strong_ok, strong_reason = validate_password_strength(new_password)
                if not strong_ok:
                    flash(strong_reason, "error")
                    return render_template("auth/profile.html", user=user)

                # 본인 변경도 항상 strong: 검증 통과 hash 설정 + STRONG 버전 기록.
                set_strong_password(user, new_password)
                db.commit()
                # 다른 기기 세션은 끊기고(set_strong_password) 지금 세션만 새 번호로 묶는다.
                session[SESSION_VERSION_KEY] = user_session_version(user)
                log_access("비밀번호 변경 완료", user_id)
                flash("비밀번호가 성공적으로 변경되었습니다.", "success")

            flash("프로필이 업데이트되었습니다.", "success")
            return redirect(url_for("auth.profile"))

        except Exception as e:
            db.rollback()
            flash(f"프로필 업데이트 중 오류가 발생했습니다: {str(e)}", "error")
            return render_template("auth/profile.html", user=user)

    return render_template("auth/profile.html", user=user)
