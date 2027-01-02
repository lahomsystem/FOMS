"""주문 뒷일에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 주문 뒷일의 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.area_profiles import AreaProfile
from tools.qa.real_orders import plan

#: 뒷일은 화면 없이 때맞춰 도는 일이다. 결과가 보이는 주문 고치기 화면만 적고, 견줄 주소는 두지 않는다.
PROFILE = AreaProfile(page="/edit/31", root="#erpEditShell", fixture="orders", tests="order_upkeep.txt", away="/erp/completion",
    stage_addresses=plan(
        "/", "/trash", "/?status=COMPLETED", "/api/orders/{order}/structured", "/api/orders/{order}/events", most=40))
