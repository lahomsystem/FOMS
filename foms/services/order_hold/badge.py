"""공장 화면이 읽는 생산 보류(``production.hold``)를 주문 보류에 맞춘다.

이 값이 켜지면 공장은 제작 시작과 완료를 하지 못한다. 그래서 주문 전체를 보류했을 때만 켜고, 일부 제품만 보류하면 끈다.
"""

from __future__ import annotations

from typing import Any, Optional

from foms.services.order_hold.scope import ALL, hold_scope, read_hold_doc
from foms.services.production.order_write_helpers import _append_hold_history


def match_badge(doc: dict[str, Any], user_name: Optional[str]) -> None:
    """고치는 중인 주문 문서의 생산 보류를 켜거나 끈다. 끌 때는 까닭을 이력에 남긴다."""
    production = doc.get("production") if isinstance(doc.get("production"), dict) else {}
    shown = production.get("hold") if isinstance(production.get("hold"), dict) else {}
    should_show = hold_scope(doc) == ALL
    if bool(shown.get("active")) == should_show:
        return
    if should_show:
        hold = read_hold_doc(doc)
        production["hold"] = {"active": True, "reason": hold.get("reason") or "", "at": hold.get("held_at"), "by_name": user_name}
    else:
        _append_hold_history(production, user_name)
        production["hold"] = {"active": False, "reason": "", "at": None, "by_name": None}
    doc["production"] = production
