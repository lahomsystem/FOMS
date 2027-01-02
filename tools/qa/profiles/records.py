"""기록 보기 구역에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 이 구역의 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

import re

from tools.qa.area_profiles import DAY, FIRST, NEW_YEAR, ApiRun, AreaProfile, BehaveRun, Get, ScreenRun, Shot
from tools.qa.page_steps import click, fill, go, pick
from tools.qa.real_orders import Row, plan, turn

PAGE = "/security_logs"
FILES, CHANGES = "/admin/file-access-logs", "/change-logs"
SUMMARY = click(".audit-detail-toggle summary")
REVERT = click(".btn-outline-warning")
CANCEL = click("#revertModal .btn-secondary")
PRESSES = (
    SUMMARY, click('.pagination a[href*="page=2"]'), fill("#search", "자정"), go(FILES), pick("#action", 1),
    click('form.row button[type="submit"]'), go(CHANGES), click("#btn-refresh-events"), REVERT, CANCEL)


def _choices(get: Get) -> list[Row]:
    """기록 화면에서 고를 수 있는 사람과 행위."""
    boxes = {name: re.search(rf'<select[^>]*name="{name}".*?</select>', get("/security_logs")[1], re.DOTALL) for name in ("user_id", "action")}
    return [{name: value} for name, box in boxes.items() if box for value in turn(re.findall(r'<option value="([^"]+)"', box[0]), 8)]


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
        BehaveRun("changes", "records", ("my_changes", "revert", "revert_troubles", "list_troubles", "leave")),
        BehaveRun("new-year", "records", ("filters", "my_changes"), NEW_YEAR)),
    shots=(
        FIRST,
        Shot("fold", "펼친 부가정보", (SUMMARY,)),
        Shot("files", "파일 열람 기록", (go(FILES),)),
        Shot("changes", "변경 로그", (go(CHANGES),)),
        Shot("revert", "되돌리기 창", (REVERT,), optional=True)),
    phone_shots=(
        FIRST,
        Shot("files", "파일 열람 기록", (go(FILES),)),
        Shot("changes", "변경 로그", (go(CHANGES),))),
    presses=PRESSES,
    phone_presses=PRESSES,
    stage_addresses=plan(
        "/security_logs?include_denied=1", "/security_logs?target_id=0",
        "/security_logs?changed_field=schedule.measurement.date&changed_value={today}", "/security_logs?changed_value=안방",
        "/security_logs?date_from={today}", "/security_logs?date_to={yesterday}",
        "/security_logs?date_from={yesterday}&date_to={yesterday}&include_denied=1", "/security_logs?page=2&include_denied=1",
        "/security_logs?page=2&action=LOGIN_OK",
        "/security_logs?page=2&target_type=user&date_from={month_ago}&date_to={today}&search=로그인",
        "/security_logs?user_id={user_id}&include_denied=1", "/security_logs?action=LOGIN_OK&user_id={user_id}",
        "/security_logs?date_from={yesterday}&include_denied=1&action={action}", "/admin/file-access-logs?include_legacy=1",
        "/admin/file-access-logs?action=FILE_VIEW", "/admin/file-access-logs?action=FILE_VIEW&include_legacy=1",
        "/admin/file-access-logs?storage_key=attachments", "/admin/file-access-logs?date_from={yesterday}",
        "/admin/file-access-logs?date_to={yesterday}", "/admin/file-access-logs?page=2&include_legacy=1",
        "/admin/file-access-logs?page=2&storage_key=attachments&date_from={month_ago}&date_to={today}",
        "/admin/file-access-logs?action=FILE_VIEW&user_id={user_id}",
        "/security_logs", "/admin/file-access-logs", "/change-logs", "/api/me/change-events?limit=200",
        "/security_logs?page=2", "/security_logs?include_denied=1&include_legacy=1", "/security_logs?target_type=order",
        "/security_logs?date_from={week_ago}&date_to={today}", "/security_logs?changed_field=customer_name",
        "/admin/file-access-logs?page=2", "/admin/file-access-logs?date_from={month_ago}&date_to={today}",
        "/admin/file-access-logs?search=drawing", "/change-logs?page=2", "/security_logs?action={action}",
        "/security_logs?user_id={user_id}", "/admin/file-access-logs?user_id={user_id}", "/security_logs?order_id={order}",
        "/security_logs?target_type=order&target_id={order}", "/security_logs?search={name}",
        "/admin/file-access-logs?order_id={order}", more=_choices, most=60))
