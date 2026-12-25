"""네이버 수집에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 옛 네이버 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.area_profiles import FIRST, ApiRun, AreaProfile, BehaveRun, ScreenRun, Shot
from tools.qa.page_steps import click, fill, go, narrow

#: 다른 탭으로 넘어갈 때 잠깐 도는 표시. 찍는 때에 따라 남아 있기도 해서 견주지 않는다.
SPINNER = (".spinner-border.spinner-border-sm.text-primary",)
FIND = "#wb-find"
HISTORY = go("/admin/naver-ingest/triage?tab=all")
CLOSE = click(".modal.show [data-bs-dismiss=modal]")
#: 휴대폰은 줄 어디를 눌러도 원본이 열린다.
LINE = click(".wb-hist tbody tr[data-find]")

PROFILE = AreaProfile(
    page="/admin/naver-ingest/triage",
    root=".naver-workbench",
    fixture="naver_ingest",
    tests="naver.txt",
    new_mark="dist/naver.js",
    api=(
        ApiRun("read", "naver_read.txt"),
        ApiRun("read-pg", "naver_read.txt", pg=True),
        ApiRun("write", "naver_write.txt"),
        ApiRun("write-pg", "naver_write.txt", pg=True)),
    screens=(
        ScreenRun("desk", "naver_screens_pc.txt", ("pc", "tablet"), without=SPINNER),
        ScreenRun("phone", "naver_screens_phone.txt", ("phone",), without=SPINNER)),
    behave=(
        BehaveRun("history", "naver", ("old_address", "filters", "find", "details")),
        BehaveRun("manage", "naver", ("expiry", "collect", "backfill")),
        BehaveRun("phone", "naver", ("phone_history", "phone_manage"))),
    shots=(
        FIRST,
        Shot("history", "이력", (HISTORY,)),
        Shot("detail", "원본 보기 창", (click(".wb-hist-detail"),)),
        Shot("filtered", "하나만 거름", (CLOSE, click(".wb-chip", 1))),
        Shot("expiry", "만료일 칸을 폄", (click("#wb-expiry-edit"),), optional=True),
        Shot("ask", "받아오기 전 물음", (click("#wb-run-now"),), optional=True)),
    phone_shots=(
        FIRST,
        Shot("history", "이력", (HISTORY,)),
        Shot("filters", "거르는 시트", (click("#wb-hsheet-open"),)),
        Shot("detail", "원본 보기 창", (click("#wb-hsheet-close"), LINE)),
        Shot("manage", "수집 관리 시트", (CLOSE, click("#wb-asheet-open")), optional=True)),
    presses=(
        HISTORY, click(".wb-hist-detail"), CLOSE, click(".wb-hist-detail", 2), CLOSE, click(".wb-chip", 1), click(".wb-chip", 2), click(".wb-chip"),
        fill(FIND, "시험"), fill(FIND, ""), click("#wb-expiry-edit"), click("#wb-expiry-edit"), click("#wb-run-now"),
        click("#wb-ask-cancel"), narrow(-240), narrow(240)),
    phone_presses=(
        HISTORY, click("#wb-hsheet-open"), click("#wb-hsheet-close"), LINE, CLOSE, click("#wb-asheet-open"), click("#wb-asheet-close"),
        fill(FIND, "시험")))
