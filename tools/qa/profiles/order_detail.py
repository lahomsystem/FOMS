"""휴대폰 주문 상세에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 휴대폰 주문 상세의 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.area_profiles import NEW_YEAR, ApiRun, AreaProfile

PROFILE = AreaProfile(
    page="/erp/orders/6/mobile",
    root=".foms-detail-page-wrap, .foms-label",
    fixture="orders",
    tests="order_detail.txt",
    away="/erp/completion",
    api=(
        ApiRun("read", "order_detail_read.txt", NEW_YEAR),
        ApiRun("read-pg", "order_detail_read.txt", NEW_YEAR, pg=True),
        ApiRun("read-phone", "order_detail_read.txt", NEW_YEAR, phone=True),
        ApiRun("write", "order_detail_write.txt"),
        ApiRun("write-pg", "order_detail_write.txt", pg=True)))
