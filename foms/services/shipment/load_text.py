"""상차지 값(1 · 2 · 12)을 사람이 읽는 글로 — 알림 · 폰 안내 · 감사 글이 같이 쓴다. 12 를 "12공장" 으로 읽지 않게 한 곳에서만 푼다."""
from __future__ import annotations

from typing import Any

from foms.services.shipment.item_load import LOAD_BOTH, places_of_load

#: 두 곳에서 나눠 싣는 값의 글.
BOTH_TEXT = "1 · 2공장 나눠 싣기"


def load_label(value: Any) -> str:
    """``1`` → ``1공장``, ``2`` → ``2공장``, ``12`` → ``1 · 2공장 나눠 싣기``. 모르는 값은 받은 글 그대로(``공장`` 은 붙이지 않는다)."""
    places = places_of_load(value)
    if len(places) == 2:
        return BOTH_TEXT
    if places:
        return f"{places[0]}공장"
    return str(value)


def is_both(value: Any) -> bool:
    """두 곳에서 나눠 싣는 값인가."""
    return len(places_of_load(value)) == 2


__all__ = ["BOTH_TEXT", "LOAD_BOTH", "is_both", "load_label"]
