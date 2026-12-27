"""AS 일정 추천 구역에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 추천의 옛 코드를 지울 때 함께 지운다.

추천 창은 일정판(`ship_board`)의 것이고 이 구역에는 주소만 있다. 그래서 일정판의 추천 장면을 빌려 눌러 본다.
스위치를 바꿔도 HTML 은 그대로라 `side_by_side.py` 와 `switch_moment.py` 로는 볼 것이 없다.
"""
from __future__ import annotations

from tools.qa.area_profiles import NEW_YEAR, ApiRun, AreaProfile, BehaveRun

PROFILE = AreaProfile(
    page="/erp/shipment",
    root=".erp-dashboard-shipment",
    fixture="shipment",
    tests="ship_recommend.txt",
    away="/erp/construction/dashboard",
    api=(
        ApiRun("all", "ship_recommend_api.txt"),
        ApiRun("all-pg", "ship_recommend_api.txt", pg=True),
        ApiRun("all-year", "ship_recommend_api.txt", NEW_YEAR)),
    behave=(BehaveRun("all", "ship_recommend"),))
