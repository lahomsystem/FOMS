"""AS 화면 주소에서 읽은 값과, 쪽 번호 셈."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from foms.areas.as_board.schemas.filters import AsDashboardFilters, parse_as_dashboard_filters
from foms.services.erp_display import _normalize_for_search
from foms.services.notifications.open_path import is_alert_entry

PER_PAGE = 100
SORT_KEYS = ('received', 'visit', 'completed')


@dataclass(frozen=True)
class PageAsk:
    """AS 화면을 열 때 주소로 물어본 것.

    ``sort_dir_asked`` 는 주소에 적힌 그대로다. 다른 주소로 넘길 때는 이 값을 싣고, 줄을 세울 때는 ``sort_dir`` 를 쓴다.
    """

    filters: AsDashboardFilters
    compact_q: str
    focus_order_id: int | None
    from_alert: bool
    bucket: str | None
    sort_dir_asked: str
    sort_key: str
    page: int

    @property
    def sort_dir(self) -> str:
        """줄 세우는 방향. 'asc' 가 아니면 모두 'desc' 다."""
        return 'asc' if self.sort_dir_asked == 'asc' else 'desc'


def _compact_search_text(value):
    """검색 비교용 문자열 정규화 (NFC + 공백 제거 + 소문자)."""
    normalized = _normalize_for_search(value)
    if not normalized:
        return ''
    return ''.join(normalized.split()).lower()


def read_page_ask(request: Any) -> PageAsk:
    """주소에 붙은 값을 읽는다. 모르는 정렬 기준은 접수일로 본다."""
    args = request.args
    filters = parse_as_dashboard_filters(request)
    sort_key = (args.get('sort_key') or 'received').strip().lower()
    return PageAsk(
        filters=filters,
        compact_q=_compact_search_text(filters.search_q),
        focus_order_id=args.get('focus_order', type=int),
        from_alert=is_alert_entry(args),
        bucket=args.get('bucket'),
        sort_dir_asked=(args.get('sort_dir') or 'desc').strip().lower(),
        sort_key=sort_key if sort_key in SORT_KEYS else 'received',
        page=args.get('page', 1, type=int),
    )


def fit_page(asked: int, total_orders: int) -> tuple[int, int]:
    """(보여 줄 쪽, 모두 몇 쪽). 1보다 작으면 첫 쪽, 넘치면 마지막 쪽이다. 한 건도 없으면 넘친 번호를 그대로 둔다."""
    total_pages = (total_orders + PER_PAGE - 1) // PER_PAGE
    page = max(asked, 1)
    return (min(page, total_pages) if total_pages else page), total_pages
