"""지도 구역에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 지도의 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.area_profiles import FIRST, ApiRun, AreaProfile, BehaveRun, ScreenRun, Shot
from tools.qa.page_steps import click

ORDER = click("#order-list-content .order-item")
ADDRESS = click("#order-list-content .btn-edit-address")

PROFILE = AreaProfile(
    page="/map_view",
    new_mark="dist/site-map.js",
    root=".header-bar, .map-container",
    fixture="site_map",
    tests="site_map.txt",
    away="/erp/dashboard",
    without_text=(r"\[예: [가-힣]{3}\]",),  # 담당자 칸의 보기 이름을 지어낸 이름으로 바꿨다.
    api=(
        ApiRun("read", "site_map_read.txt"),
        ApiRun("read-pg", "site_map_read.txt", pg=True),
        ApiRun("read-phone", "site_map_read.txt", phone=True),
        ApiRun("write", "site_map_write.txt"),
        ApiRun("write-pg", "site_map_write.txt", pg=True)),
    screens=(
        ScreenRun("map", "site_map_screens.txt"),),
    behave=(
        BehaveRun("look", "site_map", ("filters", "as_filters", "orders", "ship_orders", "leave", "phone_sheet")),
        BehaveRun("save", "site_map", ("managers", "addresses", "refused"))),
    shots=(
        FIRST,
        Shot("order", "주문 하나를 고름", (ORDER,)),
        Shot("address", "주소 고치는 창", (click("#order-detail-panel .order-detail-header button"), ADDRESS))),
    phone_shots=(
        FIRST,
        Shot("list", "목록을 올림", (click(".map-right-panel .order-list-header"),))),
    # 지도에서 Esc 는 열린 것이 없으면 앞 화면으로 돌아간다. 그래서 여기서는 누르지 않는다.
    presses=(ORDER, click("#order-list-content .order-item", 1), ADDRESS),
    phone_presses=(click(".map-right-panel .order-list-header"), ORDER))
