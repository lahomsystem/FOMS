"""로그인 구역 비교용 준비물. 자료와 계정은 `board` 것을 그대로 쓴다.

로그아웃하면 그 로그인의 표지가 사용자 줄에 남는다. 표지는 서버마다 무작위라 옛 서버와 새 서버의 DB 를 견줄 수 없어,
이 준비물에서는 표지를 차례대로 짓는다. 로그아웃이 표지를 거둬들이는 일은 그대로 돈다.
실행: python -m tools.qa.fixtures.account --db <파일> --egress-log <파일> [--port N]
"""
from __future__ import annotations

from itertools import count
from typing import Any

from tools.qa.fixtures import board, serve

LOGINS = board.LOGINS
ENV = board.ENV


def _count_sessions() -> None:
    """로그인 표지를 1번부터 차례대로 짓게 바꾼다(이 서버 안에서만)."""
    from foms.services.security import session_guard

    if not hasattr(session_guard, "new_session_id"):
        raise LookupError("로그인 표지를 짓는 함수가 옮겨졌습니다. 이 준비물이 바꿀 곳을 새 자리로 고쳐 주세요")
    numbers = count(1)
    session_guard.new_session_id = lambda: f"qa-sid-{next(numbers)}"


def seed(ctx: Any) -> None:
    """`board` 와 같은 자료를 심는다."""
    _count_sessions()
    board.seed(ctx)


if __name__ == "__main__":
    serve(seed, logins=LOGINS)
