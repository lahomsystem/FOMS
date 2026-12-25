"""제작 단계 주소가 함께 쓰는 답."""

from __future__ import annotations

from typing import Any

from flask import Response, jsonify

Answer = tuple[Response, int]


def ok(data: dict[str, Any]) -> Response:
    """성공 답."""
    return jsonify({"success": True, "data": data})


def refused(status: int, message: str) -> Answer:
    """요청을 받지 않은 답. ``message`` 는 화면에 그대로 보인다."""
    return jsonify({"success": False, "error": message}), status


def order_not_found() -> Answer:
    """주문이 없거나 지워졌을 때의 답."""
    return refused(404, "주문을 찾을 수 없어요.")
