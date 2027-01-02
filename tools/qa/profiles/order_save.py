"""주문 저장에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 주문 저장의 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.area_profiles import NEW_YEAR, ApiRun, AreaProfile, BehaveRun
from tools.qa.real_orders import plan

MUST_MATCH = ("REV_IF_MATCH_ENFORCED=1",)
#: 저장에는 제 화면이 없어 저장을 부르는 주문 고치기 화면을 적는다.
PROFILE = AreaProfile(
    page="/edit/31", root="#erpEditShell", fixture="orders", tests="order_save.txt", away="/erp/completion",
    api=(
        ApiRun("read", "order_save_read.txt", NEW_YEAR),
        ApiRun("read-pg", "order_save_read.txt", NEW_YEAR, pg=True),
        ApiRun("put", "order_save_put.txt"),
        ApiRun("put-pg", "order_save_put.txt", pg=True),
        ApiRun("write", "order_save_write.txt"),
        ApiRun("write-pg", "order_save_write.txt", pg=True),
        ApiRun("version", "order_save_version.txt", env=MUST_MATCH),
        ApiRun("version-pg", "order_save_version.txt", pg=True, env=MUST_MATCH)),
    behave=(BehaveRun("sheet", "order_save"),),
    stage_addresses=plan(
        "/", "/api/orders/erp/draft", "/api/orders/{order}/structured", "/api/orders/{order}/detail-payload", most=50))
