"""저장하는 주소가 함께 쓰는 머리글 읽기와 쓰기."""

from __future__ import annotations

from flask import Response, request


def read_expected_versions(order_id: int) -> dict[int, int] | None:
    """화면이 보고 있던 주문의 판 번호(``If-Match``). 없으면 None, 숫자가 아니면 ``ValueError``."""
    raw = (request.headers.get('If-Match') or '').strip().strip('"')
    return {order_id: int(raw)} if raw else None


def read_idempotency_key() -> str | None:
    """같은 저장이 두 번 와도 한 번만 하게 하는 열쇠."""
    return (request.headers.get('Idempotency-Key') or '').strip() or None


def with_headers(response: Response, headers: dict[str, str]) -> Response:
    """저장한 뒤의 판 번호 같은 머리글을 답에 붙인다."""
    for name, value in headers.items():
        response.headers[name] = value
    return response
