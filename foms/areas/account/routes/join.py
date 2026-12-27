"""가입 신청과 비밀번호 재설정 요청의 주소."""

from flask import flash, redirect, render_template, request, session, url_for

from foms.core.access import TEAMS, get_user_by_username
from foms.core.db import get_db
from foms.services.error_logging import log_handled_exception
from foms.services.post_auth_navigation import authenticated_home_url
from foms.services.security.account_requests import (
    APPROVAL_ACTIVE,
    APPROVAL_PENDING,
    NOTIF_ACCOUNT_SIGNUP,
    notify_admins_account_event,
    submit_password_reset_request,
)
from foms.services.security.password_policy import set_strong_password, validate_password_strength
from foms.web.auth.routes import log_access
from models import User


def register():
    """ACCOUNT-SELF-01: 셀프 가입 신청.

    DB 에 사용자가 하나도 없으면 최초 관리자 부트스트랩(즉시 ADMIN·ACTIVE, 기존 동작
    유지). 그 외에는 승인 대기(PENDING·VIEWER) 계정을 만들고 관리자에게 알림을 보낸다.
    승인 전에는 로그인할 수 없다(login 게이트).

    :return: GET 폼 렌더 또는 POST 처리 후 로그인 페이지로 redirect.
    """
    if 'user_id' in session:
        return redirect(authenticated_home_url(user_id=session.get('user_id'), request=request))

    db = get_db()
    is_bootstrap = db.query(User).count() == 0

    if request.method == 'POST':
        username = (request.form.get('username') or '').strip()
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        name = (request.form.get('name') or '').strip()
        team = request.form.get('team') or None

        def _render_form():
            return render_template(
                'auth/register.html', teams=TEAMS, is_bootstrap=is_bootstrap)

        if not username or not password or not confirm_password or not name:
            flash('모든 필수 필드를 입력해주세요.', 'error')
            return _render_form()

        if len(username) < 2 or len(username) > 64:
            flash('사용자 아이디는 2~64자여야 합니다.', 'error')
            return _render_form()

        if password != confirm_password:
            flash('비밀번호가 일치하지 않습니다.', 'error')
            return _render_form()

        strong_ok, strong_reason = validate_password_strength(password)
        if not strong_ok:
            flash(strong_reason, 'error')
            return _render_form()

        if team is not None and team not in TEAMS:
            flash('유효하지 않은 팀입니다.', 'error')
            return _render_form()

        if get_user_by_username(username):
            flash('이미 존재하는 아이디입니다.', 'error')
            return _render_form()

        new_user = User(
            username=username,
            name=name,
            role='ADMIN' if is_bootstrap else 'VIEWER',
            team=None if is_bootstrap else team,
            is_active=True,
            approval_status=APPROVAL_ACTIVE if is_bootstrap else APPROVAL_PENDING,
        )
        # 새 계정은 항상 strong: 검증 통과 hash 를 설정하며 STRONG 버전을 명시 기록한다.
        set_strong_password(new_user, password)

        try:
            db.add(new_user)
            db.flush()
            new_user_id = new_user.id
            if is_bootstrap:
                db.commit()
                # 최초 관리자 부트스트랩은 계정 0명 상태에서 ADMIN 을 만드는 특권 경로다 —
                # 무기록으로 두면 "관리자가 어디서 왔는지" 추적이 불가능하다(스펙 §4 T5).
                log_access(
                    f"최초 관리자 부트스트랩 가입: {username} (ID: {new_user_id})",
                    new_user_id,
                    action='USER_BOOTSTRAP',
                    target_type='user',
                    target_id=new_user_id,
                    detail={'username': username, 'role': 'ADMIN'},
                )
                flash('관리자 계정이 성공적으로 등록되었습니다. 로그인해주세요.', 'success')
                return redirect(url_for('auth.login'))

            team_label = TEAMS.get(team, '미지정')
            notify_admins_account_event(
                db,
                notification_type=NOTIF_ACCOUNT_SIGNUP,
                title='새 가입 신청',
                message=(
                    f'{name}({username}) 님이 가입을 신청했습니다. '
                    f'희망 팀: {team_label}. 사용자 관리에서 승인/거절하세요.'
                ),
            )
            db.commit()
            log_access(f"가입 신청 접수: {username} (ID: {new_user_id})", new_user_id)
            flash('가입 신청이 접수되었습니다. 관리자 승인 후 로그인할 수 있습니다.', 'success')
            return redirect(url_for('auth.login'))
        except Exception:
            db.rollback()
            log_handled_exception("auth register commit")
            flash('가입 신청 처리 중 오류가 발생했습니다. 잠시 후 다시 시도해주세요.', 'error')
            return _render_form()

    return render_template('auth/register.html', teams=TEAMS, is_bootstrap=is_bootstrap)


def password_reset_request():
    """ACCOUNT-SELF-01: 비밀번호 재설정 요청 접수(관리자 처리형).

    계정 열거 방지: username 실존 여부와 무관하게 항상 동일한 성공 메시지를 보여주고,
    미매칭 입력도 감사용으로 기록한다. 실제 재설정은 관리자가 사용자 관리에서 수행한다.

    :return: GET 폼 렌더 또는 POST 접수 후 로그인 페이지로 redirect.
    """
    if 'user_id' in session:
        return redirect(url_for('auth.profile'))

    if request.method == 'POST':
        username = (request.form.get('username') or '').strip()
        if not username:
            flash('아이디를 입력해주세요.', 'error')
            return render_template('auth/password_reset_request.html')

        db = get_db()
        try:
            _row, created = submit_password_reset_request(
                db, username, request_ip=request.remote_addr)
            db.commit()
            if created:
                log_access(f"비밀번호 재설정 요청 접수: 입력 '{username}'")
        except Exception:
            db.rollback()
            log_handled_exception("auth password_reset_request commit")

        # 열거 방지: 매칭/중복/오류 여부와 무관하게 항상 동일 안내.
        flash('재설정 요청이 접수되었습니다. 관리자가 확인 후 처리합니다.', 'success')
        return redirect(url_for('auth.login'))

    return render_template('auth/password_reset_request.html')
