"""생산 알림과 주문 링크가 여는 화면 주소를 만든다."""

from __future__ import annotations

import datetime
from typing import Any

from foms.areas.production_base.schemas.defect_board import WINDOW_DAYS
from foms.areas.production_base.service.home_access import PRODUCTION_HOME_PATH
from foms.services import datetime_kst

PRODUCTION_HOME_ENDPOINT = "erp_production_page.erp_production_home"

#: 생산 첫 화면에서 주문을 고르는 주소 인자.
HOME_ORDER_PARAM = "order"

#: 생산 변경 알림(``PRODUCTION_ORDER_CHANGED``)이 여는 곳 — '바뀐 것' 탭.
PRODUCTION_CHANGES_HREF = f"{PRODUCTION_HOME_PATH}?tab=changes"

#: 생산 불량 알림(``PRODUCTION_DEFECT_ALERT``)이 여는 곳 — '불량' 탭.
#: ``defect_board.DEFECTS_TAB`` 과 같아야 한다. 이 모듈을 가볍게 두려고 import 하지 않고 시험이 맞춰 본다.
PRODUCTION_DEFECTS_HREF = f"{PRODUCTION_HOME_PATH}?tab=defects"

#: 주문 하나의 작업 시트. '불량' 탭 기간을 넘긴 불량 알림이 연다.
PRODUCTION_SHEET_PATH = "/erp/production/sheet"


def production_order_link(order_id: int, user: Any = None) -> tuple[str, dict[str, int]]:
    """주문 하나를 생산 화면에서 여는 ``(endpoint, url_for 인자)``."""
    return PRODUCTION_HOME_ENDPOINT, {HOME_ORDER_PARAM: int(order_id)}


def production_order_href(order_id: int, user: Any = None) -> str:
    """:func:`production_order_link` 와 같은 곳의 주소 글. ``url_for`` 를 쓰지 않아 요청 밖에서도 된다."""
    return f"{PRODUCTION_HOME_PATH}?{HOME_ORDER_PARAM}={int(order_id)}"


def production_defect_href(order_id: Any = None, reported_at: Any = None) -> str:
    """불량 알림이 여는 곳 — '불량' 탭의 그 주문 줄. 주문 번호가 없으면 탭만 연다.

    알린 때(``reported_at``, UTC naive)가 탭이 보여 주는 기간(``defect_board.WINDOW_DAYS``)보다 오래면 탭에 그 줄이 없으므로 작업
    시트를 연다.
    """
    try:
        oid = int(order_id or 0)
    except (TypeError, ValueError):
        oid = 0
    if oid <= 0:
        return PRODUCTION_DEFECTS_HREF
    if reported_at is not None and _before_defect_window(reported_at):
        return f"{PRODUCTION_SHEET_PATH}/{oid}"
    return f"{PRODUCTION_DEFECTS_HREF}&{HOME_ORDER_PARAM}={oid}"


def _before_defect_window(reported_at: Any) -> bool:
    """알린 때가 '불량' 탭 기간보다 앞인지. 탭 목록과 같은 기준(한국 시각 0시)으로 센다."""
    if not isinstance(reported_at, datetime.datetime):
        return False
    first_day = datetime_kst.get_today_kst() - datetime.timedelta(days=WINDOW_DAYS - 1)
    start = datetime_kst.to_utc_naive(datetime.datetime.combine(first_day, datetime.time(0, 0)), assume_utc_if_naive=False)
    return datetime_kst.to_utc_naive(reported_at) < start
