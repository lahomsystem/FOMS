"""실측 현황에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.area_profiles import NEW_YEAR, ApiRun, AreaProfile, BehaveRun, ScreenRun

PROFILE = AreaProfile(
    page="/erp/measurement",
    root=".erp-measurement-dashboard",
    fixture="measure",
    tests="measure.txt",
    api=(
        ApiRun("read", "measure_read.txt"),
        ApiRun("read-new-year", "measure_read.txt", NEW_YEAR),
        ApiRun("read-pg", "measure_read.txt", NEW_YEAR, pg=True),
        ApiRun("read-phone", "measure_read.txt", phone=True),
        ApiRun("write", "measure_write.txt"),
        ApiRun("write-pg", "measure_write.txt", pg=True)),
    screens=(ScreenRun("main", "measure_screens.txt", without=("#foms-chain-measurement-entry",)),),
    behave=(
        BehaveRun("look", "measure", ("rows", "search", "undated", "glance", "sheet", "tablet_list", "leave_and_return")),
        BehaveRun("save", "measure", ("managers", "visits", "deliveries"))))
