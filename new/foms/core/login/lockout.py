"""로그인을 여러 번 틀리면 잠근다.

횟수와 잠금은 요청 한도(:mod:`foms.core.guard.rate`)와 같은 저장소에 적는다. 손님 주소는 ProxyFix 가 정한 것만 쓴다.
``X-Forwarded-For`` 를 직접 읽으면 머리글을 바꿔 가며 잠금을 피할 수 있다.
"""

from __future__ import annotations

import hashlib
import logging
import os
import unicodedata
from collections.abc import Callable
from typing import Any

from flask import current_app, g, has_app_context, has_request_context, request
from flask_limiter.util import get_remote_address

from foms.platform.request_limits import resolve_body_cap

logger = logging.getLogger("foms.services.security.auth_rate.login_lockout")

__all__ = [
    "LOCK_SCOPE_ACCOUNT",
    "LOCK_SCOPE_PAIR",
    "clear_login_failures",
    "is_login_locked",
    "login_account_lockout_threshold",
    "login_bucket_key",
    "login_lockout_seconds",
    "login_lockout_threshold",
    "login_lockout_window_seconds",
    "normalize_login_username",
    "register_login_failure",
]

# 실패는 둘로 센다. (아이디, 손님 주소)로 세면 한 자리에서 거듭 틀리는 것을 잡으면서, 같은 인터넷을 쓰는
# 옆 사람은 잠그지 않는다. 아이디로만 세는 것은 주소를 바꿔 가며 맞혀 보는 프로그램을 잡는다.
# 남의 아이디를 일부러 틀려 잠글 수도 있지만, 아이디 쪽은 횟수를 넉넉히 두고 잠그는 시간을 짧게 해 감수한다.

#: 몇 번 틀리면 잠글까. 기억하는 비밀번호 두세 개를 두 번씩 넣어 봐도 여섯 번이라, 여덟 번이면 사람의 실수로 보기 어렵다.
THRESHOLD_ENV = "FOMS_LOGIN_LOCKOUT_THRESHOLD"
DEFAULT_THRESHOLD = 8

#: 틀린 횟수를 몇 초 동안 모을까(15분). 이 시간이 지나면 0 부터 다시 센다.
WINDOW_SECONDS_ENV = "FOMS_LOGIN_LOCKOUT_WINDOW_SECONDS"
DEFAULT_WINDOW_SECONDS = 900

#: 몇 초 동안 잠글까(15분). 한 시간에 32번밖에 못 맞혀 볼 만큼 길고, 관리자를 부르지 않고 기다릴 만큼 짧다.
LOCK_SECONDS_ENV = "FOMS_LOGIN_LOCKOUT_SECONDS"
DEFAULT_LOCK_SECONDS = 900

#: 손님 주소와 상관없이 한 아이디로 몇 번 틀리면 잠글까. 두 자리에서 일곱 번씩 틀려도(14번) 걸리지 않게 넉넉히 두었다.
ACCOUNT_THRESHOLD_ENV = "FOMS_LOGIN_ACCOUNT_LOCKOUT_THRESHOLD"
DEFAULT_ACCOUNT_THRESHOLD = 20

#: 무엇을 잠갔는지 감사 기록(``LOGIN_LOCKED``)에 적는 값.
LOCK_SCOPE_PAIR = "ip"
LOCK_SCOPE_ACCOUNT = "account"

# 저장소에 적는 이름의 앞머리. 바꾸면 지금 잠긴 사람이 모두 풀린다.
_KEY_PREFIX = "foms-login"
_ACCOUNT_KEY_PREFIX = "foms-login-acct"

#: 이 요청에서 저장소가 이미 실패했다는 표시(``flask.g``).
_STORAGE_FAILED_FLAG = "_foms_login_lockout_storage_failed"

_FORM_MIMETYPE = "application/x-www-form-urlencoded"


def _env_int(name: str, default: int) -> int:
    """환경변수를 숫자로 읽는다. 없거나 숫자가 아니면 기본값이다.

    부를 때마다 읽어 다시 배포하지 않고도 바꿀 수 있다. 0 이나 음수는 1 로 올린다. 그대로 받으면 잠금이 말없이 꺼진다.
    """
    raw = (os.environ.get(name) or "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError:
        logger.warning("%s=%r 를 정수로 읽지 못했다 — 기본값 %d 을 쓴다", name, raw, default)
        return default
    return max(1, value)


def login_lockout_threshold() -> int:
    """한 자리에서 한 아이디로 몇 번 틀리면 잠그는지."""
    return _env_int(THRESHOLD_ENV, DEFAULT_THRESHOLD)


def login_account_lockout_threshold() -> int:
    """손님 주소와 상관없이 한 아이디로 몇 번 틀리면 잠그는지."""
    return _env_int(ACCOUNT_THRESHOLD_ENV, DEFAULT_ACCOUNT_THRESHOLD)


def login_lockout_window_seconds() -> int:
    """틀린 횟수를 모으는 시간(초)."""
    return _env_int(WINDOW_SECONDS_ENV, DEFAULT_WINDOW_SECONDS)


def login_lockout_seconds() -> int:
    """잠가 두는 시간(초)."""
    return _env_int(LOCK_SECONDS_ENV, DEFAULT_LOCK_SECONDS)


def _peek_form_username() -> str:
    """로그인 폼에서 아이디를 읽는다. 읽으면 안 되는 요청이면 빈 글이다.

    요청 한도는 본문 크기를 막는 확인보다 먼저 돈다. 여기서 폼을 그냥 읽으면 커다란 본문까지 다 읽게 되어
    크기 제한이 소용없어진다. 그래서 크기를 밝혔고 그 크기가 제한 안일 때만 읽는다. 나머지는 주소로만 센다.
    """
    if request.mimetype != _FORM_MIMETYPE:
        return ""
    declared = request.content_length
    cap = resolve_body_cap(request.path or "")
    if declared is None or cap is None or declared > cap.max_body_bytes:
        return ""
    return request.form.get("username") or ""


def _short_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def login_bucket_key(username: str | None = None) -> str:
    """이 로그인 시도를 세는 이름. ``foms-login:<아이디 해시>:<손님 주소>`` 꼴이다.

    아이디를 주지 않으면 요청 폼에서 읽고, 그래도 없으면 주소로만 센다. 해시로 적어야 저장소와 로그에 아이디가
    남지 않고, 아이디에 ``:`` 가 들어 있어도 꼴이 깨지지 않는다. 대소문자나 빈칸은 맞추지 않는다. 맞추면
    다른 두 계정이 같은 칸에 세어지고, 맞추지 않아도 다르게 쓴 아이디로는 로그인할 수 없어 얻는 것이 없다.
    """
    raw = username if username is not None else _peek_form_username()
    address = get_remote_address()
    if not raw:
        return f"{_KEY_PREFIX}:-:{address}"
    return f"{_KEY_PREFIX}:{_short_hash(raw)}:{address}"


def normalize_login_username(raw: str) -> str:
    """계정마다 셀 때 쓰는 아이디. 글자 모양 · 앞뒤 빈칸 · 대소문자 차이를 없앤다.

    없애지 않으면 같은 아이디를 조금씩 다르게 써서 횟수를 늘릴 수 있다. 대소문자만 다른 두 계정은 함께 잠기지만,
    누구로 로그인되는지는 달라지지 않는다.
    """
    return unicodedata.normalize("NFKC", raw).strip().casefold()


def _pair_key(username: str, suffix: str) -> str:
    return f"{login_bucket_key(username)}:{suffix}"


def _account_key(username: str, suffix: str) -> str:
    return f"{_ACCOUNT_KEY_PREFIX}:{_short_hash(normalize_login_username(username))}:{suffix}"


def _limiter_storage() -> Any | None:
    """요청 한도가 쓰는 저장소를 함께 쓴다. 없으면 None 이다.

    연결을 따로 만들지 않아도 되고, 서버가 여러 대여도 같은 횟수를 본다.
    """
    if not has_app_context():
        return None
    for limiter in current_app.extensions.get("limiter") or ():
        try:
            storage = limiter.storage
        except AssertionError:
            # 아직 준비되지 않은 limiter 는 이렇게 답한다.
            continue
        if storage is not None:
            return storage
    return None


def _ask_storage(storage: Any, key: str, action: Callable[[], Any], warning: str) -> Any | None:
    """저장소에 한 번 시킨다. 저장소가 끊겼으면 경고를 남기고 None 을 답한다.

    횟수를 못 센다고 로그인까지 막으면 온 회사가 일을 못 한다. 그래서 잠그지 않고 지나가되 꼭 로그에 남긴다.
    한 요청에서 한 번 실패하면 더 묻지 않는다. 물을 때마다 끊긴 저장소를 기다려야 하기 때문이다.
    저장소가 스스로 밝힌 예외만 잡는다. 코드 잘못까지 삼키면 잠금이 꺼진 줄 모른다.
    """
    if has_request_context() and g.get(_STORAGE_FAILED_FLAG, False):
        return None
    try:
        return action()
    except storage.base_exceptions:
        if has_request_context():
            setattr(g, _STORAGE_FAILED_FLAG, True)
        logger.warning(warning, key, exc_info=True)
        return None


def _incr(storage: Any, key: str, expiry: int) -> int | None:
    """하나 올리고 올린 뒤의 횟수를 답한다. ``expiry`` 초는 처음 올릴 때부터 잰다."""
    return _ask_storage(
        storage,
        key,
        lambda: int(storage.incr(key, expiry)),
        "로그인 잠금 카운터 증가 실패 (key=%s) — 잠금 없이 진행한다(fail-open)",
    )


def _get(storage: Any, key: str) -> int | None:
    return _ask_storage(
        storage,
        key,
        lambda: int(storage.get(key)),
        "로그인 잠금 상태 조회 실패 (key=%s) — 잠기지 않은 것으로 본다(fail-open)",
    )


def _clear(storage: Any, key: str) -> None:
    _ask_storage(
        storage,
        key,
        lambda: storage.clear(key),
        "로그인 잠금 카운터 삭제 실패 (key=%s) — 지우지 못하고 진행한다(fail-open)",
    )


def _count_and_lock(
    storage: Any, fail_key: str, lock_key: str, window: int, threshold: Callable[[], int]
) -> bool:
    """틀린 횟수를 하나 올리고, 정한 횟수에 닿으면 잠근다. 이번에 처음 잠갔으면 True 다.

    잠금 표시도 하나 올려서 세운다. 그러면 여러 서버가 한꺼번에 잠가도 1 을 받은 요청은 하나뿐이라
    감사 기록이 겹치지 않는다. 잠글 때 횟수를 지워, 잠금이 풀리면 처음부터 다시 세게 한다.
    """
    count = _incr(storage, fail_key, window)
    limit = threshold()
    if count is None or count < limit:
        return False
    locked = _incr(storage, lock_key, login_lockout_seconds())
    _clear(storage, fail_key)
    return locked == 1


def is_login_locked(username: str) -> bool:
    """이 로그인 시도가 잠겨 있는가. 저장소를 못 읽으면 잠기지 않은 것으로 본다.

    어느 쪽이 잠갔는지는 알려 주지 않는다. 알려 주면 그 아이디가 있는지 짐작할 수 있다.
    """
    storage = _limiter_storage()
    if storage is None:
        logger.warning("limiter 저장소가 없어 로그인 잠금을 판정할 수 없다(fail-open)")
        return False
    keys = (_pair_key(username, "lock"), _account_key(username, "lock"))
    return any(_get(storage, key) for key in keys)


def register_login_failure(username: str) -> str | None:
    """틀린 로그인을 센다. 이번에 처음 잠갔으면 무엇을 잠갔는지, 아니면 None 을 답한다.

    없는 아이디도 센다. 아이디를 찾아보는 것도 공격이다. 둘 다 잠갔으면 더 큰일인 계정 쪽을 답한다.
    이미 잠긴 시도는 부르는 쪽이 먼저 돌려보내므로, 한 자리에서 잠긴 사람이 계정까지 잠그지는 않는다.
    """
    storage = _limiter_storage()
    if storage is None:
        logger.warning("limiter 저장소가 없어 로그인 실패를 셀 수 없다(fail-open)")
        return None
    window = login_lockout_window_seconds()
    pair_locked = _count_and_lock(
        storage, _pair_key(username, "fail"), _pair_key(username, "lock"), window, login_lockout_threshold
    )
    account_locked = _count_and_lock(
        storage,
        _account_key(username, "fail"),
        _account_key(username, "lock"),
        window,
        login_account_lockout_threshold,
    )
    if account_locked:
        return LOCK_SCOPE_ACCOUNT
    return LOCK_SCOPE_PAIR if pair_locked else None


def clear_login_failures(username: str) -> None:
    """로그인에 성공하면 그동안 틀린 횟수를 지운다.

    지우지 않으면 일곱 번 틀리고 로그인한 사람이 조금 뒤 한 번 더 틀렸을 때 잠긴다. 계정 잠금은 지우지 않는다.
    계정이 잠긴 동안에는 비밀번호를 보지 않아 여기까지 오지 않고, 시간이 지나야 풀린다.
    """
    storage = _limiter_storage()
    if storage is None:
        return
    _clear(storage, _pair_key(username, "fail"))
    _clear(storage, _pair_key(username, "lock"))
    _clear(storage, _account_key(username, "fail"))
