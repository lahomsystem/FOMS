"""기사 쉬는 날 구역에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 쉬는 날의 옛 코드를 지울 때 함께 지운다.

신청 창은 시공팀 휴대폰의 시공 화면에, 처리 창은 관리자의 일정판과 출고 설정에 뜬다. 창은 스크립트가 만든다.
서버만 새것인 동안에는 HTML 에 새 표시가 없어 `side_by_side.py` 와 `switch_moment.py` 를 쓸 수 없다.
"""
from __future__ import annotations

from tools.qa.area_profiles import FIRST, ApiRun, AreaProfile, BehaveRun, ScreenRun, Shot
from tools.qa.page_steps import click

#: 처리할 신청을 여는 단추는 PC 와 휴대폰이 다르고, 태블릿 일정판에는 없다.
OPEN, PHONE_OPEN = click("[data-fdo-admin-open]"), click("[data-fdo-admin-bar]")
CLOSE, PHONE_CLOSE = click("[data-fdo-pop-close]"), click("[data-fdo-admin-back]")

PROFILE = AreaProfile(
    page="/erp/shipment",
    root="[data-fdo-admin-open], [data-fdo-admin-bar], [data-fdo-admin-settings], [data-foms-dayoff-open]",
    windows="[data-fdo-pop], [data-fdo-layer], .modal.show, dialog[open]",
    fixture="shipment",
    tests="dayoff.txt",
    new_mark="dist/dayoff-",  # 묶음이 둘이다(관리자 dayoff-admin.js, 시공팀 dayoff-worker.js)
    away="/erp/construction/dashboard",
    api=(
        ApiRun("all", "dayoff_api.txt"),
        ApiRun("all-pg", "dayoff_api.txt", pg=True),
        ApiRun("all-phone", "dayoff_api.txt", phone=True)),
    screens=(
        ScreenRun("main", "dayoff_screens.txt"),
        ScreenRun("desk", "dayoff_screens_pc.txt", ("pc",)),
        ScreenRun("hand", "dayoff_screens_phone.txt", ("phone",))),
    behave=(BehaveRun("all", "dayoff"),),
    shots=(FIRST, Shot("list", "처리할 신청", (OPEN,), optional=True)),
    phone_shots=(FIRST, Shot("list", "처리할 신청", (PHONE_OPEN,), optional=True)),
    presses=(OPEN, CLOSE),
    phone_presses=(PHONE_OPEN, PHONE_CLOSE))
