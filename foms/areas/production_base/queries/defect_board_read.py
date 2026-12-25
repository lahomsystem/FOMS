"""defect_board_read.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

import datetime
from typing import Any

from foms.areas.production_base.schemas.defect_board import WINDOW_DAYS
from foms.services.auth.freelancer_lists import freelancer_mine_sql_filter
from foms.services.common.partner_order_filter import partner_order_clause
from foms.services.datetime_kst import to_utc_naive


def kst_day_start_utc(day: datetime.date) -> datetime.datetime:
    """한국 시각 그날 0시 → UTC naive(새 표 ``reported_at`` 과 견줄 값)."""
    return to_utc_naive(datetime.datetime.combine(day, datetime.time(0, 0)), assume_utc_if_naive=False)


def window_start_utc(today: datetime.date) -> datetime.datetime:
    """'불량' 탭이 보이는 기간(답 138 "14일")의 첫 시각 — 한국 시각 오늘 0시에서 13일 전 0시, UTC naive.

    탭 목록(:func:`board`)과 영업 폰 목록 '불량' 표(:func:`mark_open_defects`, 답 176)가 이 하나를 같이 쓴다 — 표를 보고 탭에 가면
    늘 그 줄이 있게.
    """
    return kst_day_start_utc(today - datetime.timedelta(days=WINDOW_DAYS - 1))


def _scoped_query(query: Any, viewer: Any, mine_only: bool, partner_org: str) -> Any:
    """범위를 건 쿼리(목록 · 오늘 수가 같이 쓴다) — 켜진 프리랜서는 연결 표의 내 주문만(첫 화면 행에 있든 없든, 답 179),
    협력사 거르기는 첫 화면 행과 같은 조건. 쿼리에 붙는 조건일 뿐 따로 읽지 않는다."""
    if mine_only:
        query = query.filter(*freelancer_mine_sql_filter(viewer))  # 영업 폰 목록 · 생산 첫 화면 행과 같은 '내 주문' 조건
    return query.filter(partner_order_clause(partner_org)) if partner_org else query
