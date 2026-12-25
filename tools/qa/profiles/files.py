"""파일 보기 구역에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.area_profiles import ApiRun, AreaProfile

LOCAL = ("FOMS_QA_LOCAL_FILES=1",)  # 서버가 파일을 바로 내주는 저장소

PROFILE = AreaProfile(
    page="/api/files/view/orders/1/drawing/d1.png",
    root="body",
    new_mark=None,  # 화면이 없어 답만 견준다
    fixture="files_share",
    tests="files.txt",
    api=(
        ApiRun("read", "files_read.txt"),
        ApiRun("read-pg", "files_read.txt", pg=True),
        ApiRun("write", "files_write.txt"),
        ApiRun("write-pg", "files_write.txt", pg=True),
        ApiRun("people", "files_people.txt"),
        ApiRun("local", "files_local.txt", env=LOCAL)))
