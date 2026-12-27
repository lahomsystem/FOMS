"""견적 계산기 구역에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 옛 계산기를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.area_profiles import FIRST, ApiRun, AreaProfile, BehaveRun, ScreenRun, Shot
from tools.qa.page_steps import click, go

#: '선택된 제품 정보' 상자. 열고 5초 뒤에 저절로 지워져서, 오래 재는 화면 견주기에서는 뺀다. 상자의 글과 모양은 behave 의 '처음' 이 본다.
FADING = (".alert:not([data-foms-no-autodismiss])",)
#: 옛 화면에만 있고 늘 숨어 있는 '더 보기'와 '접기' 자리.
NEVER_SHOWN = ("#savedEstimatesMoreWrap", "#savedEstimatesCollapseBar")
SAVED_TWO = Shot("six", "견적 여섯 개", (go("/wdcalculator?estimate_id=2"),))
OPTIONS = Shot("options", "옵션 더하기 창", (click("#addOptionBtn, [data-add=opt]"),))

PROFILE = AreaProfile(
    page="/wdcalculator",
    root=".wdcalculator-container, .wd-mhead, .wd-master, .wd-msheet, .wd-fab, .wdc2-sheetpicker",
    windows=".modal.show, .wd-cat-panel.is-open, .wd-madd-panel.is-open, .wd-name-modal, .wd-selsheet:not([hidden])",
    fixture="estimate",
    tests="estimate.txt",
    api=(
        ApiRun("read", "estimate_read.txt"),
        ApiRun("read-pg", "estimate_read.txt", pg=True),
        ApiRun("write", "estimate_write.txt"),
        ApiRun("write-pg", "estimate_write.txt", pg=True)),
    screens=(ScreenRun("all", "estimate_screens.txt", without=(*FADING, *NEVER_SHOWN)),),
    behave=(
        BehaveRun("make", "estimate", ("new_estimate", "six_estimates", "by_hand")),
        BehaveRun("saved", "estimate", ("find_and_fix", "freelancer_list")),
        BehaveRun("link", "estimate", ("link_orders", "leaving")),
        BehaveRun("address", "estimate", ("by_address",)),
        BehaveRun("embedded", "estimate", ("embedded",)),
        BehaveRun("tablet", "estimate_touch", ("tablet_estimate", "tablet_by_hand")),
        BehaveRun("phone", "estimate_touch", ("phone_estimate", "phone_find"))),
    shots=(FIRST, SAVED_TWO, OPTIONS),
    phone_shots=(
        FIRST,
        SAVED_TWO,
        Shot("editor", "견적 고치는 칸", (click("[data-wd-new]"),)),
        Shot("saved", "저장된 견적", (go("/wdcalculator"), click("[data-wd-saved]")))),
    presses=(click("#addOptionBtn, [data-add=opt]"), click(".wd-madd-panel__close")),
    phone_presses=(click("[data-wd-saved]"), click("[data-wd-close]")))
