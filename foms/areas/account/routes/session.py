"""로그인 · 로그아웃 · 다른 사람으로 보기의 주소."""

from datetime import datetime, timezone
from urllib.parse import urlsplit

from flask import abort, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from foms.core.access import get_user_by_id, get_user_by_username
from foms.core.db import get_db
from foms.services.post_auth_navigation import (
    authenticated_home_url,
    is_production_home_user,
    normalize_internal_next_url,
    production_home_url,
    resolve_post_login_redirect,
)
from foms.services.security.account_requests import APPROVAL_ACTIVE, APPROVAL_PENDING
from foms.services.security.auth_rate.login_lockout import (
    LOCK_SCOPE_ACCOUNT,
    clear_login_failures,
    is_login_locked,
    login_account_lockout_threshold,
    login_lockout_seconds,
    login_lockout_threshold,
    register_login_failure,
)
from foms.services.security.session_guard import (
    IMPERSONATOR_VERSION_KEY,
    SESSION_ID_KEY,
    SESSION_VERSION_KEY,
    bump_session_version,
    pin_session,
    revoke_session,
    user_session_version,
)
from foms.web.auth.routes import log_access, login_required
from models import User


def update_last_login(user_id):
    """Update the last login timestamp for a user as UTC-naive DB time."""
    try:
        db = get_db()
        user = db.query(User).filter(User.id == user_id).first()
        if user:
            user.last_login = datetime.now(timezone.utc).replace(tzinfo=None)
            db.commit()
    except Exception:
        db.rollback()


def _build_next_param():
    """로그인 후 돌아갈 상대 경로를 생성한다(절대 URL 사용 금지)."""
    path = request.path or url_for('order_pages.index')
    try:
        query_string = request.query_string.decode('utf-8', errors='ignore')
    except Exception:
        query_string = ''
    return f"{path}?{query_string}" if query_string else path


def _normalize_next_url(raw_next):
    """next 파라미터를 안전한 내부 경로로 정규화."""
    fallback = url_for('order_pages.index')
    return normalize_internal_next_url(raw_next, fallback=fallback)


def _login_locked_response(next_url: str) -> tuple[str, int, dict[str, str]]:
    """잠긴 로그인 시도((아이디, IP) 잠금 또는 계정 잠금)를 429 로 되돌린다.

    429 를 쓰는 이유: 브라우저·역방향 프록시·모니터링이 모두 "너무 잦은 시도" 로 읽는
    표준 코드다. 200 으로 내보내면 무차별 대입기가 잠금과 단순 실패를 구분하지 못해
    계속 두드리고, 운영자는 그래프에서 잠금 구간을 볼 수 없다. ``Retry-After`` 는 429 의
    표준 짝이다(잠금 시간 상한 — 남은 시간이 아니라 전체 잠금 시간). 두 잠금이 같은 응답이라
    어느 쪽이 걸렸는지, 계정이 있는지는 드러나지 않는다.

    :param next_url: 로그인 후 돌아갈 내부 경로(폼에 그대로 실어 준다).
    :return: (렌더된 로그인 화면, 429, ``Retry-After`` 헤더) 튜플.
    """
    lock_seconds = login_lockout_seconds()
    flash(
        f'로그인 시도가 너무 많아 잠시 잠겼습니다. {lock_seconds // 60}분 뒤 다시 시도해주세요.',
        'error',
    )
    return (
        render_template('auth/login.html', next_url=next_url),
        429,
        {'Retry-After': str(lock_seconds)},
    )


def _note_login_failure(username: str, user_id: int | None) -> bool:
    """실패 1건을 카운터에 반영하고, 이번 실패로 새로 잠겼으면 ``LOGIN_LOCKED`` 를 남긴다.

    T8 규약을 그대로 따른다 — 로그인 감사는 대상(target)이 없고, **비밀번호는 원문·해시
    어떤 형태로도 detail 에 넣지 않는다**. 카운터가 fail-open 이라 저장소 장애 시에는
    항상 ``False`` 가 돌아오고 감사도 남지 않는다(그 사실은 카운터 쪽이 warning 으로 남긴다).

    ``scope`` 는 새로 잠긴 범위다 — ``ip``(같은 자리에서 연속 실패) 또는 ``account``(IP 와
    무관하게 이 아이디로 연속 실패, 2026-10-19 설계서). ``account`` 가 잦으면 누군가 IP 를
    바꿔 가며 이 아이디를 노린다는 신호다.

    :param username: 시도에 쓰인 아이디 원문(계정 존재 여부와 무관).
    :param user_id: 존재하는 계정이면 그 id, 계정이 없으면 ``None``.
    :return: 이번 실패로 새로 잠겼으면 ``True``.
    """
    scope = register_login_failure(username)
    if scope is None:
        return False
    if scope == LOCK_SCOPE_ACCOUNT:
        threshold, where = login_account_lockout_threshold(), '계정 기준'
    else:
        threshold, where = login_lockout_threshold(), '같은 접속 위치'
    log_access(f"로그인 잠금: 사용자 {username} ({where} 연속 실패 {threshold}회)", user_id,
               action='LOGIN_LOCKED',
               detail={'reason': 'lockout_threshold', 'username': username, 'scope': scope,
                       'threshold': threshold, 'lock_seconds': login_lockout_seconds()})
    return True


def login():
    session_user_id = session.get('user_id')
    if session_user_id:
        try:
            existing_user = get_user_by_id(session_user_id)
        except Exception:
            existing_user = None

        if existing_user and existing_user.is_active:
            return redirect(authenticated_home_url(user_id=session_user_id, request=request))

        session.clear()
        flash('기존 로그인 세션이 만료되어 다시 로그인해주세요.', 'warning')

    next_url = _normalize_next_url(request.values.get('next'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        if not username or not password:
            flash('아이디와 비밀번호를 모두 입력해주세요.', 'error')
            return render_template('auth/login.html', next_url=next_url)

        # AUTH-LOGIN-LOCK-01: 잠금 판정은 자격증명을 만지기 **전**에 온다 — 잠긴 쌍에는
        # 비밀번호 해시 계산도, 계정 존재 여부도 내주지 않는다. 판정 자체가 fail-open 이라
        # 저장소가 죽으면 잠기지 않은 것으로 보고 로그인은 그대로 진행된다.
        if is_login_locked(username):
            return _login_locked_response(next_url)
        
        user = get_user_by_username(username)
        
        # T8: 로그인 감사는 대상(target)이 없는 행위다 — action + 실패 사유만 구조화한다.
        # 비밀번호는 원문·해시 어떤 형태로도 detail 에 넣지 않는다.
        if not user:
            log_access(f"로그인 실패: 사용자 {username} (계정 없음)",
                       action='LOGIN_FAIL',
                       detail={'reason': 'unknown_username', 'username': username})
            if _note_login_failure(username, None):
                return _login_locked_response(next_url)
            flash('아이디 또는 비밀번호가 일치하지 않습니다.', 'error')
            return render_template('auth/login.html', next_url=next_url)

        if not user.is_active:
            log_access(f"로그인 실패: 비활성화된 계정 {username} (ID: {user.id})", user.id,
                       action='LOGIN_FAIL',
                       detail={'reason': 'inactive_account', 'username': username})
            if _note_login_failure(username, user.id):
                return _login_locked_response(next_url)
            flash('비활성화된 계정입니다. 관리자에게 문의하세요.', 'error')
            return render_template('auth/login.html', next_url=next_url)

        if not check_password_hash(user.password, password):
            log_access(f"로그인 실패: 사용자 {username} (ID: {user.id}) (비밀번호 오류)", user.id,
                       action='LOGIN_FAIL',
                       detail={'reason': 'bad_password', 'username': username})
            if _note_login_failure(username, user.id):
                return _login_locked_response(next_url)
            flash('아이디 또는 비밀번호가 일치하지 않습니다.', 'error')
            return render_template('auth/login.html', next_url=next_url)

        # 비밀번호 대조를 통과한 시점이 "이 행위자가 자격증명을 쥐고 있다" 는 증거다.
        # 승인 대기(PENDING)로 뒤에서 막히더라도 그때까지의 실패는 더 이상 공격의 증거가
        # 아니므로 여기서 지운다(근거: clear_login_failures docstring).
        clear_login_failures(username)

        # ACCOUNT-SELF-01: 승인 대기 계정 로그인 차단. 비밀번호 검증 **후**에만 상태를
        # 노출해 계정 소유자에게만 대기 사실을 알린다(타인 열거 방지).
        if (user.approval_status or APPROVAL_ACTIVE) == APPROVAL_PENDING:
            log_access(f"로그인 거부: 승인 대기 계정 {username} (ID: {user.id})", user.id,
                       action='LOGIN_FAIL',
                       detail={'reason': 'pending_approval', 'username': username})
            flash('가입 승인 대기 중입니다. 관리자 승인 후 로그인할 수 있습니다.', 'warning')
            return render_template('auth/login.html', next_url=next_url)

        session['user_id'] = user.id
        session['username'] = user.username
        session['role'] = user.role
        pin_session(session, user)
        session.permanent = True
        
        update_last_login(user.id)
        log_access(f"로그인 성공: 사용자 {user.username} (ID: {user.id})", user.id,
                   action='LOGIN_OK', detail={'username': user.username})

        flash(f'{user.name}님, 환영합니다!', 'success')
        next_url = resolve_post_login_redirect(request.values.get('next'), user_id=user.id, request=request)
        return redirect(next_url)
    
    return render_template('auth/login.html', next_url=next_url)


def logout():
    if 'user_id' in session:
        user_id = session['user_id']
        username = session.get('username', 'Unknown')
        # SESSION-REVOKE-01: 이 세션 표지를 회수해 복사된 같은 쿠키도 끊는다(다른 기기는 그대로).
        # 표지가 없는 옛 세션(기능 배포 전 로그인)은 골라 끊을 수 없어 그 계정 세션을 모두 끊는다.
        # 폴링 응답이 쿠키를 다시 쓰지 않도록 요청 중에 표지를 심지는 않는다(SESSION-COOKIE-01).
        sid = session.get(SESSION_ID_KEY)
        for owner_id in {user_id, session.get('impersonating_from')} - {None}:
            owner = get_user_by_id(owner_id)
            if owner is None:
                continue
            if sid:
                revoke_session(owner, sid)
            else:
                bump_session_version(owner)
        session.clear()
        log_access(f"로그아웃: 사용자 {username} (ID: {user_id})", user_id)
        
        flash('로그아웃되었습니다.', 'success')
    
    return redirect(url_for('auth.login'))


@login_required
def switch_user(target_user_id):
    """관리자가 다른 사용자로 전환(드롭다운 아이디 이동).

    POST 전용이며 공용 write guard(WRITE-GUARD-01)의 CSRF/Origin 검증을 소비한다.
    권한은 ADMIN 세션만 허용하고 그 외에는 302 리다이렉트가 아니라 **403** 으로 차단한다
    (공유 ``role_required`` 데코레이터를 재사용하지 않는 이유: delete 등 다른 관리자 route 의
    리다이렉트 동작을 바꾸지 않기 위해 이 route 에만 국소로 권한 게이트를 둔다).

    :param target_user_id: 전환할 대상 사용자 id.
    :return: 전환 성공 시 대상 홈으로 302, 권한 없으면 403.
    """
    actor = g.current_user
    if not actor or actor.role != 'ADMIN':
        actor_id = getattr(actor, 'id', None)
        log_access(
            f"switch-user 권한 없는 시도 (요청자 ID:{actor_id}, 대상 ID:{target_user_id})",
            actor_id,
        )
        abort(403)
    admin_id = actor.id
    target = get_user_by_id(target_user_id)
    if not target:
        flash('대상 사용자를 찾을 수 없습니다.', 'error')
        return redirect(request.referrer or url_for('order_pages.index'))
    if not target.is_active:
        flash('비활성화된 사용자로 전환할 수 없습니다.', 'error')
        return redirect(request.referrer or url_for('order_pages.index'))
    if target_user_id == admin_id:
        flash('이미 본인 계정입니다.', 'info')
        return redirect(request.referrer or url_for('order_pages.index'))
    # 전환 전 관리자 저장 (원래 관리자로 돌아가기용)
    session['impersonating_from'] = admin_id
    session[IMPERSONATOR_VERSION_KEY] = user_session_version(actor)
    session['user_id'] = target.id
    session['username'] = target.username
    session['role'] = target.role
    session[SESSION_VERSION_KEY] = user_session_version(target)
    # T8: 계정 전환은 "관리자(actor)가 대상 계정(target)의 권한을 빌리는" 특권 행위다.
    log_access(f"관리자(ID:{admin_id})가 사용자로 전환: {target.username} (ID:{target.id})", admin_id,
               action='IMPERSONATE', target_type='user', target_id=target.id,
               detail={'target_username': target.username})
    flash(f'{target.name}({target.username})님으로 전환되었습니다.', 'success')
    # 시공팀 전환 시 출고 대시보드로 직접 이동 (이중 리다이렉트 방지)
    if target.team == 'CONSTRUCTION':
        return redirect(url_for('erp_shipment_page.erp_shipment_dashboard'))
    if is_production_home_user(target):
        # 생산팀 전환은 referrer 보다 생산 홈(설계서 §12, D12) — 컨트롤타워로 돌아가면 403 상자(F-01).
        return redirect(production_home_url())
    return redirect(request.referrer or authenticated_home_url(user_id=target.id, request=request))


@login_required
def switch_back():
    """전환된 관리자가 원래 관리자 계정으로 복귀."""
    admin_id = session.get('impersonating_from')
    if not admin_id:
        flash('전환된 상태가 아닙니다.', 'info')
        return redirect(url_for('order_pages.index'))
    admin = get_user_by_id(admin_id)
    if not admin:
        session.pop('impersonating_from', None)
        flash('원래 관리자 정보를 찾을 수 없습니다. 로그인해 주세요.', 'error')
        return redirect(url_for('auth.logout'))
    impersonated_id = session.get('user_id')
    session.pop('impersonating_from', None)
    session[SESSION_VERSION_KEY] = session.pop(IMPERSONATOR_VERSION_KEY, user_session_version(admin))
    session['user_id'] = admin.id
    session['username'] = admin.username
    session['role'] = admin.role
    # back 감사: 원 관리자(original actor) 귀속 + 어떤 계정에서 복귀했는지(전환 계정) 추적.
    log_access(
        f"관리자 복귀: {admin.username} (ID:{admin.id}) — 전환 계정 ID:{impersonated_id}에서 복귀",
        admin.id,
    )
    flash(f'관리자({admin.name}) 계정으로 복귀했습니다.', 'success')
    # 협력사 화면(/partner…)에서 돌아오면 그 화면은 협력사 전용이라 관리자에겐 막힌다 → 협력사 관리로.
    if urlsplit(request.referrer or '').path.startswith('/partner'):
        return redirect(url_for('admin.partners'))
    return redirect(request.referrer or url_for('order_pages.index'))
