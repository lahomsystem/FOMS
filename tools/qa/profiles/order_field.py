"""줄에서 바로 고치기에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 줄에서 바로 고치기의 옛 코드를 지울 때 함께 지운다.

이 덩이는 제 화면이 없고 저장 주소 하나뿐이다. 그 주소를 부르는 주문 현황을 화면으로 적는다.
주문 번호에 글자를 넣은 줄의 답이 SQLite 와 PostgreSQL 에서 달라, 운영과 같은 PostgreSQL 로만 견준다.
"""
from __future__ import annotations

from tools.qa.area_profiles import ApiRun, AreaProfile
from tools.qa.real_orders import plan

PROFILE = AreaProfile(
    page="/erp/dashboard",
    root=".erp-dashboard-orders",
    fixture="orders",
    tests="order_field.txt",
    away="/erp/completion",
    api=(
        ApiRun("write-pg", "order_field_write.txt", pg=True),
        ApiRun("status-pg", "order_stage_field.txt", pg=True)),
    stage_addresses=plan(
        "/erp/dashboard", "/api/orders/{order}/events", "/api/orders/{order}/structured", most=50))
