"""로그인을 서버에서 끊을 수 있게 한다.

로그인했다는 표시는 서명한 쿠키에만 있어서 서버가 지울 수 없다. 대신 사용자 줄의 두 칸과 견줘 끊는다. 요청마다
어차피 읽는 줄이라 조회가 늘지 않는다.

- ``session_version``: 비밀번호나 역할이 바뀌면 하나 올린다. 그 계정의 로그인이 모두 끊긴다.
- ``revoked_session_ids``: 로그아웃한 로그인의 표. 그 기기만 끊긴다.
"""

from __future__ import annotations

import secrets
import time
from typing import Any, MutableMapping

SESSION_VERSION_KEY = "sv"
SESSION_ID_KEY = "sid"
IMPERSONATOR_VERSION_KEY = "impersonator_sv"

#: 쿠키가 사는 30일에 하루를 더했다. 이보다 오래된 표는 쿠키가 이미 죽어 둘 까닭이 없다.
_REVOKE_TTL_SECONDS = 31 * 24 * 3600
_REVOKE_MAX = 200


def new_session_id() -> str:
    """로그인 하나를 가리키는 새 표."""
    return secrets.token_urlsafe(9)


def user_session_version(user: Any) -> int:
    """이 계정의 지금 번호. 적힌 것이 없으면 0."""
    return int(getattr(user, "session_version", None) or 0)


def pin_session(sess: MutableMapping[str, Any], user: Any) -> None:
    """로그인한 세션에 이 계정의 지금 번호와 새 표를 적는다."""
    sess[SESSION_VERSION_KEY] = user_session_version(user)
    sess[SESSION_ID_KEY] = new_session_id()


def _revoked_ids(user: Any) -> set[str]:
    entries = getattr(user, "revoked_session_ids", None) or []
    return {str(e.get("sid")) for e in entries if isinstance(e, dict) and e.get("sid")}


def session_is_current(
    sess: MutableMapping[str, Any], user: Any, *, version_key: str = SESSION_VERSION_KEY
) -> bool:
    """아직 살아 있는 로그인인가. 번호가 같고 로그아웃한 표가 아니어야 한다.

    번호가 없는 세션은 0 으로 본다. 계정의 번호도 0 에서 시작하므로, 번호를 적기 전에 로그인한 사람이 한꺼번에
    로그아웃되지 않는다.
    """
    try:
        pinned = int(sess.get(version_key) or 0)
    except (TypeError, ValueError):
        return False
    if pinned != user_session_version(user):
        return False
    sid = sess.get(SESSION_ID_KEY)
    return not (sid and str(sid) in _revoked_ids(user))


def impersonator_ok(sess: MutableMapping[str, Any]) -> bool:
    """남의 계정으로 바꿔 들어온 관리자가 아직 관리자이고 로그인도 살아 있는가. 바꿔 들어온 세션이 아니면 ``True``.

    관리자 줄은 바꿔 들어온 세션에서만 한 번 더 읽는다.
    """
    admin_id = sess.get("impersonating_from")
    if not admin_id:
        return True
    from foms.core.db import get_db  # noqa: PLC0415 — 불러오기만 해도 DB 연결이 만들어진다. 시험은 DB 주소를 정하기 전에 이 파일을 부른다
    from models import User  # noqa: PLC0415 — 위와 같은 까닭

    try:
        admin = get_db().get(User, int(admin_id))
    except (TypeError, ValueError):
        return False
    if admin is None or not admin.is_active or (admin.role or "").strip().upper() != "ADMIN":
        return False
    return session_is_current(sess, admin, version_key=IMPERSONATOR_VERSION_KEY)


def revoke_session(user: Any, sid: Any) -> None:
    """로그아웃한 로그인의 표를 적어 그 기기만 끊는다. 커밋은 부르는 쪽이 한다."""
    if not sid:
        return
    now = int(time.time())
    entries = getattr(user, "revoked_session_ids", None) or []
    kept = [e for e in entries if isinstance(e, dict) and now - int(e.get("at") or 0) < _REVOKE_TTL_SECONDS]
    kept.append({"sid": str(sid), "at": now})
    # JSON 칸은 새 목록을 넣어야 바뀐 줄 안다. 있던 목록에 더하면 저장되지 않는다.
    user.revoked_session_ids = kept[-_REVOKE_MAX:]


def bump_session_version(user: Any) -> None:
    """이 계정의 로그인을 모두 끊는다. 커밋은 부르는 쪽이 한다."""
    user.session_version = user_session_version(user) + 1
