"""주문 찾기에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 주문 찾기의 옛 코드를 지울 때 함께 지운다.

가까운 시공 주문은 PostgreSQL 함수로 읽으므로 읽기는 PostgreSQL 로만 견준다.
"""
from __future__ import annotations

from tools.qa.area_profiles import NEW_YEAR, ApiRun, AreaProfile

PROFILE = AreaProfile(
    page="/storage_dashboard",
    root=".storage-dashboard",
    fixture="orders",
    tests="order_lookup.txt",
    away="/erp/completion",
    api=(
        ApiRun("read-pg", "order_lookup_read.txt", NEW_YEAR, pg=True),
        ApiRun("write", "order_lookup_write.txt"),
        ApiRun("write-pg", "order_lookup_write.txt", pg=True)))
