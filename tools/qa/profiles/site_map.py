"""지도 구역에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 지도의 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.area_profiles import ApiRun, AreaProfile, BehaveRun, ScreenRun

PROFILE = AreaProfile(
    page="/map_view",
    new_mark="dist/site-map.js",
    root="body",
    fixture="site_map",
    tests="site_map.txt",
    away="/erp/dashboard",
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
        BehaveRun("save", "site_map", ("managers", "addresses", "refused"))))
