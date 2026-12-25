"""거래명세서 초안을 열고 저장하고 발행 · 정정 · 취소한다 — 값 · 오류 · 작은 규칙."""

from __future__ import annotations


class StatementError(ValueError):
    """화면에 그대로 보일 수 있는 거부 이유. ``status`` 는 HTTP 코드."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status
