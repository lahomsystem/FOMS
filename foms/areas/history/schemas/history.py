"""수정 이력 화면이 주고받는 값의 모양."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from models import Order

__all__ = ["HistoryAsk", "HistoryPage"]


@dataclass(frozen=True)
class HistoryAsk:
    """누가 무엇을 보려고 수정 이력을 열었는지.

    Attributes:
        words: 찾는 말. 비어 있으면 찾지 않는다.
        date_from: 이날부터 받은 주문(`YYYY-MM-DD`).
        date_to: 이날까지 받은 주문.
        partner_org: 이 협력사 주문만 본다. 비어 있으면 모두 본다.
        page: 몇째 쪽. 1 부터다.
        mine_only: 자기가 맡은 주문만 본다.
        is_freelancer: 목록이 늘 자기 주문뿐인 프리랜서다.
        from_dashboard: 주문 화면에서 찾은 것이 없어 넘어왔다.
        from_search: 통합 검색에서 왔다.
    """

    words: str
    stage: str
    date_from: str
    date_to: str
    partner_org: str
    page: int
    mine_only: bool
    is_freelancer: bool
    from_dashboard: bool
    from_search: bool

    @property
    def has_filter(self) -> bool:
        """무엇이든 골랐는가. 아무것도 안 고르면 온 주문을 읽지 않으려고 목록을 비워 둔다."""
        return bool(self.words or self.stage or self.date_from or self.date_to or self.partner_org)

    @property
    def is_browsing_mine(self) -> bool:
        """고른 것 없이 자기 주문을 훑어보는 중인가."""
        return self.mine_only and not self.has_filter

    @property
    def has_only_words(self) -> bool:
        """처음 연 쪽에서 찾는 말만 적었는가."""
        return bool(self.words) and not (self.stage or self.date_from or self.date_to) and self.page == 1


@dataclass(frozen=True)
class HistoryPage:
    """목록 한 쪽."""

    orders: list[Order]
    number: int
    total_pages: int
    total_orders: int
