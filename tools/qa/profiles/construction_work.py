"""시공 시작 · 완료 · 시공 불가 · 취소에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 이 구역의 옛 코드를 지울 때 함께 지운다.

이 구역에는 제 화면이 없다. 누르는 장면은 시공 화면에서 한다.
"""
from __future__ import annotations

from tools.qa.area_profiles import NEW_YEAR, ApiRun, AreaProfile, BehaveRun
from tools.qa.page_steps import click

READ, WRITE = "construction_work_read.txt", "construction_work_write.txt"
SCRIPT = "construction_work"

PROFILE = AreaProfile(
    page="/erp/construction/dashboard",
    root=".erp-construction-dashboard",
    windows=".foms-cgate-sheet, .modal.show, dialog[open]",
    fixture="construction",
    tests="construction_work.txt",
    new_mark=None,
    away="/erp/completion",
    api=(
        ApiRun("read", READ, NEW_YEAR),
        ApiRun("read-pg", READ, NEW_YEAR, pg=True),
        ApiRun("write", WRITE),
        ApiRun("write-pg", WRITE, pg=True)),
    behave=(
        BehaveRun("pc", SCRIPT, ("pc_*", "tablet_*")),
        BehaveRun("gate", SCRIPT, ("phone_start", "phone_gate*", "phone_items")),
        BehaveRun("after", SCRIPT, ("phone_fail", "phone_undo", "phone_as_*"))),
    presses=(click('[data-bs-toggle="collapse"]'),),
    phone_presses=(click(".fld-card__name"),))
