"""주문 규칙에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 주문 규칙의 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.area_profiles import AreaProfile
from tools.qa.real_orders import QUEST_MADE_NOW, plan

#: 규칙에는 주소가 없어 규칙을 가장 많이 쓰는 주문 고치기 화면만 적고, 견줄 주소는 두지 않는다.
PROFILE = AreaProfile(page="/edit/31", root="#erpEditShell", fixture="orders", tests="order_rules.txt", away="/erp/completion",
    # 규칙에는 주소가 없어, 규칙을 많이 쓰는 화면과 답을 본다.
    without_text=(QUEST_MADE_NOW,),
    stage_addresses=plan(
        "/edit/{order}", "/api/orders/{order}/structured", "/api/orders/{order}/quest", "/erp/dashboard", "/", most=40))
