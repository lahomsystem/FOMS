"""공유 링크 구역에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.area_profiles import FIRST, ApiRun, AreaProfile, ScreenRun, Shot
from tools.qa.page_steps import click, go, narrow

LOCAL = ("FOMS_QA_LOCAL_FILES=1",)  # 서버가 파일을 바로 내주는 저장소

SHOTS = (
    FIRST,
    Shot("estimate", "계약서", (go("/s/qa-estimate-1"),)),
    Shot("estimate-2", "다른 주문의 계약서", (go("/s/qa-estimate-2"),)),
    Shot("drawing", "도면", (go("/s/qa-drawing-1"),)),
    Shot("photo", "도면 큰 사진", (click(".foms-share-view img"),), optional=True),
    Shot("snapshot", "직원이 보는 고객이 본 화면", (go("/api/share/history/1/page"),), optional=True))
PRESSES = (click("[data-share-print]"), narrow(-240), narrow(240))
#: 직원이 주문 화면에서 링크 창을 여는 길.
ORDER = go("/edit/1?open=erp-order")
PC_OPEN = (ORDER, click("#erp-alimtalk-menu .dropdown-toggle"), click("#erp-share-open-btn"))
PHONE_OPEN = (ORDER, click("[data-erp-action-fold-toggle]"), click("#erp-alimtalk-picker-btn"), click("#erp-share-open-btn-sheet"))
MAKE = (Shot("kind", "보낼 것 고르기", (click('label[for="erp-share-kind-estimate"]'),)),
        Shot("made", "만든 링크", (click("#erp-share-create-btn"),)),
        Shot("seen", "고객이 본 기록", (click("[data-share-history]"),)))

PROFILE = AreaProfile(
    page="/s/qa-bundle-1",
    root="body",
    new_mark=None,
    fixture="files_share",
    tests="share.txt",
    api=(
        ApiRun("read", "share_read.txt"),
        ApiRun("read-pg", "share_read.txt", pg=True),
        ApiRun("write", "share_write.txt"),
        ApiRun("write-pg", "share_write.txt", pg=True),
        ApiRun("local", "share_local.txt", env=LOCAL)),
    screens=(ScreenRun("all", "share_screens.txt"),),
    shots=(*SHOTS, Shot("send", "링크 창", PC_OPEN), *MAKE),
    phone_shots=(*SHOTS, Shot("send", "링크 창", PHONE_OPEN), *MAKE),
    presses=(*PRESSES, *PC_OPEN),
    phone_presses=(*PRESSES, *PHONE_OPEN))
