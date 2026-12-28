"""주소가 돌려주는 답의 공통 모양."""

from __future__ import annotations

from typing import Any

from flask import Response, jsonify

__all__ = ["done", "refused"]


def done(data: Any = None) -> Response:
    """잘 끝난 답."""
    return jsonify({"success": True, "data": data, "error": None})


def refused(message: str, status: int) -> tuple[Response, int]:
    """들어주지 못한 답. ``message`` 는 직원이 화면에서 그대로 읽는다."""
    return jsonify({"success": False, "data": None, "error": message}), status
