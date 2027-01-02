"""주문 견적서 미리 보기에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.area_profiles import ApiRun, AreaProfile
from tools.qa.real_orders import plan

PROFILE = AreaProfile(
    page="/api/orders/1/estimate-preview",
    root="body",
    new_mark=None,  # 화면이 없어 답만 견준다
    fixture="estimate",
    tests="order_estimate.txt",
    api=(
        ApiRun("read", "order_estimate_read.txt"),
        ApiRun("read-pg", "order_estimate_read.txt", pg=True)),
    stage_addresses=plan(
        "/api/orders/abc/estimate-preview","/api/orders/{order}/estimate-preview"))
