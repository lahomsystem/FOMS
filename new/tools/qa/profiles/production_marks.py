"""부품 표시 구역에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 부품 표시의 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.area_profiles import NEW_YEAR, ApiRun, AreaProfile, Get
from tools.qa.page_steps import click, go

PAGE = "/erp/production/home"
#: 이 스위치는 서버만 바꾼다. 화면은 옛것과 글자까지 같으므로 저장하지 않는 단추만 눌러 본다.
PRESSES = (go(f"{PAGE}?tab=parts"), click("[data-pp-open]"), click("[data-pp-v-close]"), go(f"{PAGE}?tab=crew"))


def stage_addresses(_get: Get) -> list[str]:
    """주문 번호가 드는 주소는 스테이징의 자료를 몰라 빼고 화면만 연다."""
    return [PAGE]


PROFILE = AreaProfile(
    page=PAGE,
    root="[data-foms-prod-home]",
    windows=".modal.show, dialog[open]",
    fixture="production_floor",
    tests="production_marks.txt",
    away="/erp/dashboard",
    new_mark=None,
    presses=PRESSES,
    phone_presses=PRESSES,
    api=(
        ApiRun("read", "production_marks_read.txt"),
        ApiRun("read-new-year", "production_marks_read.txt", NEW_YEAR),
        ApiRun("read-pg", "production_marks_read.txt", pg=True),
        ApiRun("read-phone", "production_marks_read.txt", phone=True),
        ApiRun("write", "production_marks_write.txt"),
        ApiRun("write-pg", "production_marks_write.txt", pg=True)),
    stage_addresses=stage_addresses)
