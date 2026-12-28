"""비밀번호 규칙과 저장하는 방식.

규칙을 통과한 비밀번호인지는 ``users.password_policy_version`` 칸만 보고 안다. 저장된 해시로는 원래 비밀번호가
얼마나 센지 알 수 없어서, 모르면 옛 비밀번호로 친다.

옛 비밀번호를 쓰는 직원도 로그인과 일은 막지 않고, 바꾸라는 띠만 계속 보여 준다. 일하는 직원 가운데 옛 비밀번호가
하나도 남지 않으면 그때부터 규칙이 모두에게 지켜진 것이다.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import func
from werkzeug.security import generate_password_hash

from foms.core.login.session_guard import bump_session_version

#: 규칙을 통과했는지 모르는 옛 비밀번호. 칸의 기본값이다.
POLICY_VERSION_LEGACY: int = 0

#: 규칙을 통과한 비밀번호.
POLICY_VERSION_STRONG: int = 1

#: 새로 정한 비밀번호에 적는 번호.
CURRENT_POLICY_VERSION: int = POLICY_VERSION_STRONG

MIN_STRONG_LENGTH: int = 8

#: 해시를 되풀이하는 횟수. 시험에서는 느려서 ``tests/conftest.py`` 가 낮춘다.
PASSWORD_PBKDF2_ITERATIONS: int = 600_000


def hash_password(plaintext: str) -> str:
    """저장할 해시를 만든다. 비밀번호 해시는 여기서만 만든다. 규칙은 보지 않는다.

    방식을 비워 두면 werkzeug 가 판에 따라 다른 방식을 골라, 저장하는 꼴이 말없이 바뀐다. 그래서 여기에 적어 둔다.
    """
    return generate_password_hash(plaintext, method=f"pbkdf2:sha256:{PASSWORD_PBKDF2_ITERATIONS}")


class WeakPasswordError(ValueError):
    """규칙에 맞지 않는 비밀번호다. 예외의 글을 화면에 그대로 보여 준다."""


def validate_password_strength(password: str | None) -> tuple[bool, str]:
    """비밀번호가 규칙에 맞는지 본다. ``(맞는지, 화면에 보일 까닭)`` 을 답하고, 맞으면 까닭은 빈 글이다."""
    if not password:
        return False, "비밀번호를 입력해주세요."
    if len(password) < MIN_STRONG_LENGTH:
        return False, f"비밀번호는 {MIN_STRONG_LENGTH}자 이상이어야 합니다."
    has_letter = any(ch.isalpha() for ch in password)
    has_digit = any(ch.isdigit() for ch in password)
    if not (has_letter and has_digit):
        return False, "비밀번호는 영문자와 숫자를 모두 포함해야 합니다."
    return True, ""


def set_strong_password(user: Any, plaintext: str | None) -> None:
    """규칙에 맞으면 비밀번호를 바꾸고 그 계정의 로그인을 모두 끊는다. 비밀번호는 이 함수로만 바꾼다.

    규칙에 맞지 않으면 :class:`WeakPasswordError` 를 내고 아무것도 바꾸지 않는다. 다른 길로 바꾸면 한 번 지킨 규칙이
    다시 풀릴 수 있다.
    """
    ok, reason = validate_password_strength(plaintext)
    if not ok:
        raise WeakPasswordError(reason)
    user.password = hash_password(plaintext)
    user.password_policy_version = POLICY_VERSION_STRONG
    bump_session_version(user)


def is_password_legacy(user: Any) -> bool:
    """규칙을 통과했는지 모르는 옛 비밀번호를 쓰는가. 사람이 없으면 ``False``."""
    if user is None:
        return False
    version = getattr(user, "password_policy_version", POLICY_VERSION_LEGACY)
    return (version or POLICY_VERSION_LEGACY) < POLICY_VERSION_STRONG


def _legacy_version_filter() -> Any:
    from models import User  # noqa: PLC0415 — 불러오기만 해도 DB 연결이 만들어진다. 시험은 DB 주소를 정하기 전에 이 파일을 부른다

    return User.password_policy_version < POLICY_VERSION_STRONG


def active_legacy_count(db: Any) -> int:
    """옛 비밀번호를 쓰는, 일하는 직원 수. 꺼 둔 계정은 다시 켤 때 비밀번호를 새로 보므로 세지 않는다."""
    from models import User  # noqa: PLC0415 — _legacy_version_filter 와 같은 까닭

    return db.query(User).filter(User.is_active.is_(True), _legacy_version_filter()).count()


def legacy_counts_by_role(db: Any, *, active_only: bool = True) -> dict[str, int]:
    """역할마다 옛 비밀번호를 쓰는 사람 수. 한 명도 없는 역할은 넣지 않는다."""
    from models import User  # noqa: PLC0415 — _legacy_version_filter 와 같은 까닭

    query = db.query(User.role, func.count(User.id)).filter(_legacy_version_filter())
    if active_only:
        query = query.filter(User.is_active.is_(True))
    rows = query.group_by(User.role).all()
    return {role: count for role, count in rows}


def is_policy_enforced(db: Any) -> bool:
    """일하는 직원이 모두 규칙을 통과한 비밀번호를 쓰는가."""
    return active_legacy_count(db) == 0
