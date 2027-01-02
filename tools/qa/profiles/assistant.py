"""상담 AI 구역에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 상담 AI 의 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.area_profiles import FIRST, ApiRun, AreaProfile, BehaveRun, ScreenRun, Shot
from tools.qa.page_steps import click, go

SWITCH, BRAIN, RECORDS = click("#cs-tab-switch-btn"), click("#cs-tab-brain-btn"), click("#cs-tab-records-btn")

PROFILE = AreaProfile(
    page="/admin/cs-agent",
    root="[data-cs-agent-panel], main.cs-send",
    fixture="assistant",
    tests="assistant.txt",
    new_mark="dist/assistant-panel.js",
    api=(
        ApiRun("read", "assistant_read.txt"),
        ApiRun("read-pg", "assistant_read.txt", pg=True),
        ApiRun("write", "assistant_write.txt"),
        ApiRun("write-pg", "assistant_write.txt", pg=True)),
    screens=(ScreenRun("all", "assistant_screens.txt"),),
    behave=(
        BehaveRun("panel", "assistant", ("panel_*",)),
        BehaveRun("send", "assistant", ("send_*", "every_state", "edit_*", "discard_it"))),
    shots=(
        FIRST,
        Shot("brain", "AI 설정", (BRAIN,)),
        Shot("records", "기록", (RECORDS,)),
        Shot("send", "보내기 화면", (go("/cs-agent/turns/11/send?c=uc-11"),)),
        Shot("edit", "수정하기 화면", (go("/cs-agent/turns/11/edit?c=uc-11"),)),
        Shot("detail", "자세한 이유 칸", (click("[data-cs-detail] summary"),)),
        Shot("sent", "이미 보낸 차례", (go("/cs-agent/turns/4/send?c=uc-4"),))),
    phone_shots=(
        FIRST,
        Shot("brain", "AI 설정", (BRAIN,)),
        Shot("send", "보내기 화면", (go("/cs-agent/turns/11/send?c=uc-11"),)),
        Shot("edit", "수정하기 화면", (go("/cs-agent/turns/11/edit?c=uc-11"),))),
    presses=(BRAIN, RECORDS, click("[data-cs-reload]"), SWITCH),
    phone_presses=(BRAIN, RECORDS, SWITCH),
    # 상담 차례의 화면(`/cs-agent/turns/<번호>/…`)은 번호를 알려 주는 목록이 없어 넣지 못한다.
    stage_addresses=lambda _get: [
        "/admin/cs-agent", *(f"/api/admin/cs-agent/{name}" for name in ("state", "missing-products", "fix-proposals")),
        *(f"/channel/wam/cs-draft{name}" for name in ("", "/", "/app.js", "/app-handoff.js", "/app-graft.js", "/app.css")),
        "/api/cs-agent/pc-switch"])
