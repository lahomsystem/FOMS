"""AS 일정 추천 구역에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 추천의 옛 코드를 지울 때 함께 지운다.

추천 창은 일정판(`ship_board`)의 것이고 이 구역에는 주소만 있다. 그래서 일정판의 추천 장면을 빌려 눌러 본다.
스위치를 바꿔도 HTML 은 그대로라 `side_by_side.py` 와 `switch_moment.py` 로는 볼 것이 없다.
"""
from __future__ import annotations

from tools.qa.area_profiles import NEW_YEAR, ApiRun, AreaProfile, BehaveRun, Get
from tools.qa.profiles.ship_board import busy_day, orders_of

ASK = "/api/erp/shipment/as-recommendations"


def stage_addresses(get: Get) -> list[str]:
    """출고가 있는 날의 주문마다 추천을 물어본다. 물어보기만 하고 붙이거나 떼지 않는다."""
    day = busy_day(get)
    numbers = orders_of(get, day)[:25]
    alone = [f'POST {ASK} {{"order_ids": [{number}], "selected_date": "{day}"}}' for number in numbers]
    return [*alone, f'POST {ASK} {{"order_ids": [{", ".join(numbers)}]}}']


PROFILE = AreaProfile(
    page="/erp/shipment",
    new_mark=None,  # 이 구역만 켜면 화면은 옛것 그대로다
    stage_addresses=stage_addresses,
    root=".erp-dashboard-shipment",
    fixture="shipment",
    tests="ship_recommend.txt",
    away="/erp/construction/dashboard",
    api=(
        ApiRun("all", "ship_recommend_api.txt"),
        ApiRun("all-pg", "ship_recommend_api.txt", pg=True),
        ApiRun("all-year", "ship_recommend_api.txt", NEW_YEAR)),
    behave=(BehaveRun("all", "ship_recommend"),))
