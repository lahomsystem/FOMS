"""협력사 화면 구역에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.area_profiles import NEW_YEAR, ApiRun, AreaProfile, ScreenRun

PROFILE = AreaProfile(
    page="/partner",
    root=".partner-main",
    new_mark="dist/partner-portal",  # 화면마다 묶음을 나눠도(partner-portal-home.js 따위) 머리는 같다
    fixture="partner_work",
    tests="partner_portal.txt",
    api=(
        ApiRun("read", "partner_portal_read.txt"),
        ApiRun("read-pg", "partner_portal_read.txt", NEW_YEAR, pg=True),
        ApiRun("write", "partner_portal_write.txt"),
        ApiRun("write-pg", "partner_portal_write.txt", NEW_YEAR, pg=True)),
    screens=(
        ScreenRun("main", "partner_portal_screens.txt"),
        ScreenRun("calendar", "partner_portal_screens_phone.txt", sizes=("phone",))))
