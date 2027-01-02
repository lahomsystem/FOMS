"""운영 점검 구역에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 운영 점검의 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.area_profiles import FIRST, NEW_YEAR, ApiRun, AreaProfile, BehaveRun, Get, ScreenRun

PAGE = "/admin/backup-status"
NO_BACKUP, LATE_BACKUP = ("FOMS_FIXTURE_BACKUP=none",), ("FOMS_FIXTURE_BACKUP=late",)


def stage_addresses(_get: Get) -> list[str]:
    """읽기만 하는 주소. 승인 요청은 스테이징에 없을 수 있어 묻지 않는다."""
    return [PAGE, "/api/foms/ops/drift-audit", "/api/foms/ops/worker-heartbeats",
            *(f"/api/foms/rum/report?days={days}" for days in (1, 7, 35))]


PROFILE = AreaProfile(
    page=PAGE,
    root="#main-content",
    fixture="operations",
    tests="operations.txt",
    new_mark=None,  # 백업 상황판은 새 화면이 옛 화면과 글자까지 같다
    api=(
        ApiRun("read-now", "operations_read.txt"),
        ApiRun("read-none", "operations_read.txt", NEW_YEAR, env=NO_BACKUP),
        ApiRun("read-late", "operations_read.txt", env=LATE_BACKUP),
        ApiRun("read-pg", "operations_read.txt", NEW_YEAR, pg=True),
        ApiRun("write", "operations_write.txt"),
        ApiRun("write-pg", "operations_write.txt", pg=True)),
    screens=(
        ScreenRun("main", "operations_screens.txt"),
        ScreenRun("backup-none", "operations_screens_backup.txt", env=NO_BACKUP),
        ScreenRun("backup-late", "operations_screens_backup.txt", env=LATE_BACKUP)),
    behave=(BehaveRun("all", "operations"),),
    shots=(FIRST,),
    phone_shots=(FIRST,),
    # 마지막 신호 뒤로 흐른 초와 점검에 걸린 시간이라 열 때마다 다르다. 무엇이 실패했는지 글로 적힌 `detail` 은 그대로 견준다.
    without_text=(r'\s*"(?:age_seconds|elapsed_ms|detail)": [\d.]+,?',),
    stage_addresses=stage_addresses)
