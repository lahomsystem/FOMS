"""Auth blueprint and helpers (canonical; SFC-B11B)."""

from flask import Blueprint, render_template, request, redirect, url_for, flash, session, current_app, g, abort, has_request_context
from functools import wraps
from datetime import datetime, timezone
from typing import Any
import logging
import re
from types import SimpleNamespace
from urllib.parse import urlsplit
from sqlalchemy import case, inspect as sa_inspect, or_
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash

from db import get_db
from models import PasswordResetRequest, ProductionPartMark, User
from foms.services.datetime_kst import now_utc_naive
from foms.services.security.account_requests import (
    APPROVAL_ACTIVE,
    APPROVAL_PENDING,
    NOTIF_ACCOUNT_SIGNUP,
    RESET_DISMISSED,
    RESET_DONE,
    RESET_PENDING,
    notify_admins_account_event,
    submit_password_reset_request,
)
from foms.services.security_log_writer import record_security_log
from foms.services.auth.freelancer_edit_guards import freelancer_profile_name
from foms.services.channel_manager_room import normalize_channel_group_id
from foms.services.notifications.choice_catalog import (
    normalize_off as normalize_notif_off,
    read_off as read_notif_off,
    shown_groups,
    shown_keys,
    validate_off as validate_notif_off,
)
from foms.services.user_deletion import (
    UserDeletionBlockedError,
    deactivate_user_preserving_audit,
    detach_user_references_for_deactivate,
    detach_user_references_for_delete,
)
from foms.services.production.factory_constants import (
    FACTORY_2,
    FACTORY_LABELS,
    account_production_factory,
    factory_label,
    normalize_factory,
    production_factory_for_team,
    stored_production_factory,
)
from foms.services.production import mark_crew
from foms.services.production.lang import EN as LANG_EN
from foms.services.production.lang import KO as LANG_KO
from foms.services.production.lang import column_value as lang_column_value
from foms.services.production.lang import normalize_lang, stored_lang
from foms.services.production.part_mark_rules import subject_particle
from foms.services.production.part_constants import (
    PRODUCTION_PART_DEFS,
    account_production_lead,
    account_production_parts,
    normalize_production_parts,
    pen_flag_for,
    production_lead_for_team,
    production_part_columns,
    production_parts_label,
    stored_production_lead,
    stored_production_parts,
)
from foms.services.construction.as_installer import (
    account_as_installer,
    as_installer_for_team,
    stored_as_installer,
)
from foms.web.auth.menu_choice_form import (
    TEAM_CHANGED_MESSAGE as MENU_TEAM_CHANGED_MESSAGE,
    audit_text as menu_audit_text,
    edit_context as menu_edit_context,
    menu_choice_from_form,
    stored_value as menu_stored_value,
)
from foms.services.post_auth_navigation import (
    is_production_home_user,
    production_home_url,
    authenticated_home_url,
    normalize_internal_next_url,
    resolve_post_login_redirect,
)
from foms.services.error_logging import log_handled_exception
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
from foms.services.security.password_policy import (
    WeakPasswordError,
    active_legacy_count,
    is_password_legacy,
    is_policy_enforced,
    legacy_counts_by_role,
    set_strong_password,
    validate_password_strength,
)

auth_bp = Blueprint('auth', __name__)

logger = logging.getLogger(__name__)

# User roles 
ROLES = {
    'ADMIN': '관리자',         # Full access
    'MANAGER': '매니저',       # Can manage orders but not users
    'STAFF': '직원',           # Can view and add orders, limited edit
    'VIEWER': '뷰어'           # Read-only access
}

TEAMS = {
    'CS': 'CS(라홈팀/하우드팀)',
    'SALES': '영업팀',
    'DRAWING': '도면팀',
    'PRODUCTION': '생산팀',
    'CONSTRUCTION': '시공팀',
    'SHIPMENT': '출고팀',
    # 2026-09-02 신설(NAVER-SETTLE-01). 채널(네이버) 정산 탭 열람 대상 팀 —
    # 정본 판정은 foms/services/settlement_channel_access.py 의 게이트 함수다.
    'ACCOUNTING': '회계팀'
}

def log_access(action_message, user_id=None, additional_data=None, auto_commit=True,
               *, action=None, target_type=None, target_id=None, detail=None, db=None):
    """SecurityLog 1건을 본 세션에 기록한다(이름과 달리 ``access_logs`` 가 아니다).

    AUDIT-LOG T8: 자유 텍스트 ``message`` 외에 SQL 로 물을 수 있는 구조화 컬럼
    (``action``·``target_type``·``target_id``·``detail``)을 함께 남길 수 있다. 구조화
    인자는 전부 keyword-only 이며 생략 시 NULL 이므로 **기존 호출부는 무변경으로 동작**한다.

    ``additional_data`` 는 T8 이전에는 격납할 컬럼이 없어 **버려졌다** — 이제 ``detail``
    에 격납된다(dict 이 아니면 ``additional_data`` 키에 담는다). ``detail`` 을 함께 주면
    같은 키는 ``detail`` 이 이긴다(호출부가 명시한 구조화 값이 우선).

    :param action_message: 기록할 메시지(사람이 읽는 요약 — 첫 positional, 의미 불변).
    :param user_id: 행위 주체 user id(없으면 ``None``).
    :param additional_data: 부가 정보(dict 권장) — ``detail`` 에 병합 격납된다.
    :param auto_commit: True 면 즉시 commit.
    :param action: 행위 종류 태그(``USER_UPDATE``·``LOGIN_OK`` 등).
    :param target_type: 행위 대상 종류(``user`` 등). 대상이 없으면 ``None``.
    :param target_id: 행위 대상 PK. 대상이 없으면 ``None``.
    :param detail: 구조화 부가정보 dict(**비밀번호·PII 원문 금지**).
    :param db: 감사 행을 실을 세션. 생략하면 요청 세션(:func:`get_db`)을 쓴다.
        **호출자가 세션을 인자로 받아 쓰는 함수**(도면 전달 등)는 반드시 그 세션을 넘겨라 —
        여기서 :func:`get_db` 를 부르면 ``g.db`` 가 새로 붙어 요청 teardown 이 세션을 닫고,
        호출자가 들고 있던 ORM 인스턴스가 detach 된다(수명주기 오염).
    """
    record_security_log(
        action_message, user_id, additional_data, auto_commit,
        action=action, target_type=target_type, target_id=target_id, detail=detail, db=db,
    )


# 관리자 사용자 수정에서 from→to 로 감사할 필드(권한·소속·활성·식별자). 생산 파트는 목록 칸 하나로 본다(옛 칸
# production_part 는 첫 파트를 같이 적는 사본이라 따로 감사하지 않는다 — 설계서 2026-11-23 §8-6). 반장은 '승인 때 고친 것' 5.
_AUDITED_USER_FIELDS = ('username', 'role', 'team', 'is_active', 'sender_phone',
                        'channel_drawing_group_id', 'production_parts', 'production_lead', 'production_factory',
                        'production_pen_write', 'production_pen_first', 'production_lang', 'as_installer',
                        'notification_off', 'menu_choice')
#: 감사 글에서 사람 말로 적는 칸(그 밖 칸은 ``field from→to`` 그대로). 공장은 설계서 2026-11-23 §6-2 · §8-6, 펜 기록 둘은 2026-11-28 §4-2,
#: 생산 화면 언어는 2026-12-03 영어 보기 §4-5(감사 글은 늘 한글 — '한글 → 영어').
_AUDIT_FIELD_LABELS = {'production_parts': '생산 파트', 'production_lead': '반장', 'production_factory': '공장',
                       'production_pen_write': '펜 기록 쓰기', 'production_pen_first': '생산 기록 먼저 보기',
                       'production_lang': '생산 화면 언어', 'as_installer': 'AS 담당', 'notification_off': '받을 알림',
                       'menu_choice': '보이는 메뉴'}
#: 펜 기록 칸 둘(체크칸 이름 = 사용자 칸 이름). 켬 · 끔으로 감사한다(NULL = 끔 — 헛바뀜 없게).
_PEN_FIELDS = ('production_pen_write', 'production_pen_first')


def _user_audit_snapshot(user):
    """감사 대상 사용자 필드의 현재 값 스냅샷을 뜬다.

    생산 파트는 행에 적힌 파트 목록(새 칸 기준, 옛 칸만 있는 행은 옛 칸 — 팀과 상관없이 적힌 값)이고 없으면 None.
    반장은 참 · 거짓(NULL = 거짓 — 반장 아님이 두 꼴이라 감사 글이 헛바뀜을 적지 않게).

    :param user: 대상 :class:`~models.User` 인스턴스.
    :return: ``{필드명: 값}`` dict(변경 전/후 비교용).
    """
    snapshot = {field: getattr(user, field, None) for field in _AUDITED_USER_FIELDS}
    snapshot['team'] = user.team or None  # 옛 '' = NULL('팀 없음' 하나 — ''→NULL 맞춤을 바뀜으로 적지 않게)
    snapshot['production_parts'] = list(stored_production_parts(user)) or None
    snapshot['production_lead'] = stored_production_lead(user)
    snapshot['as_installer'] = stored_as_installer(user)  # NULL = 아님(반장과 같은 까닭 — ASINST-01)
    snapshot['production_factory'] = stored_production_factory(user)  # NULL = 1공장(헛바뀜 없게 1 · 2 로)
    for field in _PEN_FIELDS:  # NULL = 끔(반장과 같은 까닭)
        snapshot[field] = getattr(user, field, None) is True
    snapshot['production_lang'] = stored_lang(user)  # 'en' 또는 None(= 한글 — 'ko' · 모르는 값도 한글이라 헛바뀜 없게)
    snapshot['notification_off'] = sorted(read_notif_off(user)) or None  # 끈 줄 이름 목록(None = 다 받음 — 빈 목록과 같게)
    snapshot['menu_choice'] = menu_stored_value(user)  # 따로 고른 줄(None = 팀 기본값 그대로 — 빈 칸과 같게)
    return snapshot


def _format_audit_value(value, field=None):
    """감사 메시지용 값 표기(빈 값은 ``미지정``). 생산 파트 목록은 "재단 · 엣지".

    :param value: 원본 값.
    :param field: 칸 이름(생산 파트만 다르게 적는다).
    :return: 사람이 읽는 문자열.
    """
    if field in ('production_lead', 'as_installer'):  # "반장 해제 → 지정" · "AS 담당 해제 → 지정"
        return '지정' if value is True else '해제'
    if field == 'production_factory':  # "공장 1공장 → 2공장"
        return factory_label(value)
    if field in _PEN_FIELDS:  # "펜 기록 쓰기 끔 → 켬"
        return '켬' if value is True else '끔'
    if field == 'production_lang':  # "생산 화면 언어 한글 → 영어"
        return '영어' if value == LANG_EN else '한글'
    if field == 'notification_off':  # "받을 알림 모두 받음 → 끈 알림 3개" (끈 줄 이름 목록은 보안 기록 detail 에 그대로)
        return f'끈 알림 {len(value)}개' if value else '모두 받음'
    if field == 'menu_choice':  # "보이는 메뉴 팀 기본값 그대로 → 더함: 이력 / 뺌: 대시보드 · 실측"
        return menu_audit_text(value)
    if value is None or value == '' or value == []:
        return '미지정'
    if field == 'production_parts':
        return production_parts_label(value) or '미지정'
    return str(value)


def _user_change_summary(before, after):
    """변경된 필드만 ``field from→to`` 문자열 목록으로 만든다.

    :param before: 변경 전 스냅샷(:func:`_user_audit_snapshot`).
    :param after: 변경 후 스냅샷.
    :return: ``['role STAFF→ADMIN', 'team CS→SALES']`` — 변경이 없으면 빈 리스트.
    """
    changes = []
    for field in _AUDITED_USER_FIELDS:
        old_value = before.get(field)
        new_value = after.get(field)
        if old_value == new_value:
            continue
        if field in _AUDIT_FIELD_LABELS:  # 예: "생산 파트 재단 → 재단 · 엣지"(설계서 2026-11-23 §8-6)
            changes.append(f"{_AUDIT_FIELD_LABELS[field]} {_format_audit_value(old_value, field)} → "
                           f"{_format_audit_value(new_value, field)}")
            continue
        changes.append(f"{field} {_format_audit_value(old_value)}→{_format_audit_value(new_value)}")
    return changes


def _user_change_detail(before: dict, after: dict) -> dict:
    """변경된 필드만 ``{field: {'from': old, 'to': new}}`` 구조로 만든다(T8 detail 격납용).

    :func:`_user_change_summary` 의 구조화 쌍이다 — 사람용 요약은 message 로, SQL 질의용
    from→to 는 ``security_logs.detail`` 로 각각 간다. 감사 대상 필드는 str/bool/None 뿐이라
    값을 그대로 싣는다(JSON 직렬화 보증은 ``normalize_security_detail`` 이 담당).

    :param before: 변경 전 스냅샷(:func:`_user_audit_snapshot`).
    :param after: 변경 후 스냅샷.
    :return: ``{'role': {'from': 'STAFF', 'to': 'ADMIN'}}`` — 변경이 없으면 빈 dict.
    """
    changes = {}
    for field in _AUDITED_USER_FIELDS:
        old_value = before.get(field)
        new_value = after.get(field)
        if old_value != new_value:
            changes[field] = {'from': old_value, 'to': new_value}
    return changes


def get_user_by_username(username):
    """Retrieve user by username"""
    db = get_db()
    return db.query(User).filter(User.username == username).first()

def get_user_by_id(user_id):
    """Retrieve user by ID"""
    db = get_db()
    return db.query(User).filter(User.id == user_id).first()


def get_request_user(user_id):
    """:func:`get_user_by_id` 와 같은 사용자를 돌려주되, 이 요청의 before_request
    (``_set_current_user``)가 이미 읽은 ``g.current_user`` 가 **같은 사용자이고 아직 세션에
    붙어 있으면** 다시 조회하지 않는다(원장 P3-8 — 요청마다 같은 사용자를 2~4번 읽었다).

    예전 조회도 세션 identity map 의 같은 객체를 돌려줬으므로 결과는 같다. 만료(expired)된
    인스턴스는 그대로 쓴다 — 속성에 닿을 때 같은 세션이 PK 로 다시 읽는데, 그 횟수는 예전
    조회와 같다. id 가 다르거나(요청 중 사용자 전환), 세션에서 떨어졌거나(detached·삭제),
    판정이 실패하면 예전처럼 조회한다.
    """
    user = getattr(g, 'current_user', None) if has_request_context() else None
    if user is not None and user_id is not None:
        state = sa_inspect(user, raiseerr=False)
        try:
            same_user = bool(
                state is not None and state.persistent and state.identity == (int(user_id),)
            )
        except (TypeError, ValueError):  # id 모양이 이상하면 판정하지 않고 예전처럼 조회
            same_user = False
        if same_user:
            return user
    return get_user_by_id(user_id)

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

def login_required(f):
    """Decorator to require login for routes.
    g.current_user는 app.before_request(_set_current_user)에서 이미 설정됨 → 중복 DB 쿼리 제거.
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        user_id = session.get('user_id')
        if not user_id:
            flash('로그인이 필요합니다.', 'error')
            return redirect(url_for('auth.login', next=_build_next_param()))

        # g.current_user 재사용 (before_request에서 이미 DB 조회 완료)
        user = getattr(g, 'current_user', None)

        if not user or not user.is_active:
            session.clear()
            flash('로그인 세션이 유효하지 않습니다. 다시 로그인해주세요.', 'error')
            return redirect(url_for('auth.login', next=_build_next_param()))

        return f(*args, **kwargs)
    return decorated_function

def role_required(roles):
    """Decorator to require specific roles for routes"""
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


@auth_bp.route('/login', methods=['GET', 'POST'])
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
            # 승인 대기처럼, 쓰지 않는 계정이라는 것도 비밀번호가 맞은 사람에게만 알린다.
            if check_password_hash(user.password, password):
                flash('비활성화된 계정입니다. 관리자에게 문의하세요.', 'error')
            else:
                flash('아이디 또는 비밀번호가 일치하지 않습니다.', 'error')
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

@auth_bp.route('/logout', methods=['POST'])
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


@auth_bp.route('/switch-user/<int:target_user_id>', methods=['POST'])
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
    # 다른 관리자로 들어가 있는 동안 또 바꿔도, 돌아올 사람과 기록에 남는 사람은 처음 관리자다.
    first_admin_id = session.get('impersonating_from')
    admin_id = first_admin_id or actor.id
    target = get_user_by_id(target_user_id)
    if not target:
        flash('대상 사용자를 찾을 수 없습니다.', 'error')
        return redirect(request.referrer or url_for('order_pages.index'))
    if not target.is_active:
        flash('비활성화된 사용자로 전환할 수 없습니다.', 'error')
        return redirect(request.referrer or url_for('order_pages.index'))
    if target_user_id == actor.id:
        flash('이미 본인 계정입니다.', 'info')
        return redirect(request.referrer or url_for('order_pages.index'))
    if target_user_id == first_admin_id:
        return switch_back()
    if not first_admin_id:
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


@auth_bp.route('/switch-back', methods=['POST'])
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

@auth_bp.route('/register', methods=['GET', 'POST'])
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


@auth_bp.route('/password-reset/request', methods=['GET', 'POST'])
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

def _production_lead_from_form(team: str | None) -> bool | None:
    """폼의 '반장' 체크칸 → 저장할 반장 칸('승인 때 고친 것' 5). 생산팀이 아니면 비운다(팀을 바꾸면 같이 비워진다).

    :param team: 같이 저장할 팀 글.
    :return: ``True`` 또는 None(반장 아님).
    """
    return production_lead_for_team(team, request.form.get('production_lead') == 'on')


def _as_installer_from_form(team: str | None) -> bool | None:
    """폼의 'AS 담당' 체크칸 → 저장할 칸(ASINST-01). 시공팀이 아니면 비운다(팀을 바꾸면 같이 비워진다).

    :param team: 같이 저장할 팀 글.
    :return: ``True`` 또는 None(AS 담당 아님).
    """
    return as_installer_for_team(team, request.form.get('as_installer') == 'on')


def _pen_flags_from_form(team: str | None, role: str | None, user: Any = None) -> tuple[bool | None, bool | None]:
    """폼의 펜 기록 체크칸 둘 → 저장할 두 칸(설계서 2026-11-28 펜 기록 §4-2). 생산팀 · 관리자(ADMIN)만 지키고 그 밖은 비운다.

    체크칸 묶음은 스위치(``FOMS_PRODUCTION_PEN_RECORD``)가 켜졌을 때만 화면에 있고 표지 ``production_pen_fields`` 를 같이 보낸다.
    표지도 칸 이름도 없으면(스위치 꺼짐 · 배포 전에 열어 둔 화면 · 가입 승인 줄) 체크를 끈 것이 아니라 칸이 없는 것이라 지금 값을
    지킨다 — 같은 규칙으로 걸러 팀 · 역할을 바꾸면 같이 비워진다. 새 계정(``user`` None)은 꺼짐.

    :param team: 같이 저장할 팀 글.
    :param role: 같이 저장할 역할 글.
    :param user: 고치는 :class:`~models.User`(추가면 None).
    :return: ``(펜 기록 쓰기, 생산 기록 먼저 보기)`` — 각각 ``True`` 또는 None.
    """
    shown = 'production_pen_fields' in request.form or any(field in request.form for field in _PEN_FIELDS)
    checked = [(request.form.get(field) == 'on') if shown else (getattr(user, field, None) is True) for field in _PEN_FIELDS]
    return pen_flag_for(team, role, checked[0]), pen_flag_for(team, role, checked[1])


def _production_lang_from_form(user: Any = None) -> str | None:
    """폼의 '생산 화면 언어' 고르기 → 저장할 칸(설계서 2026-12-03 영어 보기 §4-5). 'en' 만 적고 한글은 비운다(NULL = 한글).

    고르기는 스위치(``FOMS_PRODUCTION_LANG``)가 켜졌을 때만 화면에 있다. 칸이 없으면(스위치 꺼짐 · 배포 전에 열어 둔 화면) 고른 것이 아니라
    칸이 없는 것이라 지금 값을 지킨다(펜 기록 칸과 같은 수). 새 계정(``user`` None)은 한글. 모르는 값은 한글로 본다.

    :param user: 고치는 :class:`~models.User`(추가면 None).
    :return: ``'en'`` 또는 None.
    """
    if 'production_lang' not in request.form:
        return stored_lang(user)
    return lang_column_value(normalize_lang(request.form.get('production_lang')) or LANG_KO)


def _production_factory_from_form(team: str | None) -> int | None:
    """폼의 '공장' 고르기 → 저장할 계정 공장(설계서 2026-11-23 §6-2 · §8-6). 2공장만 적고 1공장 · 다른 팀은 비운다(NULL = 1공장).

    :param team: 같이 저장할 팀 글.
    :return: 2 또는 None.
    :raises ValueError: 1 · 2 가 아닌 값을 보냈을 때(화면 목록 밖 — 저장하지 않고 되묻는다).
    """
    return production_factory_for_team(team, normalize_factory(request.form.get('production_factory')))


def _team_line_label(user: Any) -> str | None:
    """사용자 목록 팀 글 뒤에 붙일 글 — 반장 · 생산 파트 · 2공장(생산팀만, 예 "반장 · 재단 · 엣지 · 2공장"), 시공팀은 "AS 담당". 없으면 None.

    1공장(비어 있음)은 적지 않는다 — 2공장 계정이 없으면 목록 글이 지금과 같다(설계서 2026-11-23 '승인 때 고친 것' 1).
    """
    words = ['반장'] if account_production_lead(user) else []
    words += ['AS 담당'] if account_as_installer(user) else []  # 시공팀 AS 담당 기사님(ASINST-01)
    parts = production_parts_label(account_production_parts(user))
    words += [parts] if parts else []
    words += [FACTORY_LABELS[FACTORY_2]] if account_production_factory(user) == FACTORY_2 else []
    return ' · '.join(words) or None


def _held_marks_note(db: Any, user: Any, old_factory: int) -> str | None:
    """공장을 바꾼 사람이 옛 공장에서 작업 중인 장이 있으면 한 줄(설계서 2026-11-23 §8-6 — 시작은 저절로 안 풀린다). 쿼리 1.

    같이 작업하는 사람은 목록 칸(JSON)에 있어 SQL 로 못 거른다 — 작업 필요 줄을 읽어 내 몫이 아직인 줄을 앱에서 센다
    (2026-11-25 multi-holder §9, 관리자가 공장을 바꿀 때만).

    :param db: 요청 DB 세션.
    :param user: 공장을 바꾼 :class:`~models.User`.
    :param old_factory: 바꾸기 전 공장(1 · 2).
    :return: 안내 글 또는 None(작업 중인 장이 없으면).
    """
    # 목록 칸이 빈 옛 줄은 요약 칸(첫 사람)만 보면 된다 — 그 밖 줄만 목록을 앱에서 본다(쿼리 1)
    rows = (db.query(ProductionPartMark)
            .filter(ProductionPartMark.state == 'NEED',
                    or_(ProductionPartMark.picked_by_user_id == user.id, ProductionPartMark.holders.isnot(None)))
            .all())
    held = sum(1 for row in rows if mark_crew.share_of(mark_crew.crew_of(row), user.id) == mark_crew.SHARE_HELD)
    if not held:
        return None
    old = factory_label(old_factory)
    return (f"{subject_particle(user.name or user.username)} {old}에서 작업 중인 장이 {held}장 있어요. "
            f"그대로 두면 {old} 사람이 [담당 바꾸기]로 이어서 해요.")


def _render_add_user_form() -> str:
    """관리자 사용자 추가 화면을 그린다(역할 · 팀 · 생산 파트 고르기 목록을 늘 같이 넘긴다).

    :return: ``auth/add_user.html`` 응답 글.
    """
    return render_template('auth/add_user.html', roles=ROLES, teams=TEAMS,
                           production_parts=PRODUCTION_PART_DEFS, factory_labels=FACTORY_LABELS)


def _render_edit_user_form(db: Any, user: User, notification_off: Any = None, menu_on: Any = None) -> str:
    """관리자 사용자 수정 화면을 그린다(마지막 관리자 판정용 관리자 수 · 생산 파트 목록 · 받을 알림 목록 포함).

    :param db: 요청 DB 세션.
    :param user: 고칠 :class:`~models.User`.
    :param notification_off: 저장을 막고 다시 그릴 때 관리자가 방금 고른 끈 줄 이름들(없으면 저장된 값).
    :param menu_on: 저장을 막고 다시 그릴 때 관리자가 방금 켠 '보이는 메뉴' 줄 id 들(없으면 저장된 값).
    :return: ``auth/edit_user.html`` 응답 글.
    """
    shown_off = read_notif_off(user) if notification_off is None else frozenset(notification_off)
    return render_template('auth/edit_user.html', user=user, roles=ROLES, teams=TEAMS,
                           production_parts=PRODUCTION_PART_DEFS, user_parts=stored_production_parts(user),
                           factory_labels=FACTORY_LABELS, user_factory=stored_production_factory(user),
                           notification_groups=shown_groups(), notification_off=shown_off,
                           **menu_edit_context(user, TEAMS, None if menu_on is None else frozenset(menu_on)),
                           count_admin=db.query(User).filter(User.role == 'ADMIN').count())


def _production_parts_from_form(team: str | None) -> tuple[list[str] | None, str | None]:
    """폼의 '생산 파트' 체크칸들 → 저장할 두 칸(설계서 2026-11-23 §6-1 · §8-6 — 새 칸 목록 + 옛 칸 = 첫 파트).

    팀이 생산팀이 아니면 고른 값과 상관없이 둘 다 비운다. 파트가 바뀌어도 세션은 끊지 않는다(요청마다 사용자 행을 다시 읽는다).
    체크칸 이름은 ``production_parts``(여럿). 그 이름이 없고 옛 고르기 칸 ``production_part`` 가 있으면(배포 전에 열어 둔 화면에서
    저장) 그 하나로 읽는다 — 체크칸을 모두 끈 새 화면은 두 이름 다 없어 파트를 비운다.

    :param team: 같이 저장할 팀 글.
    :return: ``(새 칸 목록 또는 None, 옛 칸 = 첫 파트 또는 None)``.
    :raises ValueError: 네 파트가 아닌 값을 보냈을 때(화면 목록 밖 — 저장하지 않고 되묻는다).
    """
    values = request.form.getlist('production_parts')
    if not values and 'production_part' in request.form:
        values = [request.form.get('production_part')]
    return production_part_columns(team, normalize_production_parts(values))


def _notification_off_from_form(db: Any, user: User, role: str, is_active: bool) -> tuple[bool, list[str] | None, str | None]:
    """폼의 '받을 알림' 체크칸들 → 저장할 끈 줄 이름 목록(설계서 2026-12-18 사용자 알림 고르기 §3 · §5).

    체크칸 이름은 ``notif_on``(켠 줄 이름들). 끈 줄 = 모든 줄 - 켠 줄이라, 새 알림 줄이 생겨도 옛 화면에서 저장하면 꺼지지 않게
    숨은 칸 ``notif_form_present`` 가 있을 때만 이 칸을 다룬다(칸이 없는 옛 폼은 지금 값을 지킨다).

    :param db: 요청 DB 세션(막을지 가리는 데 쓴다).
    :param user: 고칠 :class:`~models.User`.
    :param role: 이번에 저장할 역할(활성 관리자를 세는 데 — 저장 전이라 사용자 행에는 아직 옛 값이다).
    :param is_active: 이번에 저장할 활성 여부.
    :return: ``(이 칸을 다루는지, 저장할 끈 목록 또는 None = 다 받음, 막는 이유 글 또는 None)``.
    """
    if request.form.get('notif_form_present') != '1':
        return False, None, None
    turned_on = set(request.form.getlist('notif_on'))
    off = normalize_notif_off([key for key in shown_keys() if key not in turned_on])
    saving = SimpleNamespace(id=user.id, role=role, is_active=is_active)  # 저장할 값으로 채운 모습(행은 건드리지 않는다)
    return True, off, validate_notif_off(db, saving, off)


# User Management Routes
@auth_bp.route('/admin/users')
@login_required
@role_required(['ADMIN'])
def user_list():
    db = get_db()
    
    team_order = case(
        {team: index for index, team in enumerate(TEAMS)},
        value=User.team,
        else_=len(TEAMS),
    )
    users = (
        db.query(User)
        .order_by(team_order, User.name, User.username)
        .all()
    )
    
    # Count admin users for template
    count_admin = db.query(User).filter(User.role == 'ADMIN').count()

    # PASSWORD-POLICY-01: legacy 상태만(hash/평문 미노출) — role별 count + in-app LEGACY 필터.
    legacy_user_ids = {u.id for u in users if is_password_legacy(u)}
    if request.args.get('policy') == 'legacy':
        users = [u for u in users if u.id in legacy_user_ids]

    # ACCOUNT-SELF-01: 가입 승인 대기·비밀번호 재설정 요청 큐.
    pending_users = [u for u in users if (u.approval_status or APPROVAL_ACTIVE) == APPROVAL_PENDING]
    pending_ids = {p.id for p in pending_users}
    # 아래 사용자 표에는 쓰는 중인 계정(is_active)만 넣는다. 탈퇴 처리로 익명화된 계정은 보이지 않는다.
    users = [u for u in users if u.id not in pending_ids and u.is_active]
    # 팀별 묶음: TEAMS 순서대로 (팀키, 팀이름, 사람들). 사람이 없는 팀은 건너뛰고, 팀 없는 계정은 맨 끝 '팀 없음'.
    # users 는 이미 팀 순서 · 이름 · 아이디 순이라 묶어도 팀 안 순서가 그대로다.
    user_groups = []
    for team_key, team_name in TEAMS.items():
        members = [u for u in users if u.team == team_key]
        if members:
            user_groups.append((team_key, team_name, members))
    no_team = [u for u in users if u.team not in TEAMS]
    if no_team:
        user_groups.append(('', '팀 없음', no_team))
    reset_requests = (
        db.query(PasswordResetRequest)
        .filter(PasswordResetRequest.status == RESET_PENDING)
        .order_by(PasswordResetRequest.created_at.desc())
        .all()
    )

    return render_template(
        'auth/user_list.html',
        users=users,
        user_groups=user_groups,
        pending_users=pending_users,
        reset_requests=reset_requests,
        count_admin=count_admin,
        ROLES=ROLES,
        TEAMS=TEAMS,
        legacy_user_ids=legacy_user_ids,
        legacy_counts=legacy_counts_by_role(db, active_only=True),
        legacy_active_total=active_legacy_count(db),
        policy_enforced=is_policy_enforced(db),
        policy_filter=request.args.get('policy'),
        # PRODPART-00 · PRODPARTS-01 · PRODLEAD-01: 팀 글 뒤에 붙일 반장 · 생산 파트(생산팀만 — 예 `생산팀 · 재단`,
        # 여럿이면 `생산팀 · 재단 · 엣지`, 반장이면 `생산팀 · 반장 · 재단`). 파트도 반장도 없는 생산팀은 팀 글 그대로.
        production_part_labels={u.id: label for u in users if (label := _team_line_label(u))},
        production_parts=PRODUCTION_PART_DEFS,
    )

@auth_bp.route('/admin/users/add', methods=['GET', 'POST'])
@login_required
@role_required(['ADMIN'])
def add_user():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        name = (request.form.get('name') or '').strip() or '사용자'
        role = request.form.get('role')
        team = request.form.get('team') or None  # '팀 없음'(폼 value="") = NULL — 가입 · 승인과 같은 값

        # Validate required fields
        if not all([username, password, role]):
            flash('모든 필수 입력 필드를 입력해주세요.', 'error')
            return _render_add_user_form()
        
        # Check password strength (new accounts are always strong)
        strong_ok, strong_reason = validate_password_strength(password)
        if not strong_ok:
            flash(strong_reason, 'error')
            return _render_add_user_form()
        
        # Check if username already exists
        if get_user_by_username(username):
            flash('이미 사용 중인 아이디입니다.', 'error')
            return _render_add_user_form()
        
        # Validate role
        if role not in ROLES:
            flash('유효하지 않은 역할입니다.', 'error')
            return _render_add_user_form()

        try:
            production_parts, production_part = _production_parts_from_form(team)
            production_factory = _production_factory_from_form(team)
        except ValueError as exc:
            flash(str(exc), 'error')
            return _render_add_user_form()

        try:
            db = get_db()
            pen_write, pen_first = _pen_flags_from_form(team, role)  # 펜 기록 칸 둘(생산팀 · 관리자만)

            # Create new user with a policy-versioned strong password (records STRONG).
            new_user = User(
                username=username,
                name=name,
                role=role,
                team=team,
                production_part=production_part,
                production_parts=production_parts,
                production_lead=_production_lead_from_form(team),
                as_installer=_as_installer_from_form(team),  # AS 담당(시공팀만 — ASINST-01)
                production_factory=production_factory,
                production_pen_write=pen_write,
                production_pen_first=pen_first,
                production_lang=_production_lang_from_form(),  # 생산 화면 언어(스위치가 켜졌을 때만 고르기 칸)
                is_active=True
            )
            set_strong_password(new_user, password)

            # Add and commit
            db.add(new_user)
            db.commit()
            
            # Log action
            log_access(f"사용자 추가: {username}", session.get('user_id'))
            
            flash('사용자가 성공적으로 추가되었습니다.', 'success')
            return redirect(url_for('auth.user_list'))
                
        except Exception as e:
            db.rollback()
            logger.warning('사용자 추가 실패: %s', type(e).__name__)  # 오류의 종류만 남긴다
            flash('사용자를 추가하지 못했습니다. 잠시 뒤 다시 해 주세요.', 'error')
            return _render_add_user_form()
    
    return _render_add_user_form()

@auth_bp.route('/admin/users/edit/<int:user_id>', methods=['GET', 'POST'])
@login_required
@role_required(['ADMIN'])
def edit_user(user_id):
    db = get_db()
    
    # Get the user from database
    user = db.query(User).filter(User.id == user_id).first()
    
    if not user:
        flash('사용자를 찾을 수 없습니다.', 'error')
        return redirect(url_for('auth.user_list'))

    # PARTNER-02: 협력사 계정은 협력사 관리 화면에서만 고친다(여기 역할 목록에 PARTNER 가 없어
    # 저장하면 협력사 칸과 역할이 어긋난다 — DB 제약 ck_users_partner_role_org 가 거부).
    if user.partner_org_id is not None:
        flash('협력사 계정은 협력사 관리 화면에서 고칩니다.', 'info')
        return redirect(url_for('admin.partners'))
    
    # Prevent editing admin user if it's the only admin
    if user.role == 'ADMIN':
        admin_count = db.query(User).filter(User.role == 'ADMIN').count()
        
        if admin_count == 1 and request.method == 'POST' and request.form.get('role') != 'ADMIN':
            flash('마지막 관리자의 역할은 변경할 수 없습니다.', 'error')
            return redirect(url_for('auth.edit_user', user_id=user_id))
    
    if request.method == 'POST':
        # 어떤 필드도 아직 건드리기 전에 스냅샷 — username 은 아래에서 먼저 바뀐다.
        audit_before = _user_audit_snapshot(user)
        name = (request.form.get('name') or '').strip() or '사용자'
        role = request.form.get('role')
        team = request.form.get('team') or None  # '팀 없음'(폼 value="") = NULL — 가입 · 승인과 같은 값
        is_active = request.form.get('is_active') == 'on'
        new_username = (request.form.get('username') or '').strip()

        # Validate required fields
        if not role:
            flash('역할은 필수 입력 필드입니다.', 'error')
            return _render_edit_user_form(db, user)

        # Validate role
        if role not in ROLES:
            flash('유효하지 않은 역할입니다.', 'error')
            return _render_edit_user_form(db, user)

        # PRODPART-00 · PRODPARTS-01: 생산 파트 여럿(생산팀이 아니면 비움). 목록 밖 값은 저장하지 않고 되돌린다.
        try:
            production_parts, production_part = _production_parts_from_form(team)
            production_factory = _production_factory_from_form(team)
        except ValueError as exc:
            flash(str(exc), 'error')
            return _render_edit_user_form(db, user)

        # 받을 알림(설계서 2026-12-18 사용자 알림 고르기): 마지막 한 명을 못 끄는 줄 등은 다른 칸을 하나도 저장하지 않고 되묻는다.
        notif_present, notif_off, notif_error = _notification_off_from_form(db, user, role, is_active)
        if notif_error:
            flash(notif_error, 'error')
            return _render_edit_user_form(db, user, notification_off=notif_off or ())

        # 보이는 메뉴(설계서 2026-12-20 팀별 메뉴 고르기 6절): 하나도 안 남기면 다른 칸을 하나도 저장하지 않고 되묻는다.
        menu_present, menu_value, menu_error, menu_chosen, menu_team_changed = menu_choice_from_form(
            request.form, user, role=role, team=team, is_active=is_active, as_installer=_as_installer_from_form(team))
        if menu_error:
            flash(menu_error, 'error')
            return _render_edit_user_form(db, user, menu_on=menu_chosen)

        # 관리자만 사용자 아이디(username) 변경 가능
        if new_username and new_username != user.username:
            if len(new_username) < 2 or len(new_username) > 64:
                flash('사용자 아이디는 2~64자여야 합니다.', 'error')
                return _render_edit_user_form(db, user)
            if get_user_by_username(new_username):
                flash('이미 사용 중인 아이디입니다.', 'error')
                return _render_edit_user_form(db, user)
            user.username = new_username
            if user.id == session.get('user_id'):
                session['username'] = new_username

        try:
            was_active = user.is_active
            reactivating = (not was_active) and is_active

            # Handle password change if provided (admin reset is always strong; records STRONG).
            new_password = request.form.get('new_password')
            password_set_strong = False
            if new_password:
                try:
                    set_strong_password(user, new_password)
                    password_set_strong = True
                    flash('비밀번호가 변경되었습니다.', 'success')
                except WeakPasswordError as strength_err:
                    db.rollback()
                    flash(str(strength_err), 'error')
                    return _render_edit_user_form(db, user)

            # inactive legacy 계정 blind reactivate 금지: 비활성 legacy 계정을 다시
            # 활성화하려면 강도 재검사(강력한 새 비밀번호 동반)를 통과해야 한다.
            if reactivating and is_password_legacy(user) and not password_set_strong:
                db.rollback()
                flash('비활성 상태의 기존(legacy) 계정을 다시 활성화하려면 강력한 새 비밀번호를 함께 설정해야 합니다.', 'error')
                return _render_edit_user_form(db, user)

            # Update user
            if (user.role, user.team or None) != (role, team):
                # SESSION-REVOKE-01: 역할·팀이 바뀌면 옛 권한으로 열린 세션을 끊는다.
                # 예전에 '' 로 저장된 '팀 없음'은 NULL 과 같게 본다(''→NULL 맞춤은 바뀜이 아니다 — 2026-11-29).
                bump_session_version(user)
            user.name = name
            user.role = role
            user.team = team
            # 파트만 바뀌면 세션을 끊지 않는다(위 bump 는 역할 · 팀만 본다 — 설계서 §15.3). 두 칸을 같이 쓴다(옛 칸 = 첫 파트).
            user.production_parts, user.production_part = production_parts, production_part
            user.production_lead = _production_lead_from_form(team)  # 반장(생산팀만 — 팀을 바꾸면 같이 비움)
            user.as_installer = _as_installer_from_form(team)  # AS 담당(시공팀만 — 팀을 바꾸면 같이 비움)
            # 펜 기록 칸 둘(생산팀 · 관리자만 — 팀 · 역할을 바꾸면 같이 비움, 칸이 화면에 없으면 지금 값)
            user.production_pen_write, user.production_pen_first = _pen_flags_from_form(team, role, user)
            user.production_factory = production_factory  # 공장(2공장만 적음, 생산팀만 — 설계서 2026-11-23 §6-2)
            user.production_lang = _production_lang_from_form(user)  # 생산 화면 언어(칸이 화면에 없으면 지금 값 — 2026-12-03 §4-5)
            if notif_present:  # 받을 알림 칸이 화면에 있었을 때만(없는 옛 폼은 지금 값을 지킨다)
                user.notification_off = notif_off
            if menu_present:  # 보이는 메뉴 칸이 화면에 있었을 때만(팀을 바꿨으면 비운다 — 세션은 위 팀 바뀜 판정이 끊는다)
                user.menu_choice = menu_value
            user.is_active = is_active
            # SHARE-SMS(D2): 개인 발신번호 — 숫자만 격납(하이픈 제거), 빈 값은 NULL(대표번호 폴백).
            sender_phone_raw = (request.form.get('sender_phone') or '').strip()
            sender_phone_digits = re.sub(r'\D', '', sender_phone_raw)
            user.sender_phone = sender_phone_digits or None
            # 담당자 개인 도면방: 방 주소를 통째로 붙여 넣어도 받아 숫자만 저장한다.
            room_raw = (request.form.get('channel_drawing_group_id') or '').strip()
            try:
                room_group_id = normalize_channel_group_id(room_raw)
            except ValueError as exc:
                flash(str(exc), 'error')
                return _render_edit_user_form(db, user)
            if room_raw and not room_group_id:
                flash('담당자 도면방은 방 번호이거나 방 주소여야 합니다. 예: 567922', 'error')
                return _render_edit_user_form(db, user)
            user.channel_drawing_group_id = room_group_id or None

            # commit 후에는 속성이 expire 되므로 커밋 전에 after 를 확정한다.
            audit_after = _user_audit_snapshot(user)
            changes = _user_change_summary(audit_before, audit_after)
            change_detail = _user_change_detail(audit_before, audit_after)
            admin_id = session.get('user_id')
            moved_note = (_held_marks_note(db, user, audit_before['production_factory'])
                          if audit_before['production_factory'] != audit_after['production_factory'] else None)

            db.commit()

            # Log action — 권한·소속·활성·아이디 변경은 field 별 from→to 로 남긴다.
            # T8: 같은 from→to 를 detail.changes 에 구조화해 SQL 질의를 가능하게 한다.
            log_access(
                f"사용자 #{user_id} 수정: {', '.join(changes)}" if changes
                else f"사용자 #{user_id} 정보 수정",
                admin_id,
                action='USER_UPDATE',
                target_type='user',
                target_id=user_id,
                detail={'changes': change_detail} if change_detail else None,
            )

            # 타인(및 본인) 비밀번호 관리자 재설정은 별도 행으로 분리 기록한다.
            # 비밀번호 값은 원문·해시 어떤 형태로도 기록하지 않는다(detail 포함).
            if password_set_strong:
                log_access(f"사용자 #{user_id} 비밀번호 재설정(관리자 #{admin_id})", admin_id,
                           action='USER_PASSWORD_RESET',
                           target_type='user', target_id=user_id)

            flash('사용자 정보가 성공적으로 업데이트되었습니다.', 'success')
            if menu_team_changed and audit_before['menu_choice'] is not None:
                flash(MENU_TEAM_CHANGED_MESSAGE, 'info')
            if moved_note:
                flash(moved_note, 'info')
            return redirect(url_for('auth.user_list'))

        except Exception as e:
            db.rollback()
            logger.warning('사용자 수정 실패: %s', type(e).__name__)  # 오류의 종류만 남긴다
            flash('사용자 정보를 저장하지 못했습니다. 고친 내용을 다시 적고 저장해 주세요.', 'error')
            return _render_edit_user_form(db, user)

    return _render_edit_user_form(db, user)

@auth_bp.route('/admin/users/delete/<int:user_id>', methods=['POST'])
@login_required
@role_required(['ADMIN'])
def delete_user(user_id):
    """AUDIT-LOG T11(결정 ⑤): 사용자 "삭제" = 감사 actor 를 보존하는 비활성화 전환.

    row 를 지우면 ``security_logs``·``order_events``·``access_logs``·
    ``order_attachments`` 의 actor 가 함께 소멸해 "누가 했는가"를 사후에 물을 수 없다.
    그래서 운영 참조(담당자·수신자)만 끊고 계정은 비활성화·익명화한다. 원본 아이디는
    곧바로 재사용할 수 있고, 로그인은 ``is_active=False`` + 난수 비밀번호로 이중 차단된다.

    row 를 남기므로 ``UserDeletionBlockedError``(주문 배정·cutover marker 등 끊을 수 없는
    참조) 는 이 경로에서 발생하지 않는다 — 그 거부는 hard delete 인 ``reject_user`` 전용이고,
    거부 메시지가 안내하는 "계정 비활성화"가 곧 이 라우트다.

    :param user_id: 비활성화할 사용자 id.
    :return: 사용자 목록으로 redirect.
    """
    # Prevent deactivating self
    if user_id == session.get('user_id'):
        flash('자신의 계정은 삭제할 수 없습니다.', 'error')
        return redirect(url_for('auth.user_list'))

    db = get_db()

    # Get the user from database
    user = db.query(User).filter(User.id == user_id).first()

    if not user:
        flash('사용자를 찾을 수 없습니다.', 'error')
        return redirect(url_for('auth.user_list'))

    # Prevent deactivating last admin
    if user.role == 'ADMIN':
        admin_count = db.query(User).filter(User.role == 'ADMIN').count()

        if admin_count == 1:
            flash('마지막 관리자는 삭제할 수 없습니다.', 'error')
            return redirect(url_for('auth.user_list'))

    try:
        cleanup_summary = detach_user_references_for_deactivate(db, user_id)
        deactivation = deactivate_user_preserving_audit(user)
        db.commit()
        current_app.logger.info(
            "Deactivated user_id=%s cleanup=%s", user_id, cleanup_summary
        )

        # Log action — 감사 원장에는 "어떤 아이디였는지"가 남아야 추적이 끊기지 않는다.
        log_access(
            f"사용자 #{user_id} 비활성화(탈퇴 처리): {deactivation['username_before']}",
            session.get('user_id'),
            action='USER_DEACTIVATE',
            target_type='user',
            target_id=user_id,
            detail={
                'username_before': deactivation['username_before'],
                'username_after': deactivation['username_after'],
                'was_active': deactivation['was_active'],
                'cleanup': cleanup_summary,
            },
        )

        flash('사용자를 비활성화(탈퇴) 처리했습니다. 감사 기록은 보존됩니다.', 'success')
    except IntegrityError:
        db.rollback()
        current_app.logger.exception("User deactivation blocked by remaining references: user_id=%s", user_id)
        flash('사용자 삭제에 실패했습니다. 아직 정리되지 않은 참조 데이터가 있습니다.', 'error')
    except Exception:
        db.rollback()
        current_app.logger.exception("Unexpected user deactivation failure: user_id=%s", user_id)
        flash('사용자 삭제 중 오류가 발생했습니다.', 'error')

    return redirect(url_for('auth.user_list'))


@auth_bp.route('/admin/users/approve/<int:user_id>', methods=['POST'])
@login_required
@role_required(['ADMIN'])
def approve_user(user_id):
    """ACCOUNT-SELF-01: 가입 신청 승인 — role·team 지정 후 ACTIVE 전환.

    :param user_id: 승인할 PENDING 사용자 id.
    :return: 사용자 목록으로 redirect.
    """
    db = get_db()
    user = db.query(User).filter(User.id == user_id).first()

    if not user or (user.approval_status or APPROVAL_ACTIVE) != APPROVAL_PENDING:
        flash('승인 대기 상태의 사용자가 아닙니다.', 'error')
        return redirect(url_for('auth.user_list'))

    role = request.form.get('role') or 'VIEWER'
    team = request.form.get('team') or None
    if role not in ROLES:
        flash('유효하지 않은 역할입니다.', 'error')
        return redirect(url_for('auth.user_list'))
    if team is not None and team not in TEAMS:
        flash('유효하지 않은 팀입니다.', 'error')
        return redirect(url_for('auth.user_list'))
    # 생산팀으로 승인할 때 파트 · 반장도 같이(추가 화면과 같은 읽기 — 다른 팀이면 비움, '승인 때 고친 것' 5)
    try:
        production_parts, production_part = _production_parts_from_form(team)
    except ValueError as exc:
        flash(str(exc), 'error')
        return redirect(url_for('auth.user_list'))

    audit_before = _user_audit_snapshot(user)
    username = user.username
    try:
        user.role = role
        user.team = team
        user.production_parts, user.production_part = production_parts, production_part
        user.production_lead = _production_lead_from_form(team)
        user.as_installer = _as_installer_from_form(team)
        user.production_pen_write, user.production_pen_first = _pen_flags_from_form(team, role, user)
        user.approval_status = APPROVAL_ACTIVE
        # 승인은 권한 부여 행위다 — 무엇이 무엇으로 바뀌었는지 field 별로 남긴다.
        audit_after = _user_audit_snapshot(user)
        changes = _user_change_summary(audit_before, audit_after)
        change_detail = _user_change_detail(audit_before, audit_after)
        db.commit()
        summary = f", {', '.join(changes)}" if changes else ''
        log_access(
            f"가입 승인: {username} (ID: {user_id}{summary})",
            session.get('user_id'),
            action='USER_APPROVE',
            target_type='user',
            target_id=user_id,
            detail={'username': username, 'changes': change_detail},
        )
        flash(f'{user.name}({user.username}) 님의 가입을 승인했습니다.', 'success')
    except Exception:
        db.rollback()
        log_handled_exception("auth approve_user commit")
        flash('가입 승인 처리 중 오류가 발생했습니다.', 'error')
    return redirect(url_for('auth.user_list'))


@auth_bp.route('/admin/users/reject/<int:user_id>', methods=['POST'])
@login_required
@role_required(['ADMIN'])
def reject_user(user_id):
    """ACCOUNT-SELF-01: 가입 신청 거절 — 상태 보존 없이 row 삭제(재신청 허용).

    :param user_id: 거절할 PENDING 사용자 id.
    :return: 사용자 목록으로 redirect.
    """
    db = get_db()
    user = db.query(User).filter(User.id == user_id).first()

    if not user or (user.approval_status or APPROVAL_ACTIVE) != APPROVAL_PENDING:
        flash('승인 대기 상태의 사용자가 아닙니다.', 'error')
        return redirect(url_for('auth.user_list'))

    username = user.username
    try:
        detach_user_references_for_delete(db, user_id)
        db.delete(user)
        db.commit()
        log_access(f"가입 거절(삭제): {username} (ID: {user_id})", session.get('user_id'))
        flash(f'{username} 님의 가입 신청을 거절했습니다.', 'success')
    except UserDeletionBlockedError as blocked:
        db.rollback()
        current_app.logger.warning(
            "Signup rejection blocked by audit references: user_id=%s reason=%s",
            user_id, blocked)
        flash(str(blocked), 'error')
    except Exception:
        db.rollback()
        log_handled_exception("auth reject_user commit")
        flash('가입 거절 처리 중 오류가 발생했습니다.', 'error')
    return redirect(url_for('auth.user_list'))


@auth_bp.route('/admin/password-reset/<int:request_id>/handle', methods=['POST'])
@login_required
@role_required(['ADMIN'])
def handle_reset_request(request_id):
    """ACCOUNT-SELF-01: 재설정 요청 마감(action=done|dismiss).

    실제 비밀번호 재설정은 edit_user 의 기존 기능으로 수행하고, 이 라우트는 큐 상태만
    DONE/DISMISSED 로 전이한다.

    :param request_id: 처리할 PasswordResetRequest id.
    :return: 사용자 목록으로 redirect.
    """
    action = request.form.get('action')
    status_by_action = {'done': RESET_DONE, 'dismiss': RESET_DISMISSED}
    if action not in status_by_action:
        flash('유효하지 않은 처리 유형입니다.', 'error')
        return redirect(url_for('auth.user_list'))

    db = get_db()
    row = db.query(PasswordResetRequest).filter(PasswordResetRequest.id == request_id).first()
    if not row or row.status != RESET_PENDING:
        flash('대기 중인 재설정 요청이 아닙니다.', 'error')
        return redirect(url_for('auth.user_list'))

    submitted = row.username_submitted
    status_before = row.status
    try:
        row.status = status_by_action[action]
        status_after = row.status
        row.handled_by_user_id = session.get('user_id')
        row.handled_at = now_utc_naive()
        db.commit()
        log_access(
            f"재설정 요청 #{request_id} 처리: status {status_before}→{status_after}, "
            f"입력 '{submitted}'",
            session.get('user_id'),
            action='RESET_REQUEST_HANDLE',
            target_type='password_reset_request',
            target_id=request_id,
            detail={'changes': {'status': {'from': status_before, 'to': status_after}}},
        )
        flash('재설정 요청을 처리했습니다.', 'success')
    except Exception:
        db.rollback()
        log_handled_exception("auth handle_reset_request commit")
        flash('재설정 요청 처리 중 오류가 발생했습니다.', 'error')
    return redirect(url_for('auth.user_list'))


@auth_bp.route("/profile", methods=["GET", "POST"])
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
            logger.warning("내 정보 저장 실패: %s", type(e).__name__)  # 오류의 종류만 남긴다
            flash("내 정보를 저장하지 못했습니다. 고친 내용을 다시 적고 저장해 주세요.", "error")
            return render_template("auth/profile.html", user=user)

    return render_template("auth/profile.html", user=user)
