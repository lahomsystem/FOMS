"""패킹 저장 요청의 본문을 읽는다. 모양이 틀리면 화면에 보일 글과 함께 거절한다."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

from foms.areas.production_base.service.factory_constants import normalize_factory

#: 누락 신고로 받는 값. None 과 빈 글자는 신고를 푸는 뜻이다.
ALLOWED_ISSUES = frozenset({"missing", "damaged", "short"})


class BadPackingRequest(Exception):
    """본문이 틀렸다. `data` 는 답에 함께 실을 값이고, None 이면 그 칸을 빼고 답한다."""

    def __init__(self, message: str, data: Optional[dict[str, Any]] = None) -> None:
        super().__init__(message)
        self.message, self.data = message, data


@dataclass(frozen=True)
class PackingRequest:
    """한 번에 저장할 것. `updates` 와 `add` 는 화면이 보낸 그대로다(되풀이 요청을 가를 때 쓴다)."""

    updates: Optional[list[Any]]
    add: Optional[dict[str, Any]]
    departed: bool
    loaded: Optional[int]
    label: str
    qty: int

    @property
    def new_line(self) -> Optional[dict[str, Any]]:
        """더할 줄. 없으면 None."""
        if not self.label:
            return None
        return {"label": self.label, "qty": self.qty, "factory": (self.add or {}).get("factory")}


def read_request(payload: dict[str, Any]) -> PackingRequest:
    """본문을 검사해 저장할 것으로 바꾼다. 틀리면 `BadPackingRequest`."""
    updates, add, departed = payload.get("updates"), payload.get("add"), bool(payload.get("departed"))
    try:
        loaded = normalize_factory(payload.get("loaded"))
    except ValueError:
        raise BadPackingRequest("공장 값이 올바르지 않아요.", {"code": "BAD_REQUEST"}) from None
    if updates is None and add is None and not departed and loaded is None:
        raise BadPackingRequest("updates·add·departed 중 하나가 필요합니다.")
    if updates is not None and not isinstance(updates, list):
        raise BadPackingRequest("updates는 배열이어야 합니다.")
    if add is not None and not isinstance(add, dict):
        raise BadPackingRequest("add는 객체여야 합니다.")
    _check_issues(updates or [])
    label, qty = _new_line_values(add)
    return PackingRequest(updates, add, departed, loaded, label, qty)


def _check_issues(updates: list[Any]) -> None:
    for update in updates:
        issue = update.get("issue") if isinstance(update, dict) else None
        if issue not in (None, "") and issue not in ALLOWED_ISSUES:
            raise BadPackingRequest("허용되지 않은 issue 값입니다.")


def _new_line_values(add: Optional[dict[str, Any]]) -> tuple[str, int]:
    """더할 줄의 이름과 개수. 개수가 숫자가 아니거나 0 이하면 1 로 본다."""
    if add is None:
        return "", 1
    label = str(add.get("label") or "").strip()
    if not label:
        raise BadPackingRequest("추가 항목 label이 필요합니다.")
    try:
        qty = int(add.get("qty") or 1)
    except (TypeError, ValueError):
        qty = 1
    return label, qty if qty > 0 else 1
