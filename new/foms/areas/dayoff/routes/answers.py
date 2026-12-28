"""쉬는 날 주소가 돌려주는 답의 모양."""

from __future__ import annotations

from typing import Any

from flask import Response

from foms.core.answers import done, refused


def ok(data: Any, status: int = 200) -> tuple[Response, int]:
    """잘 끝난 답. 사람마다 다른 자료라 브라우저가 간직하지 못하게 한다."""
    response = done(data)
    response.headers["Cache-Control"] = "private, no-store"
    return response, status


def fail(status: int, error: str) -> tuple[Response, int]:
    """들어주지 못한 답."""
    return refused(error, status)
