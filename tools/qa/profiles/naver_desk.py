"""네이버 작업대의 읽기 화면에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 옛 네이버 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.area_profiles import NEW_YEAR, ApiRun, AreaProfile

#: 네이버 기능 스위치를 모두 끈 판.
OFF = tuple(f"FOMS_NAVER_{name}_ENABLED=0" for name in (
    "PARTIAL_CLAIM", "BULK_DISPATCH", "RETURN_REJECT", "CANCEL_APPROVE", "RETURN_APPROVE"))

PROFILE = AreaProfile(
    page="/admin/naver-ingest/triage",
    root=".nwb",
    fixture="naver_ingest",
    tests="naver_desk.txt",
    api=(
        ApiRun("read", "naver_desk_read.txt"),
        ApiRun("read-pg", "naver_desk_read.txt", pg=True),
        ApiRun("read-phone", "naver_desk_read.txt", phone=True),
        ApiRun("read-new-year", "naver_desk_read.txt", NEW_YEAR),
        ApiRun("off", "naver_desk_off.txt", env=OFF)))
