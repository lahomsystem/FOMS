"""기록 보기 구역에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 이 구역의 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.area_profiles import DAY, FIRST, NEW_YEAR, ApiRun, AreaProfile, BehaveRun, ScreenRun, Shot
from tools.qa.page_steps import click, fill, go, pick

PAGE = "/security_logs"
FILES, CHANGES, REASONS = "/admin/file-access-logs", "/change-logs", "/admin/change-reasons"
SUMMARY = click(".audit-detail-toggle summary")
REVERT = click(".btn-outline-warning")
CANCEL = click("#revertModal .btn-secondary")
PRESSES = (
    SUMMARY, click('.pagination a[href*="page=2"]'), fill("#search", "자정"), go(FILES), pick("#action", 1),
    click('form.row button[type="submit"]'), go(CHANGES), click("#btn-refresh-events"), REVERT, CANCEL, go(REASONS),
    pick('[data-role="days"]', 0), pick('[data-role="days"]', 2))

PROFILE = AreaProfile(
    page=PAGE,
    root=".container.mt-4, .container-fluid.mt-4",
    fixture="records",
    tests="records.txt",
    api=(
        ApiRun("read", "records_read.txt", DAY),
        ApiRun("read-pg", "records_read.txt", DAY, pg=True),
        ApiRun("read-new-year", "records_read.txt", NEW_YEAR, pg=True),
        ApiRun("read-phone", "records_read.txt", NEW_YEAR, phone=True),
        ApiRun("write", "records_write.txt"),
        ApiRun("write-pg", "records_write.txt", pg=True)),
    screens=(ScreenRun("all", "records_screens.txt"),),
    behave=(
        BehaveRun("logs", "records", ("filters", "folds", "pages", "widths", "locked")),
        BehaveRun("changes", "records", ("my_changes", "revert", "revert_troubles", "list_troubles", "reasons", "reason_troubles", "leave")),
        BehaveRun("new-year", "records", ("filters", "my_changes", "reasons"), NEW_YEAR)),
    shots=(
        FIRST,
        Shot("fold", "펼친 부가정보", (SUMMARY,)),
        Shot("files", "파일 열람 기록", (go(FILES),)),
        Shot("changes", "변경 로그", (go(CHANGES),)),
        Shot("revert", "되돌리기 창", (REVERT,), optional=True),
        Shot("reasons", "변경 사유 집계", (go(REASONS),))),
    phone_shots=(
        FIRST,
        Shot("files", "파일 열람 기록", (go(FILES),)),
        Shot("changes", "변경 로그", (go(CHANGES),)),
        Shot("reasons", "변경 사유 집계", (go(REASONS),))),
    presses=PRESSES,
    phone_presses=PRESSES)
