"""새 주문 넣기에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 새 주문의 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.area_profiles import NEW_YEAR, ApiRun, AreaProfile

SENT = ("FOMS_FIXTURE_SENDS=ok",)
PROFILE = AreaProfile(
    page="/add", root="#addOrderForm, #erp-order, #foms-wizard-root", fixture="orders", tests="order_new.txt", away="/erp/completion",
    api=(
        ApiRun("read", "order_new_read.txt", NEW_YEAR),
        ApiRun("read-phone", "order_new_read.txt", phone=True),
        ApiRun("read-pg", "order_new_read.txt", NEW_YEAR, pg=True),
        ApiRun("write", "order_new_write.txt"),
        ApiRun("write-pg", "order_new_write.txt", pg=True),
        ApiRun("send", "order_new_send.txt", env=SENT),
        ApiRun("send-pg", "order_new_send.txt", pg=True, env=SENT)))
