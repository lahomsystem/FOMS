"""로그인 구역 시험이 부르는 이름이 옛 코드와 새 코드 어디에 있는지 적은 표."""

from __future__ import annotations

from types import ModuleType
from typing import Any

from tests.support.area_paths import AreaPaths

_CODE: dict[str, tuple[str, str]] = {
    "login_lockout": (
        "foms.services.security.auth_rate.login_lockout",
        "foms.services.security.auth_rate.login_lockout",
    ),
    "get_request_user": ("foms.web.auth:get_request_user", "foms.core.auth:get_request_user"),
    "log_access": ("foms.web.auth.routes:log_access", "foms.core.auth:log_access"),
    "normalize_internal_next_url": (
        "foms.services.post_auth_navigation:normalize_internal_next_url",
        "foms.services.post_auth_navigation:normalize_internal_next_url",
    ),
}

#: 가짜는 만든 파일이 아니라 그 이름을 읽어 쓰는 파일에 끼운다.
_PATCHES: dict[str, tuple[str, str]] = {
    "lockout_storage": (
        "foms.services.security.auth_rate.login_lockout:_limiter_storage",
        "foms.services.security.auth_rate.login_lockout:_limiter_storage",
    ),
}

#: 이 구역의 화면 파일.
_FILES: dict[str, tuple[str, str]] = {
    "login_template": ("auth/login.html", "account/login.html"),
    "register_template": ("auth/register.html", "account/register.html"),
    "password_reset_template": ("auth/password_reset_request.html", "account/password_reset_request.html"),
    "profile_template": ("auth/profile.html", "account/profile.html"),
}

_TABLE = AreaPaths("account", _CODE, _PATCHES, _FILES)


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)


def patch_target(name: str) -> tuple[ModuleType, str]:
    """시험이 바꿔치기할 (모듈, 속성 이름)을 준다."""
    return _TABLE.patch_target(name)
