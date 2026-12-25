"""협력사에 보여 줄 시공 완료 사진과 AS 진행 — 값 · 오류 · 작은 규칙."""

from __future__ import annotations

CONSTRUCTION_CATEGORY = "construction"
MAX_REF_PHOTOS = 20


class CompletionPhotoError(ValueError):
    """고른 완공 사진이 이 주문의 것이 아닐 때 — 화면에 그대로 보여 줄 수 있는 문구."""
