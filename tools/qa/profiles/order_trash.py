"""주문 휴지통에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 주문 휴지통의 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.area_profiles import NEW_YEAR, ApiRun, AreaProfile

PROFILE = AreaProfile(
    page="/trash",
    root=".container",
    fixture="orders",
    tests="order_trash.txt",
    away="/erp/completion",
    api=(
        ApiRun("read", "order_trash_read.txt", NEW_YEAR),
        ApiRun("read-pg", "order_trash_read.txt", NEW_YEAR, pg=True),
        ApiRun("read-phone", "order_trash_read.txt", NEW_YEAR, phone=True),
        ApiRun("write", "order_trash_write.txt"),
        ApiRun("write-pg", "order_trash_write.txt", pg=True)))
