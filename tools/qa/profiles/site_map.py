"""지도 구역에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 지도의 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.area_profiles import FIRST, ApiRun, AreaProfile, BehaveRun, ScreenRun, Shot
from tools.qa.page_steps import click
from tools.qa.real_orders import plan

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
    phone_presses=(click(".map-right-panel .order-list-header"), ORDER),
    stage_addresses=plan(
        "/map_view?dashboard=as&bucket=pending", "/api/map_data", "/api/map_data?limit=2", "/api/map_data?status=MEASURED",
        "/api/map_data?date={today}", "/api/map_data?date={today}&status=MEASURE", "/api/map_data?date={today}&limit=2",
        "/api/map_data?dashboard=as&avail_days=weekday&avail_time=pm",
        "/api/map_data?dashboard=as&bucket=unassigned&avail_days=weekend",
        "/api/map_data?dashboard=measurement&date={today}&limit=3", "/api/map_data?manager={manager}", "/api/map_data?q={name}",
        "/api/map_data?manager={manager}&q={name}", "/api/map_data?dashboard=as&manager={manager}",
        "/api/map_data?dashboard=measurement&date={measured}&q={name}",
        "/api/map_data?dashboard=measurement&date={measured}&search={name}", "/api/map_data?dashboard=shipment&o={order}-1",
        "/api/map_data?dashboard=shipment&date={built}&o={order}-1", "/api/calculate_route",
        "/map_view", "/api/map_data?dashboard=as", "/api/map_data?dashboard=as&bucket=visit_confirmed",
        "/api/map_data?dashboard=as&bucket=pending", "/api/map_data?dashboard=as&bucket=unassigned",
        "/api/map_data?dashboard=as&bucket=paid_unconfirmed", "/api/map_data?dashboard=as&avail_days=weekend",
        "/api/map_data?dashboard=as&avail_time=am", "/api/map_data?dashboard=as&mine=1",
        "/api/map_data?dashboard=measurement&limit=5", "/api/map_data?dashboard=measurement&date={measured}",
        "/api/map_data?dashboard=measurement&date={measured}&manager={manager}",
        "/api/map_data?dashboard=measurement&q={name}", "/api/map_data?dashboard=shipment&date={built}",
        "/api/map_data?dashboard=shipment&date={built}&mine=1", "/api/map_data?dashboard=as&search={address}",
        "/map_view?dashboard=measurement&date={measured}", "/map_view?dashboard=shipment&date={built}", most=60))
