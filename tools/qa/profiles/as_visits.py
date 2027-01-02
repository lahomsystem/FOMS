"""AS 저장 구역에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. AS 저장의 옛 코드를 지울 때 함께 지운다.

화면이 없는 구역이라 주소 답과 저장된 것만 견준다. "남이 저장 중" 장면은 줄 잠금이 있어야 해서 모두 PostgreSQL 로 돌린다.
"""
from __future__ import annotations

from tools.qa.area_profiles import NEW_YEAR, ApiRun, AreaProfile
from tools.qa.real_orders import plan

PROFILE = AreaProfile(
    page="/erp/as",
    root=".erp-as-dashboard",
    fixture="as_visits",
    tests="as_visits.txt",
    new_mark=None,
    api=(
        ApiRun("write", "as_visits_write.txt", pg=True),
        ApiRun("write-newyear", "as_visits_write.txt", NEW_YEAR, pg=True)),
    stage_addresses=plan(
        "/erp/as", "/api/orders/{order}/as/finish-ask", "/api/orders/{order}/structured", most=50))
