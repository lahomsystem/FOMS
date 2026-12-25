"""회사 지식 구역에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 지식의 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

import json
import urllib.parse

from tools.qa.area_profiles import FIRST, NEW_YEAR, ApiRun, AreaProfile, BehaveRun, Get, ScreenRun, Shot
from tools.qa.page_steps import click, narrow

PAGE = "/brain"
API = "/api/brain"
TABS = ("inbox", "search", "ask", "onto", "agents", "requests", "learned", "recheck", "releases", "map", "table")
LISTS = ("table", "releases", "type-map")
#: 스테이징에서 열어 볼 지식 카드의 수.
CARDS = 12
SEARCH_TAB, ASK_TAB, ONTO_TAB, AGENTS_TAB = (
    click(f"[data-ds-tab={name}]") for name in ("search", "ask", "onto", "agents"))


def stage_addresses(get: Get) -> list[str]:
    """탭마다, 지식 표에 있는 항목마다, 그 항목의 이름으로 찾기."""
    rows = json.loads(get(f"{API}/table")[1])["data"]["rows"][:CARDS]
    out = [PAGE, *(f"{PAGE}?tab={name}" for name in TABS), *(f"{API}/{name}" for name in LISTS)]
    for row in rows:
        out += [f"{PAGE}/items/{row['key']}", f"{API}/items/{row['key']}",
                f"{API}/search?q={urllib.parse.quote(str(row['name']))}"]
    return list(dict.fromkeys(out))


def _api_runs() -> tuple[ApiRun, ...]:
    """주소 목록 넷을 SQLite 와 PostgreSQL 에서 한 번씩, 읽기는 해가 바뀐 때와 휴대폰으로도 한 번."""
    names = ("read", "write", "ask", "people")
    lists = [(name, f"knowledge_{name}.txt") for name in names]
    return (*(ApiRun(name, urls) for name, urls in lists), *(ApiRun(f"{name}-pg", urls, pg=True) for name, urls in lists),
            ApiRun("read-year", "knowledge_read.txt", NEW_YEAR), ApiRun("read-phone", "knowledge_read.txt", phone=True))


PROFILE = AreaProfile(
    page=PAGE,
    root="[data-ds-shell]",
    fixture="knowledge",
    tests="knowledge.txt",
    new_mark="dist/knowledge-",  # 탭마다 파일이 따로라 앞머리로 알아본다
    unseen=("data-brain3d-fps", "data-ds-shell-ready", "data-modules", "data-scene-url"),
    api=_api_runs(),
    screens=(
        ScreenRun("new", "knowledge_screens_new.txt", ("pc", "tablet")),
        ScreenRun("hand", "knowledge_screens_phone.txt", ("phone",)),
        ScreenRun("shut", "knowledge_screens_shut.txt")),
    behave=tuple(BehaveRun(name, f"knowledge.{name}") for name in ("inbox", "finding", "asking", "seeing", "shut")),
    shots=(
        FIRST,
        Shot("search", "찾기", (SEARCH_TAB,)),
        Shot("ask", "물어보기", (ASK_TAB,)),
        Shot("onto", "온톨로지", (ONTO_TAB,)),
        Shot("agents", "AI 직원", (AGENTS_TAB,), optional=True)),
    presses=(SEARCH_TAB, ONTO_TAB, click("[data-onto-pane=props]"), click("[data-onto-pane=links]"), ASK_TAB, narrow(-240), narrow(240)),
    phone_presses=(click("[data-ds-phone-toggle]"),),
    stage_addresses=stage_addresses)
