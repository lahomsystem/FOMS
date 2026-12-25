"""새 템플릿으로 그린 회사 지식 화면이 옛 화면과 같은지 본다. 스크립트와 스타일을 싣는 줄만 다를 수 있다."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from tools.qa import compare_server
from tools.qa.before_after import Client, Visit, read_list
from tools.qa.fixtures import running
from tools.qa.fixtures.knowledge import ONLY_SCREENS
from tools.qa.profiles.knowledge import PROFILE

URLS = Path(__file__).resolve().parents[2] / "tools" / "qa" / "urls"
CLOCK = {compare_server.CLOCK_ENV: "2026-12-16T14:00:00+09:00"}
#: 저마다 다른 주소를 싣는 줄. 새 화면은 여러 파일을 한 묶음으로 싣는다.
LOADS = re.compile(r'<link rel="stylesheet" href="/static/(?:css/contexts/brain|dist/knowledge)[^>]*>'
                   r'|<script src="/static/(?:js/brain|dist/knowledge)[^>]*></script>')
#: 요청마다 바뀌는 글자.
ONCE = re.compile(r'(<meta name="csrf-token" content=")[^"]*|(name="csrf_token" value=")[^"]*')
PLACES = re.compile(r"data-(?:modules|scene-url)=\"[^\"]*\"")


def _visits() -> list[Visit]:
    """화면 목록의 주소를 사람마다 한 번씩. 누르는 순서(`>>`)는 뗀다."""
    lines = [line.split(" >>")[0].split(" =>")[0].strip() for run in PROFILE.screens for line in read_list(str(URLS / run.urls))]
    return [Visit.parse(line) for line in dict.fromkeys(lines)]


def _pages(area: str, extra: dict[str, str]) -> dict[str, tuple[int, str]]:
    seen, clients = {}, {}
    with running("knowledge", env={**CLOCK, "FOMS_NEW_AREAS": area, **extra}) as server:
        for visit in _visits():
            who = visit.who or "admin"
            if who not in clients:
                clients[who] = Client(server.base_url, "Mozilla/5.0")
                assert clients[who].login(*server.login_for(who)), who
            status, _, body = clients[who].send(visit)
            body = body.decode() if isinstance(body, bytes) else body
            body = PLACES.sub("", ONCE.sub("", LOADS.sub("", body)))
            seen[f"{who} {visit.path}"] = (status, re.sub(r"\s+(?=<)|(?<=>)\s+", "", body))
    return seen


@pytest.fixture(scope="module", params=[{}, {ONLY_SCREENS: "1"}], ids=["모두 켬", "새 화면만 켬"])
def pages(request: pytest.FixtureRequest) -> tuple[dict[str, tuple[int, str]], dict[str, tuple[int, str]]]:
    return _pages("", request.param), _pages("knowledge", request.param)


def test_every_screen_draws_the_same_page(pages) -> None:
    old, new = pages
    assert len(old) > 30 and list(old) == list(new)
    assert [name for name in old if old[name] != new[name]] == []


def test_the_new_screens_load_only_their_own_bundles() -> None:
    root = Path(__file__).resolve().parents[2] / "templates" / "knowledge"
    wrong = [f"{path.name}: {line.strip()}" for path in root.rglob("*.html") for line in path.read_text(encoding="utf-8").splitlines()
             if re.search(r"(?:js/brain|css/contexts/brain|brain/ds)/", line)]
    assert wrong == []
