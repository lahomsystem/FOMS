"""재시공 주소가 함께 쓰는 답 꼴과 거절."""

from __future__ import annotations

from functools import wraps
from typing import Any, Callable

from flask import Response, jsonify

Answer = tuple[Response, int]


class Refusal(Exception):
    """요청을 받을 수 없다. ``code`` 는 화면이 갈라 읽고 ``message`` 는 그대로 보인다."""

    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


def ok(data: Any) -> Answer:
    """성공 답. 사람마다 다른 자료라 브라우저에 남기지 않는다."""
    response = jsonify({"success": True, "data": data, "error": None})
    response.headers["Cache-Control"] = "private, no-store"
    return response, 200


def answers_refusals(view: Callable[..., Answer]) -> Callable[..., Answer]:
    """view 안에서 던진 ``Refusal`` 을 화면이 읽는 실패 답으로 바꾼다."""

    @wraps(view)
    def answered(*args: Any, **kwargs: Any) -> Answer:
        try:
            return view(*args, **kwargs)
        except Refusal as no:
            return jsonify({"success": False, "data": None, "code": no.code, "error": no.message,
                            "message": no.message}), no.status

    return answered
