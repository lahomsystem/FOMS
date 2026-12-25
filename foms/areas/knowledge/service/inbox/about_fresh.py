"""③ 질문 카드 — 카드가 생긴 뒤 다루는 지식이 바뀌었나."""

from __future__ import annotations

from typing import Any, Mapping

__all__ = ["RECORDED", "about_changed", "about_view"]

#: ``about_items`` 항목의 속 칸 — 지금 판 기록 시각(화면 응답에는 빠진다).
RECORDED = "_recorded_at"


def _made_with(change: Any) -> Mapping[str, Any]:
    """카드를 만들 때 payload 칸 값(만들기 제안의 '후')."""
    entry = (change.fields or {}).get("payload") if isinstance(change.fields, dict) else None
    after = entry.get("after") if isinstance(entry, dict) else None
    return after if isinstance(after, dict) else {}


def about_changed(change: Any, item: Mapping[str, Any]) -> bool:
    """카드(``change``)가 생긴 뒤 다루는 지식(``item`` — :func:`.inbox.about_items` 한 항목)이 바뀌었나(모듈 설명의 판정)."""
    made = _made_with(change)
    version = made.get("target_version")
    if made.get("target") == item.get("key") and type(version) is int:
        return version != item.get("version")
    recorded, created = item.get(RECORDED), getattr(change, "created_at", None)
    return bool(recorded is not None and created is not None and created < recorded)


def about_view(change: Any, item: Mapping[str, Any]) -> dict[str, Any]:
    """화면에 보낼 항목 — 속 칸을 빼고 ``changed_since`` 를 더한다."""
    out = {k: v for k, v in item.items() if k != RECORDED}
    out["changed_since"] = about_changed(change, item)
    return out
