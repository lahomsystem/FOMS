"""AI 제안함에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. AI 제안함의 옛 코드를 지울 때 함께 지운다.

이 덩이는 제 화면이 없고 제안 표시가 실린 주문 현황에서 돈다.
"""
from __future__ import annotations

from tools.qa.area_profiles import NEW_YEAR, ApiRun, AreaProfile

PROFILE = AreaProfile(
    page="/erp/dashboard",
    root=".erp-pro",
    fixture="orders",
    tests="order_inbox.txt",
    away="/erp/completion",
    api=(
        ApiRun("read", "order_inbox_read.txt", NEW_YEAR),
        ApiRun("read-pg", "order_inbox_read.txt", NEW_YEAR, pg=True),
        ApiRun("write", "order_inbox_write.txt"),
        ApiRun("write-pg", "order_inbox_write.txt", pg=True),
        ApiRun("decide", "order_inbox_decide.txt"),
        ApiRun("decide-pg", "order_inbox_decide.txt", pg=True)))
