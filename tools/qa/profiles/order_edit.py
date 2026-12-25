"""주문 고치기에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 주문 고치기의 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.area_profiles import NEW_YEAR, ApiRun, AreaProfile

PROFILE = AreaProfile(
    page="/edit/31",
    root="#erpEditShell",
    fixture="orders",
    tests="order_edit.txt",
    away="/erp/completion",
    api=(
        ApiRun("read", "order_edit_read.txt", NEW_YEAR),
        ApiRun("read-pg", "order_edit_read.txt", NEW_YEAR, pg=True),
        ApiRun("write", "order_edit_write.txt"),
        ApiRun("write-pg", "order_edit_write.txt", pg=True)))
