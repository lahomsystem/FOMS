"""네이버 수집에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 옛 네이버 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.area_profiles import ApiRun, AreaProfile

PROFILE = AreaProfile(
    page="/admin/naver-ingest/triage",
    root=".nwb",
    fixture="naver_ingest",
    tests="naver.txt",
    api=(
        ApiRun("read", "naver_read.txt"),
        ApiRun("read-pg", "naver_read.txt", pg=True),
        ApiRun("write", "naver_write.txt"),
        ApiRun("write-pg", "naver_write.txt", pg=True)))
