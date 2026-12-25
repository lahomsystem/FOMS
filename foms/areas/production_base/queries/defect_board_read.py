"""'불량' 목록을 읽는 기간과, 보는 사람에 따라 주문을 거르는 조건."""

from __future__ import annotations

import datetime
from typing import Any

from foms.areas.production_base.schemas.defect_board import WINDOW_DAYS
from foms.services.auth.freelancer_lists import freelancer_mine_sql_filter
from foms.services.common.partner_order_filter import partner_order_clause
from foms.services.datetime_kst import to_utc_naive


def kst_day_start_utc(day: datetime.date) -> datetime.datetime:
    """한국 시각으로 그날 0시를 시간대 없는 UTC 로 바꾼다(``reported_at`` 과 견줄 값)."""
    return to_utc_naive(datetime.datetime.combine(day, datetime.time(0, 0)), assume_utc_if_naive=False)


def window_start_utc(today: datetime.date) -> datetime.datetime:
    """'불량' 탭이 보여 주는 기간의 첫 시각 — 한국 시각 오늘 0시에서 13일 전 0시(UTC).

    탭 목록과 영업 폰 목록의 '불량' 표가 함께 쓴다. 기간이 다르면 표를 보고 탭에 갔을 때 그 줄이 없다.
    """
    return kst_day_start_utc(today - datetime.timedelta(days=WINDOW_DAYS - 1))


def _scoped_query(query: Any, viewer: Any, mine_only: bool, partner_org: str) -> Any:
    """보는 사람에게 맞게 거른 쿼리. 프리랜서는 자기 주문만 보고, 협력사 거르기는 첫 화면과 같은 조건이다."""
    if mine_only:
        query = query.filter(*freelancer_mine_sql_filter(viewer))  # 영업 폰 목록 · 생산 첫 화면과 같은 '내 주문' 조건
    return query.filter(partner_order_clause(partner_org)) if partner_org else query
