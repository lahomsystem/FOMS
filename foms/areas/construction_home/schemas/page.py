"""시공 화면 한 번에 쓰는 값 — 요청에서 읽은 것, 그릴 화면의 갈래, 읽어 온 목록."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from foms.areas.construction_home.schemas.filters import ConstructionDashboardFilters


@dataclass(frozen=True)
class PageAsk:
    """누가 무엇을 보려고 열었는지."""

    user: Any
    filters: ConstructionDashboardFilters
    partner_org: Any
    page: int
    # 주소에 적힌 그대로다. 날짜가 맞는지는 쓰는 쪽이 가린다.
    day: str | None
    worker: str | None

    @property
    def mine_only(self) -> bool:
        """내 것만 보는지."""
        return self.filters.mine_only


@dataclass(frozen=True)
class PageShape:
    """어느 기기의 어느 화면을 그리는지. 둘 다 비면 PC 목록이거나 휴대폰의 옛 목록이다."""

    tablet: str
    phone: str
    mobile_v2: bool


@dataclass(frozen=True)
class ListedOrders:
    """목록 한 쪽에 놓인 주문과 쪽 번호."""

    page: int
    per_page: int
    total_pages: int = 0
    total_orders: int = 0
    orders: Sequence[Any] = ()
    # PC 목록에 더한, 아직 시공 단계가 아닌 집
    wait_ids: Sequence[int] = ()


def phone_mode(*, phone: bool, focus_order_id: Any, q: str, stage: str, view: str) -> str:
    """휴대폰에서 그릴 화면: ``home`` 첫 화면 · ``site`` 현장 상세 · 빈 글은 옛 목록.

    휴대폰이 아니거나 목록으로 보겠다고 했으면 늘 옛 목록이다. 찾기와 단계 칩도 옛 목록에서 보여 준다.
    """
    if not phone or view == "list":
        return ""
    if focus_order_id:
        return "site"
    if (q or "").strip() or stage:
        return ""
    return "home"
