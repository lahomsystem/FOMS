"""제품과 옵션 고르기 — 값 · 오류 · 작은 규칙."""

from __future__ import annotations


class ItemOptionsError(ValueError):
    """화면에 그대로 보일 옵션 오류(품목 번호 포함)."""
