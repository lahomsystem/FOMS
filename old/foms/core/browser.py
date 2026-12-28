"""브라우저가 기억할 작은 값. 로그인 세션 쿠키에 담기니 번호 몇 개처럼 작은 것만 넣는다."""

from __future__ import annotations

from typing import Any

from flask import session


def recall(name: str) -> Any:
    """이 브라우저가 기억하는 값. 없으면 None 이다. 요청을 처리하는 동안에만 부른다."""
    return session.get(name)


def remember(name: str, value: Any) -> None:
    """이 브라우저에 값을 적어 둔다. 빈 값(0 · 빈 목록 · None)이면 지운다.

    적혀 있는 값과 같으면 손대지 않는다. 그래야 응답마다 쿠키를 다시 보내지 않는다.
    """
    if (value or None) == (session.get(name) or None):
        return
    if value:
        session[name] = value
    else:
        session.pop(name, None)
