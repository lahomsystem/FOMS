"""로그인한 사람의 브라우저가 우리 화면에서 보낸 저장 요청만 받는다.

로그인은 쿠키로 알아보므로, 막지 않으면 남의 사이트가 직원의 브라우저를 시켜 우리 서버에 저장하게 만들 수 있다.
그래서 저장하는 요청(POST · PUT · PATCH · DELETE)마다 화면 함수가 돌기 전에 두 가지를 본다.

* 어디서 왔는지: ``Origin`` · ``Referer`` 가 있으면 우리 주소여야 한다.
* 우리가 내준 토큰이 있는지: 화면의 ``<meta name="csrf-token">`` 이나 폼의 숨은 칸에 넣어 준 값이 돌아와야 한다.

토큰 없이 받는 주소는 ``docs/harness/foms_write_guard_manifest.json`` 에 적는다. 서명을 따로 확인하는 웹훅,
로그인 · 가입 화면 같은 것이다. 목록에 없는 주소는 막는 쪽으로 둔다. 새 주소를 적는 것을 잊어도 열리지 않게 하려는 것이다.
"""

from __future__ import annotations

import hmac
import json
import os
from collections.abc import Callable
from dataclasses import dataclass
from functools import wraps
from typing import Any, TypeVar, cast
from urllib.parse import urlparse

from flask import Flask, current_app, jsonify, request, session
from itsdangerous import BadSignature, URLSafeSerializer

from foms.core.records.audit import record_access_denied

F = TypeVar("F", bound=Callable[..., object])
_WRITE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})

_CSRF_SESSION_KEY = "_csrf_seed"
_CSRF_SALT = "foms-csrf-token"
_CSRF_SEED_SALT = "foms-csrf-seed-v1"
_CSRF_HEADER = "X-CSRF-Token"
_CSRF_FIELD = "csrf_token"
_BLOCK_HEADER = "X-Write-Guard"

# 이 파일(foms/core/guard/)에서 저장소 맨 위까지 네 층을 올라간다.
_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
_MANIFEST_PATH = os.path.join(_REPO_ROOT, "docs", "harness", "foms_write_guard_manifest.json")


@dataclass
class _Exempt:
    """토큰 없이 받는 주소. 앱이 켜질 때 목록 파일에서 한 번 채운다."""

    endpoints: frozenset[str] = frozenset()


_exempt = _Exempt()


def _same_origin(value: str) -> bool:
    """``Origin`` · ``Referer`` 머리글이 가리키는 곳이 이 요청이 온 우리 주소와 같은가."""
    parsed = urlparse(value)
    if not parsed.scheme or not parsed.netloc:
        return False
    return f"{parsed.scheme}://{parsed.netloc}" == f"{request.scheme}://{request.host}"


def _foreign_source() -> str | None:
    """다른 곳에서 온 요청이면 어느 머리글이 걸렸는지(``origin`` · ``referer``) 답한다. 머리글이 없으면 걸지 않는다."""
    origin = request.headers.get("Origin")
    if origin and not _same_origin(origin):
        return "origin"
    referer = request.headers.get("Referer")
    if referer and not _same_origin(referer):
        return "referer"
    return None


def _session_id_of(key: str) -> int | None:
    """세션 칸에 든 사용자 번호. 비었거나 숫자가 아니면 None 이다."""
    try:
        return int(session.get(key))
    except (TypeError, ValueError):
        return None


def _audit_block(header_name: str, reason: str) -> None:
    """막은 요청을 로그와 보안 기록에 남긴다.

    화면 함수가 돌기 전이라 뒤따라 커밋해 줄 코드가 없다. 그래서 스스로 커밋하는 도우미를 쓴다.
    같은 사람이 같은 주소에서 60초 안에 또 막히면 도우미가 한 번만 적는다.
    """
    try:
        current_app.logger.warning(
            "write-guard blocked: header=%s reason=%s path=%s ip=%s",
            header_name,
            reason,
            request.path,
            request.remote_addr,
        )
        record_access_denied(
            f"요청 차단(write-guard): {request.method} {request.path} guard={header_name} reason={reason}",
            user_id=_session_id_of("user_id"),
            ip=request.remote_addr,
            endpoint=request.endpoint,
            action=f"write-guard:{reason}",
            structured_action="WRITE_BLOCKED",
            detail={"endpoint": request.endpoint, "reason": reason},
        )
    except Exception:  # noqa: BLE001, S110 — 기록을 못 남겨도 막는 답은 그대로 나가야 한다
        pass  # failopen: intentional: 기록을 못 남겨도 막는 답은 그대로 나가야 한다


def _refusal(error: str) -> Any:
    """막을 때 돌려주는 글. 403 은 부른 쪽이 붙인다."""
    return jsonify({"success": False, "data": None, "error": error})


def require_same_origin_write(header_name: str) -> Callable[[F], F]:
    """저장 요청에 ``header_name: 1`` 머리글이 있어야 하고 우리 화면에서 와야 한다고 화면 함수에 붙인다.

    모든 요청을 보는 :func:`enforce_csrf_origin` 앞에 있던 옛 방식이다. 겹쳐 막으려고 그대로 둔다.
    """

    def decorator(f: F) -> F:
        @wraps(f)
        def wrapper(*args: object, **kwargs: object) -> object:
            if request.method in _WRITE_METHODS:
                if request.headers.get(header_name) != "1":
                    _audit_block(header_name, "missing_header")
                    return _refusal("write header is required"), 403
                foreign = _foreign_source()
                if foreign:
                    _audit_block(header_name, f"invalid_{foreign}")
                    return _refusal(f"invalid request {foreign}"), 403
            return f(*args, **kwargs)

        return cast(F, wrapper)

    return decorator


def _serializer() -> URLSafeSerializer:
    """토큰에 서명하는 도구. 오래 열어 둔 화면에서도 저장되도록 토큰에 끝나는 시각을 두지 않는다."""
    return URLSafeSerializer(current_app.secret_key, salt=_CSRF_SALT)


def _seed_owner() -> int | None:
    """토큰의 주인. 관리자가 다른 계정으로 바꿔 보는 동안에도 원래 관리자다.

    바꿔 보는 계정에 묶으면, 계정을 바꾸기 전에 열어 둔 다른 탭의 토큰이 모두 못 쓰게 되어 저장이 막힌다.
    """
    impersonator = _session_id_of("impersonating_from")
    return impersonator if impersonator is not None else _session_id_of("user_id")


def _seed_for(user_id: int | None) -> str | None:
    """사용자 번호와 앱 비밀값으로 토큰의 씨앗을 만든다. 둘 가운데 하나라도 없으면 None 이다.

    로그인한 사람의 씨앗은 세션에 넣지 않는다. 화면이 새 씨앗을 세션에 넣는 사이에, 먼저 떠난 다른 요청이
    제가 들고 있던 옛 쿠키를 되돌려 쓰면 새 씨앗이 지워지고 그 화면의 저장이 모두 막힌다. 탭을 여럿 열어 둔 사람은
    늘 그렇게 됐다. 계산해서 쓰면 쿠키가 어떻게 바뀌어도, 어느 서버가 받아도 값이 같다.
    """
    if user_id is None:
        return None
    secret = current_app.secret_key
    if not secret:
        return None
    if isinstance(secret, str):
        secret = secret.encode("utf-8")
    return hmac.new(secret, f"{_CSRF_SEED_SALT}:{user_id}".encode(), "sha256").hexdigest()


def _ensure_csrf_seed() -> str:
    """이 요청에서 쓸 씨앗. 로그인 전(로그인 화면 등)이면 아무 값이나 만들어 세션에 넣어 둔다."""
    seed = _seed_for(_seed_owner())
    if seed:
        return seed
    seed = session.get(_CSRF_SESSION_KEY)
    if not seed:
        seed = os.urandom(16).hex()
        session[_CSRF_SESSION_KEY] = seed
        session.permanent = True
    return seed


def generate_csrf_token() -> str:
    """이 사람의 토큰. 화면 틀에서 ``{{ csrf_token() }}`` 으로 부른다."""
    return _serializer().dumps(_ensure_csrf_seed())


def validate_csrf_token(token: str | None) -> bool:
    """요청에 실려 온 토큰이 이 사람에게 내준 것인가.

    이미 열려 있던 화면의 저장이 막히지 않도록 씨앗을 셋까지 견준다. 로그인한 사람의 씨앗, 바꿔 보는 계정의 씨앗,
    세션에 든 씨앗이다.
    """
    if not token:
        return False
    try:
        unsigned = str(_serializer().loads(token))
    except BadSignature:
        return False
    owner, user_id = _seed_owner(), _session_id_of("user_id")
    seeds = [_seed_for(owner)]
    if user_id != owner:
        seeds.append(_seed_for(user_id))
    seeds.append(session.get(_CSRF_SESSION_KEY))
    return any(hmac.compare_digest(unsigned, str(seed)) for seed in seeds if seed)


def _request_csrf_token() -> str:
    """요청에 실려 온 토큰을 머리글 · 폼 · JSON 차례로 찾는다. 없으면 빈 글이다.

    머리글을 먼저 보아, 머리글에 있으면 큰 파일이 실린 본문을 풀지 않는다.
    화면을 닫으며 보내는 요청(sendBeacon)은 머리글을 달 수 없어 JSON 안에 넣어 온다.
    """
    header = request.headers.get(_CSRF_HEADER) or request.headers.get("X-CSRFToken")
    if header:
        return header
    kind = (request.mimetype or "").lower()
    if kind in ("application/x-www-form-urlencoded", "multipart/form-data"):
        field = request.form.get(_CSRF_FIELD)
        if field:
            return field
    if request.is_json or kind == "application/json":
        data = request.get_json(silent=True)
        value = data.get(_CSRF_FIELD) if isinstance(data, dict) else None
        if isinstance(value, str):
            return value
    return ""


def _guard_active() -> bool:
    """저장 요청을 지킬 때인가. 따로 정해 두지 않으면 시험할 때만 끈다."""
    config = current_app.config
    if "WRITE_GUARD_ENABLED" in config:
        return bool(config["WRITE_GUARD_ENABLED"])
    return not config.get("TESTING", False)


def _block(reason: str) -> Any:
    """기록을 남기고 403 으로 막는다. ``X-Write-Guard`` 머리글을 달아, 권한이 없어 난 403 과 가릴 수 있게 한다."""
    _audit_block("csrf-origin", reason)
    response = _refusal("요청 검증에 실패했습니다. 페이지를 새로고침한 뒤 다시 시도해 주세요.")
    response.status_code = 403
    response.headers[_BLOCK_HEADER] = "blocked"
    return response


def enforce_csrf_origin() -> Any:
    """모든 요청 앞에서 돈다. 저장 요청이 우리 화면에서 온 것이 아니면 403 으로 막고, 괜찮으면 None 을 답한다."""
    if request.method not in _WRITE_METHODS or not _guard_active():
        return None
    # 없는 주소는 돌릴 화면 함수가 없으니 막지 않고 404 가 나가게 둔다.
    if request.endpoint is None or request.endpoint in _exempt.endpoints:
        return None
    foreign = _foreign_source()
    if foreign:
        return _block(f"invalid_{foreign}")
    if not validate_csrf_token(_request_csrf_token()):
        return _block("invalid_csrf_token")
    return None


def load_write_guard_manifest() -> dict[str, Any]:
    """토큰 없이 받는 주소 목록을 읽는다. 파일이 없거나 깨졌으면 예외가 난다."""
    with open(_MANIFEST_PATH, encoding="utf-8") as fh:
        return json.load(fh)


def register_write_guard(app: Flask) -> None:
    """앱이 켜질 때 한 번 부른다. 모든 요청 앞에 확인을 걸고, 화면 틀에 토큰 만드는 함수를 넘긴다.

    목록 파일을 읽지 못하면 여기서 예외가 나 앱이 켜지지 않는다. 켜진 채로 웹훅과 로그인을 막는 것보다 낫다.
    """
    routes = load_write_guard_manifest().get("routes", {})
    _exempt.endpoints = frozenset(
        endpoint for endpoint, rule in routes.items() if isinstance(rule, dict) and rule.get("mode") == "exempt"
    )
    app.before_request(enforce_csrf_origin)
    app.context_processor(lambda: {"csrf_token": generate_csrf_token})
