"""출고 배정 구역에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 배정의 옛 코드를 지울 때 함께 지운다.

이 구역은 저장하는 주소만 있고 제 화면이 없다. 그래서 일정판(`ship_board`)에서 저장하는 장면을 빌려 눌러 본다.
스위치를 바꿔도 HTML 은 그대로라 `side_by_side.py` 와 `switch_moment.py` 로는 볼 것이 없다.
"""
from __future__ import annotations

from tools.qa.area_profiles import NEW_YEAR, ApiRun, AreaProfile, BehaveRun
from tools.qa.real_orders import plan

PROFILE = AreaProfile(
    page="/erp/shipment",
    new_mark=None,  # 이 구역만 켜면 화면은 옛것 그대로다
    root=".erp-dashboard-shipment",
    windows=".modal.show, dialog[open], .foms-ship-names, .ship-as-modal, .prb-pop",
    fixture="shipment",
    tests="ship_assign.txt",
    away="/erp/construction/dashboard",
    api=(
        ApiRun("write", "ship_assign_api.txt"),
        ApiRun("write-pg", "ship_assign_api.txt", pg=True),
        ApiRun("write-year", "ship_assign_api.txt", NEW_YEAR)),
    behave=(
        BehaveRun("pc", "ship_assign", ("pc_*",)),
        BehaveRun("hand", "ship_assign", ("tab_*", "phone_*"))),
    stage_addresses=plan(
        "/erp/shipment", "/erp/shipment?date={today}", "/erp/shipment?date={built}", "/api/orders/{order}/structured",
        most=40))
