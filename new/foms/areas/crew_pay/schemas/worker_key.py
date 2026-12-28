"""기사님 이름을 견줄 때 쓰는 열쇠."""

from __future__ import annotations

from typing import Any


def norm_name(name: Any) -> str:
    """이름 견줄 열쇠 — 앞뒤 공백 빼고 소문자(출고 화면 시공자 견주기 ``item_workers.norm_name`` 과 같은 규칙)."""
    return str(name or "").strip().lower()
