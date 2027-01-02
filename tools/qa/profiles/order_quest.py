"""주문 할 일 승인에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 할 일 승인의 옛 코드를 지울 때 함께 지운다.

이 덩이는 제 화면이 없고 할 일 단추가 실린 주문 현황에서 돈다.
"""
from __future__ import annotations

from tools.qa.area_profiles import NEW_YEAR, ApiRun, AreaProfile, BehaveRun
from tools.qa.real_orders import plan

PROFILE = AreaProfile(
    page="/erp/dashboard",
    root=".erp-dashboard-orders",
    fixture="orders",
    tests="order_quest.txt",
    new_mark=None,
    away="/erp/completion",
    api=(
        ApiRun("read", "order_quest_read.txt", NEW_YEAR),
        ApiRun("read-pg", "order_quest_read.txt", NEW_YEAR, pg=True),
        ApiRun("write", "order_quest_write.txt"),
        ApiRun("write-pg", "order_quest_write.txt", pg=True)),
    behave=(BehaveRun("card", "order_quest"),),
    stage_addresses=plan("/api/orders/{order}/quest"),
    # 할 일이 아직 없는 주문은 물을 때마다 그 시각으로 지어 답한다.
    without_text=(r'\s*"(?:created|updated)_at": "[^"]*",?',))
