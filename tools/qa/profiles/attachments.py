"""첨부 구역에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.area_profiles import ApiRun, AreaProfile, BehaveRun

LOCAL = ("FOMS_QA_LOCAL_FILES=1",)  # 서버가 파일을 바로 내주는 저장소

PROFILE = AreaProfile(
    page="/api/orders/1/attachments",
    root="body",
    new_mark=None,  # 제 화면이 없어 답과, 주문 화면에서 올리고 지우는 일만 견준다
    fixture="files_share",
    tests="attachments.txt",
    api=(
        ApiRun("read", "attachments_read.txt"),
        ApiRun("read-pg", "attachments_read.txt", pg=True),
        ApiRun("write", "attachments_write.txt"),
        ApiRun("write-pg", "attachments_write.txt", pg=True),
        ApiRun("people", "attachments_people.txt"),
        ApiRun("local", "attachments_local.txt", env=LOCAL)),
    behave=(BehaveRun("all", "attachments"),))
