"""출고 일정판 요청 하나가 무엇을 보려는지 정한다(볼 날짜 · 볼 범위)."""

from __future__ import annotations

import datetime
from dataclasses import dataclass, replace
from typing import Any

from foms.areas.ship_board.schemas.filters import ShipmentDashboardFilters
from foms.areas.ship_board.service.page_parts import ship_phone_v2_on
from foms.areas.ship_board.service.phone_scope import VIEW_MINE, PhoneScope, phone_scope
from foms.services.auth.freelancer_lists import is_list_freelancer

#: 패널이 보이는 끝 날 = 오늘 + 이만큼.
_PANEL_DAYS_AHEAD = 14


@dataclass(frozen=True)
class PageAsk:
    """요청 하나가 볼 것.

    Attributes:
        user: 보는 사람(없을 수 있다).
        today: 한국 시각의 오늘.
        search_q: 검색어.
        date_from: 기간 보기의 첫날.
        date_to: 기간 보기의 끝 날.
        use_range: 기간 보기인가. 아니면 하루 보기다.
        selected_date: 보는 날.
        day_locked: 주소에 볼 날짜가 적혀 있나.
        mine_only: 내 주문만 보나.
        is_construction: 시공팀인가(보는 사람이 없으면 None).
        partner_org: 협력사 거르기 값.
        freelancer: 제 주문만 보는 프리랜서인가.
        pc_table_only: 휴대폰 [저장]이 PC 표만 받는 요청인가.
        phone_v2: 휴대폰 하루 출고표를 그리나.
        scope: 휴대폰의 '내 주문 | 전체' 범위. 휴대폰 화면이 아니면 None.
    """

    user: Any
    today: datetime.date
    search_q: str
    date_from: str
    date_to: str
    use_range: bool
    selected_date: str
    day_locked: bool
    mine_only: bool
    is_construction: Any
    partner_org: str
    freelancer: bool
    pc_table_only: bool
    phone_v2: bool
    scope: PhoneScope | None = None

    @property
    def today_text(self) -> str:
        """오늘이자 패널 첫날('YYYY-MM-DD')."""
        return self.today.strftime('%Y-%m-%d')

    @property
    def panel_last(self) -> datetime.date:
        """패널 끝 날."""
        return self.today + datetime.timedelta(days=_PANEL_DAYS_AHEAD)

    @property
    def panel_end(self) -> str:
        """패널 끝 날('YYYY-MM-DD')."""
        return self.panel_last.strftime('%Y-%m-%d')

    @property
    def panel_days(self) -> list[str]:
        """패널에 서는 날을 차례대로."""
        return [(self.today + datetime.timedelta(days=i)).isoformat() for i in range(_PANEL_DAYS_AHEAD + 1)]

    @property
    def searching(self) -> bool:
        """검색어가 있나."""
        return bool(self.search_q and self.search_q.strip())

    @property
    def search_list(self) -> bool:
        """PC 검색인가. 휴대폰 검색은 맞는 일정을 따로 모아 보이므로 그날 표는 검색하지 않을 때처럼 뽑는다."""
        return self.searching and not self.phone_v2

    @property
    def search_all(self) -> bool:
        """날짜와 상관없이 전체에서 찾나. 기간을 적은 주소는 그 기간 안에서만 찾는다."""
        return self.search_list and not self.use_range

    @property
    def panel_search(self) -> str:
        """14일 패널을 거를 검색어. 전체 검색 중에는 거르지 않는다 — 날짜를 누르면 그날 출고 표로 간다."""
        return '' if self.search_all else self.search_q

    @property
    def panel_day(self) -> str:
        """패널에서 고른 날로 보일 날. 전체 검색 중에는 없다."""
        return '' if self.search_all else self.selected_date

    @property
    def phone_mine_list(self) -> bool:
        """휴대폰 '내 주문' 2주 화면인가."""
        return self.scope is not None and self.scope.view == VIEW_MINE and not self.searching

    @property
    def mine_user(self) -> Any:
        """'내 주문'만 볼 때 그 사람. 거르지 않으면 None."""
        return self.user if self.mine_only and self.user else None

    @property
    def day(self) -> str | None:
        """하루 보기의 그날. 기간 보기와 전체 검색이면 None."""
        return None if self.use_range or self.search_all else self.selected_date

    @property
    def span(self) -> tuple[str, str] | None:
        """기간 보기의 (첫날, 끝 날). 하루 보기와 전체 검색이면 None."""
        return (self.date_from, self.date_to) if self.use_range else None

    @property
    def day_args(self) -> dict[str, str | None]:
        """줄에 값을 붙이는 함수들이 받는 볼 날짜 셋."""
        first, last = self.span or (None, None)
        return {"target_date": self.day, "date_from": first, "date_to": last}


def read_page_ask(user: Any, today: datetime.date, filters: ShipmentDashboardFilters, *, partner_org: str,
                  view_arg: str | None, pc_table_only: bool) -> PageAsk:
    """주소에서 읽은 값에 보는 사람의 범위를 더한다.

    Args:
        user: 보는 사람.
        today: 한국 시각의 오늘.
        filters: 주소에서 읽은 검색어 · 날짜 · 범위.
        partner_org: 협력사 거르기 값.
        view_arg: 휴대폰 탭 값(주소의 ``ship_view``).
        pc_table_only: 휴대폰 [저장]이 PC 표만 받는 요청인가.
    """
    freelancer = is_list_freelancer(user)
    ask = PageAsk(
        user=user, today=today, search_q=filters.search_q, date_from=filters.date_from, date_to=filters.date_to,
        use_range=filters.use_range, selected_date=filters.selected_date,
        day_locked=filters.user_locked_calendar_date, mine_only=filters.mine_only,
        is_construction=filters.is_construction, partner_org=partner_org, freelancer=freelancer,
        pc_table_only=pc_table_only, phone_v2=ship_phone_v2_on(user, pc_table_only=pc_table_only))
    return _in_phone_scope(ask, view_arg) if ask.phone_v2 else ask


def _in_phone_scope(ask: PageAsk, view_arg: str | None) -> PageAsk:
    """휴대폰의 '내 주문 | 전체' 를 거르기 값에 옮긴다.

    '내 주문' 은 오늘부터 패널 끝까지의 기간 보기로 돌린다. 이미 읽는 14일 패널에서 줄을 뽑아 쿼리가 늘지 않는다.
    """
    scope = phone_scope(ask.user, freelancer=ask.freelancer, global_mine=ask.mine_only, view_arg=view_arg,
                        day_arg=ask.day_locked or ask.use_range)
    ask = replace(ask, scope=scope, mine_only=scope.mine_only)
    if not ask.phone_mine_list:
        return ask
    return replace(ask, date_from=ask.today_text, date_to=ask.panel_end, use_range=True, selected_date=ask.today_text)
