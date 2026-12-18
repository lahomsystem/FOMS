"""생산 메뉴 · 알림 · 바로가기가 어디로 가나 — 한 곳 규칙(설계서 2026-11-21-production-pc-viewer §9 · 2026-11-27 옛 보드 없애기 §5-1).

* 누구든 새 첫 화면(``/erp/production/home``)으로 간다. 옛 생산 보드는 없앴다(2026-11-27 사장님 "legacy 보드 없애") —
  켜진 프리랜서는 첫 화면에서 '내 주문만', 팀 없는 직원은 보기만 한다(볼 수 있는지는 첫 화면 문지기가 본다).

주문 하나를 가리키는 링크는 ``?order=<id>``(날짜 탭이 그 주문의 날을 고른다, §9-10).

PC 둘째 줄 메뉴 · 폰 아래 메뉴(템플릿 전역 ``production_nav_href``) · 태블릿 · split 레일(``foms_split_view``) · 주문 목록의
'생산 화면 열기'(``board_state_display``) · 검색 바로가기 · 돌아가기 열쇠(``erp_order_deeplink``)가 이 모듈을 본다.
"""

from __future__ import annotations

from typing import Any

from flask import g, has_request_context

from foms.services.production.home_access import PRODUCTION_HOME_PATH

PRODUCTION_HOME_ENDPOINT = "erp_production_page.erp_production_home"
#: 첫 화면이 읽는 주문 고르기 인자(§9-10).
HOME_ORDER_PARAM = "order"
#: 생산 변경 알림(``PRODUCTION_ORDER_CHANGED``) 폰 알림이 여는 곳 — 첫 화면 '바뀐 것' 탭(§9-6).
PRODUCTION_CHANGES_HREF = f"{PRODUCTION_HOME_PATH}?tab=changes"
#: 생산 불량 알림(``PRODUCTION_DEFECT_ALERT``) 폰 알림 · 종 목록이 여는 곳 — 첫 화면 '불량' 탭(설계서 2026-12-01 불량 모아 보기 §5-3).
#: 탭 이름은 ``defect_board.DEFECTS_TAB`` 과 같은 글(시험이 맞춰 본다 — 이 모듈은 가벼운 import 만 둔다).
PRODUCTION_DEFECTS_HREF = f"{PRODUCTION_HOME_PATH}?tab=defects"
#: 주문 하나의 생산 작업 시트(``erp_production_page.erp_production_sheet_page``) — 탭 기간을 넘긴 불량 알림이 연다.
PRODUCTION_SHEET_PATH = "/erp/production/sheet"


def request_user() -> Any:
    """요청 안이면 지금 사용자(``g.current_user``), 요청 밖(순수 함수 시험 · 작업자)이면 None."""
    return getattr(g, "current_user", None) if has_request_context() else None


def production_nav_href(user: Any = None) -> str:
    """생산 메뉴 칸 주소 — 누구든 첫 화면(``user`` 는 부르는 쪽 서명을 지키려고 받기만 한다)."""
    return PRODUCTION_HOME_PATH


def production_order_link(order_id: int, user: Any = None) -> tuple[str, dict[str, int]]:
    """주문 하나를 생산 화면에서 여는 ``(endpoint, url_for 인자)`` — 첫 화면 ``order=``."""
    return PRODUCTION_HOME_ENDPOINT, {HOME_ORDER_PARAM: int(order_id)}


def production_order_href(order_id: int, user: Any = None) -> str:
    """:func:`production_order_link` 의 주소 글(``url_for`` 없이 — 요청 밖에서도 같은 글)."""
    return f"{PRODUCTION_HOME_PATH}?{HOME_ORDER_PARAM}={int(order_id)}"


def production_defect_href(order_id: Any = None, reported_at: Any = None) -> str:
    """불량 알림이 여는 곳 — '불량' 탭에서 그 주문 줄을 짚는다(``&order=<id>``). 번호가 없으면 탭만.

    '불량' 탭은 최근 14일(``defect_board.WINDOW_DAYS``)만 보인다. 알린 때(``reported_at`` = 알림 만든 시각, UTC naive)가 그보다
    오래면 탭에 그 줄이 없어 "최근 14일 동안 알린 불량이 없어요"만 뜬다(12-18 판정) — 그때는 그 주문 작업 시트를 연다.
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
    """알린 때가 '불량' 탭 기간(한국 시각 오늘 0시에서 13일 전 0시)보다 앞인가 — 탭 목록과 같은 잣대."""
    import datetime

    from foms.services.datetime_kst import get_today_kst, to_utc_naive
    from foms.services.production.defect_board import WINDOW_DAYS

    if not isinstance(reported_at, datetime.datetime):
        return False
    first_day = get_today_kst() - datetime.timedelta(days=WINDOW_DAYS - 1)
    start = to_utc_naive(datetime.datetime.combine(first_day, datetime.time(0, 0)), assume_utc_if_naive=False)
    return to_utc_naive(reported_at) < start


__all__ = [
    "production_defect_href",
    "PRODUCTION_CHANGES_HREF",
    "PRODUCTION_DEFECTS_HREF",
    "HOME_ORDER_PARAM",
    "PRODUCTION_HOME_ENDPOINT",
    "production_nav_href",
    "production_order_href",
    "production_order_link",
    "request_user",
]
