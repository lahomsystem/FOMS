"""역할과 팀의 이름표, 사용자 찾기, 역할로 막기."""

from functools import wraps

from flask import flash, g, has_request_context, redirect, request, session, url_for
from sqlalchemy import inspect as sa_inspect

from foms.core.company import current_company
from foms.core.db import get_db
from foms.services.post_auth_navigation import authenticated_home_url
from foms.services.security_log_writer import record_security_log as log_access
from models import User

#: 역할 코드와 화면에 보이는 이름.
ROLES = {
    'ADMIN': '관리자',
    'MANAGER': '매니저',
    'STAFF': '직원',
    'VIEWER': '뷰어'
}

#: 팀 코드와 화면에 보이는 이름. 서버가 뜰 때 한 번 정해지므로 1번 회사의 이름표다.
TEAMS = {
    'CS': current_company().cs_team_label,
    'SALES': '영업팀',
    'DRAWING': '도면팀',
    'PRODUCTION': '생산팀',
    'CONSTRUCTION': '시공팀',
    'SHIPMENT': '출고팀',
    'ACCOUNTING': '회계팀'
}


def get_user_by_username(username):
    """로그인 아이디로 사용자를 찾는다. 없으면 None 이다."""
    db = get_db()
    return db.query(User).filter(User.username == username).first()


def get_user_by_id(user_id):
    """사용자 번호로 사용자를 찾는다. 없으면 None 이다."""
    db = get_db()
    return db.query(User).filter(User.id == user_id).first()


def get_request_user(user_id):
    """:func:`get_user_by_id` 와 같은 사용자를 돌려주되, 이 요청이 이미 읽어 둔 사람이면 다시 읽지 않는다.

    요청을 시작할 때 읽은 ``g.current_user`` 가 같은 사람이고 아직 세션에 붙어 있을 때만 그대로 쓴다.
    요청 도중에 다른 사용자로 바뀌었거나 세션에서 떨어졌으면 DB 에서 찾는다.
    """
    user = getattr(g, 'current_user', None) if has_request_context() else None
    if user is not None and user_id is not None:
        state = sa_inspect(user, raiseerr=False)
        try:
            same_user = bool(
                state is not None and state.persistent and state.identity == (int(user_id),)
            )
        except (TypeError, ValueError):  # 번호가 숫자가 아니면 견주지 않고 DB 에서 찾는다
            same_user = False
        if same_user:
            return user
    return get_user_by_id(user_id)


def role_required(roles):
    """``roles`` 에 든 역할만 들여보낸다. 막은 사람은 보안 기록에 남기고 그 사람의 첫 화면으로 보낸다."""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if 'user_id' not in session:
                flash('로그인이 필요합니다.', 'error')
                return redirect(url_for('auth.login', next=request.url))

            user = get_request_user(session['user_id'])
            if not user:
                session.clear()
                flash('사용자를 찾을 수 없습니다. 다시 로그인해주세요.', 'error')
                return redirect(url_for('auth.login'))

            if user.role not in roles:
                flash('이 페이지에 접근할 권한이 없습니다.', 'error')
                log_access(f"권한 없는 접근 시도: {request.path}", user.id)
                return redirect(authenticated_home_url(user_id=user.id, request=request))

            return f(*args, **kwargs)
        return decorated_function
    return decorator
