"""네이버 작업대에서 누르는 일에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 옛 네이버 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.area_profiles import ApiRun, AreaProfile

#: 네이버 기능 스위치를 모두 끈 판.
OFF = tuple(f"FOMS_NAVER_{name}_ENABLED=0" for name in (
    "PARTIAL_CLAIM", "BULK_DISPATCH", "RETURN_REJECT", "CANCEL_APPROVE", "RETURN_APPROVE"))

PROFILE = AreaProfile(
    page="/admin/naver-ingest/triage",
    root=".nwb",
    fixture="naver_ingest",
    tests="naver_act.txt",
    api=(
        ApiRun("write", "naver_act_write.txt"),
        ApiRun("write-pg", "naver_act_write.txt", pg=True),
        ApiRun("assignee-pg", "naver_act_pg.txt", pg=True),
        ApiRun("off", "naver_act_off.txt", env=OFF)))
