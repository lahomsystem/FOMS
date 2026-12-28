"""관리자가 제 브라우저에서만 새 로그인 화면을 먼저 보는 길.

로그인하기 전에는 누가 관리자인지 알 수 없어, 스위치를 '관리자만 새 코드'로 두어도 로그인 화면은 옛 화면이다. 그래서 관리자가
스위치 화면에서 단추를 누르면 그 브라우저에 서명한 쿠키를 하루 동안 둔다. 로그인하지 않은 요청이 그 쿠키를 가져오면 관리자가
연 것으로 본다. 로그인한 뒤에는 쿠키를 보지 않고 그 사람의 역할만 본다.
"""
from __future__ import annotations

from flask import current_app, g, request
from itsdangerous import BadSignature, URLSafeTimedSerializer
from werkzeug.wrappers import Response

#: 로그인 전 화면을 그리는 구역. 몸은 로그인 구역이, 바깥 틀은 공용 틀 구역이 그린다.
AREAS = ("account", "frame")
#: 단추를 누르고 이 초가 지나면 저절로 꺼진다.
SECONDS = 24 * 60 * 60

_COOKIE = "foms_new_login"


def turn(response: Response, *, on: bool) -> None:
    """이 답을 받는 브라우저에서 새 로그인 화면을 먼저 보기 시작하거나 그만둔다."""
    if on:
        response.set_cookie(_COOKIE, _signer().dumps("on"), max_age=SECONDS, httponly=True, secure=request.is_secure, samesite="Lax")
    else:
        response.delete_cookie(_COOKIE)


def is_on() -> bool:
    """지금 요청한 브라우저가 새 로그인 화면을 먼저 보기로 했는가."""
    try:
        return _signer().loads(request.cookies.get(_COOKIE, ""), max_age=SECONDS) == "on"
    except BadSignature:  # 쿠키가 없거나, 하루가 지났거나, 우리가 서명하지 않은 값이다
        return False


def shows(area: str) -> bool:
    """로그인하지 않은 요청이 이 구역의 새 화면을 먼저 볼 차례인가."""
    return area in AREAS and g.get("current_user") is None and is_on()


def _signer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(current_app.secret_key, salt="new-login-preview")
