"""AI 도면팀원 구역(노트 화면 · 답하기 · 학습 요약)에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 옛 코드를 지울 때 함께 지운다.

노트 화면만 제 스크립트를 싣는다. 답하기와 학습 요약은 화면이 없어, 새 코드가 돌았는지는 `--must-run` 이 본다.
"""
from __future__ import annotations

from tools.qa.area_profiles import FIRST, ApiRun, AreaProfile, ScreenRun, Shot
from tools.qa.page_steps import click

#: 답하지 않은 질문 둘이 든 마지막 노트(`tools/qa/fixtures/drawing_learning.py`).
LAST_NOTE = '[data-note="2026-W51"]'
CHOOSE_LEFT = click(f'{LAST_NOTE}[data-q="q1"] [data-choice="a"]')
CHOOSE_BOTH = click(f'{LAST_NOTE}[data-q="q2"] [data-choice="both"]')

PROFILE = AreaProfile(
    page="/erp/drawing-workbench/agent-note",
    root=".dan-page",
    new_mark="dist/drawing-agent-note.js",
    fixture="drawing",
    tests="drawing_agent.txt",
    api=(
        ApiRun("all", "drawing_agent_api.txt"),
        ApiRun("all-pg", "drawing_agent_api.txt", pg=True),
        ApiRun("closed", "drawing_agent_closed.txt", env=("FOMS_DRAWING_AGENT_TOKEN_SHA256=",))),
    screens=(ScreenRun("note", "drawing_agent_screens.txt"),),
    shots=(FIRST, Shot("answered", "질문 하나에 답함", (CHOOSE_LEFT,))),
    phone_shots=(FIRST, Shot("answered", "질문 하나에 답함", (CHOOSE_LEFT,))),
    presses=(CHOOSE_LEFT, CHOOSE_BOTH),
    phone_presses=(CHOOSE_LEFT, CHOOSE_BOTH),
    # 누르면 곧바로 진짜 답으로 저장된다. 스테이징에서는 열어 보기만 한다.
    stage_steps=lambda get, size: [],
    stage_addresses=lambda _get: ["/erp/drawing-workbench/agent-note", "/api/drawing-agent/digest"])
