"""주문 목록에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 주문 목록의 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.area_profiles import NEW_YEAR, ApiRun, AreaProfile

PROFILE = AreaProfile(
    page="/",
    root=".order-list-container",
    fixture="orders",
    tests="order_list.txt",
    away="/erp/completion",
    api=(
        ApiRun("read", "order_list_read.txt", NEW_YEAR),
        ApiRun("read-pg", "order_list_read.txt", NEW_YEAR, pg=True),
        ApiRun("read-phone", "order_list_phone.txt", NEW_YEAR, phone=True),
        ApiRun("write", "order_list_write.txt"),
        ApiRun("write-pg", "order_list_write.txt", pg=True)))
