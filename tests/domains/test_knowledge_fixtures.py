"""회사 지식 준비물이 견주기에 쓸 만한지 본다.

가짜 AI 와 가짜 임베딩이 옛 모듈과 새 모듈에 함께 끼워지는지, 가짜를 빼면 막힌 바깥 요청이 남는지, 주소마다 장면이 있는지,
심은 자료의 상태와 번호가 주소 목록에 적은 것과 같은지 본다.
"""
from __future__ import annotations

import importlib
import json
import re
import sqlite3
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path

import pytest

from tools.qa import compare_server
from tools.qa.before_after import Answer, Client, Visit, read_list
from tools.qa.fixtures import FixtureServer, knowledge_fakes, running
from tools.qa.profiles.knowledge import PROFILE, stage_addresses

URLS = Path(__file__).resolve().parents[2] / "tools" / "qa" / "urls"
CLOCK = {compare_server.CLOCK_ENV: "2026-12-16T14:00:00+09:00"}
QUESTION = "여닫이 문짝은 앞 공간이 얼마나 필요해?"
ASK = "/api/brain/chat/ask"


def _client(server: FixtureServer, who: str = "admin") -> Client:
    client = Client(server.base_url, "Mozilla/5.0")
    assert client.login(*server.login_for(who)), who
    return client


def _ask(client: Client, question: str = QUESTION) -> Answer:
    return client.send(Visit("", ASK, "POST", json_body=json.dumps({"question": question}, ensure_ascii=False)))


def _rows(server: FixtureServer, sql: str) -> list[tuple]:
    with closing(sqlite3.connect(server.db_path)) as db:
        return db.execute(sql).fetchall()


@pytest.fixture(scope="module")
def server() -> Iterator[FixtureServer]:
    with running("knowledge", env=CLOCK) as one:
        yield one


# 가짜가 끼워지는 자리


@pytest.fixture
def seams(monkeypatch: pytest.MonkeyPatch) -> list[list]:
    """가짜를 끼울 자리를 시험이 끝나면 되돌리도록 잡아 두고, 임베딩 목록 둘을 돌려준다."""
    brain = importlib.import_module("foms.services.cs_agent.brain")
    monkeypatch.setattr(brain, "_default_client", brain._default_client)
    lists = []
    for name in knowledge_fakes.EMBEDDERS:
        module = importlib.import_module(name)
        monkeypatch.setattr(module, "_EMBEDDERS", list(module._EMBEDDERS))
        lists.append(module._EMBEDDERS)
    return lists


def test_fakes_go_into_the_old_and_the_new_module_together(seams, monkeypatch) -> None:
    monkeypatch.delenv(knowledge_fakes.SWITCH, raising=False)
    assert knowledge_fakes.install() == ["foms.services.cs_agent.brain", *knowledge_fakes.EMBEDDERS]
    knowledge_fakes.install()
    assert [one.count(knowledge_fakes.fake_embedder) for one in seams] == [1, 1]
    assert importlib.import_module("foms.services.cs_agent.brain")._default_client is knowledge_fakes.FakeClient


def test_switch_leaves_the_real_ones_in_place(seams, monkeypatch) -> None:
    monkeypatch.setenv(knowledge_fakes.SWITCH, "0")
    assert knowledge_fakes.install() == []
    assert not any(knowledge_fakes.fake_embedder in one for one in seams)


def test_fake_vector_has_the_stored_length_and_does_not_change() -> None:
    first, again, other = (knowledge_fakes.fake_vector(text) for text in ("여닫이 문짝", "여닫이 문짝", "댐퍼"))
    assert (len(first), first == again, first == other) == (1024, True, False)


# 바깥으로 나가는 길


@pytest.mark.parametrize("area", ["", "knowledge"], ids=["old", "new"])
def test_asking_stays_inside_with_the_fakes_and_is_caught_without_them(area: str) -> None:
    env = {**CLOCK, "FOMS_NEW_AREAS": area}
    with running("knowledge", env=env) as faked:
        status, _, body = _ask(_client(faked))
        assert (status, json.loads(body)["success"], faked.egress_requests()) == (200, True, [])
    with running("knowledge", env={**env, knowledge_fakes.SWITCH: "0"}) as bare:
        status, _, _ = _ask(_client(bare))
        blocked = " ".join(bare.egress_requests())
    assert status != 200 and "api." in blocked, "가짜를 뺐는데 바깥으로 나가려 한 자국이 없습니다"


# 장면


def _visits() -> list[Visit]:
    lists = sorted({run.urls for run in PROFILE.api})
    return [Visit.parse(line) for name in lists for line in read_list(str(URLS / name))]


def test_every_address_of_the_area_has_a_scene(app) -> None:
    from foms.areas.knowledge.routes import NEW_VIEWS

    match = app.url_map.bind("localhost").match
    seen = {match(one.path.split("?")[0], method=one.method)[0] for one in _visits() if one.path.startswith(("/brain", "/api/brain"))}
    assert len(NEW_VIEWS) == 57
    assert sorted(set(NEW_VIEWS) - seen) == []


def test_every_profile_file_exists() -> None:
    root = URLS.parent
    assert all((URLS / run.urls).is_file() for run in (*PROFILE.api, *PROFILE.screens))
    for run in PROFILE.behave:
        script = importlib.import_module(f"tools.qa.behave.{run.script}")
        assert script.RUNS and (root / "behave" / (run.script.replace(".", "/") + ".py")).is_file()


# 심은 자료


def test_numbers_in_the_lists_are_the_seeded_ones(server: FixtureServer) -> None:
    log = Path(server.log_path).read_text(encoding="utf-8", errors="replace")
    numbers = json.loads(re.search(r"^KNOWLEDGE (.*)$", log, re.M).group(1))
    assert {name: numbers["proposals"][name] for name in ("edit", "conflict", "rejected", "overdue")} == {
        "edit": 48, "conflict": 55, "rejected": 64, "overdue": 65}
    assert numbers["requests"] == {name: at for at, name in enumerate(
        ("applied", "reverted", "ready", "asked", "discarded", "by_manager", "running", "failed", "stuck"), 1)}


def test_every_state_is_seeded(server: FixtureServer) -> None:
    proposals = {row[0] for row in _rows(server, "select distinct status from brain_changes")}
    requests = {row[0] for row in _rows(server, "select distinct status from brain_change_requests")}
    assert {"open", "applied", "rejected", "expired"} <= proposals
    assert len(requests) >= 6
    assert _rows(server, "select count(*) from brain_wrong_reports")[0][0] >= 1


@pytest.mark.parametrize("who, status", [("admin", 200), ("cs_manager", 200), ("sales", 404), ("partner", 403)])
def test_people_open_what_they_may(server: FixtureServer, who: str, status: int) -> None:
    assert _client(server, who).send(Visit("", "/api/brain/items/common/door"))[0] == status


def test_nobody_logged_in_gets_401_for_reading_and_saving(server: FixtureServer) -> None:
    client = Client(server.base_url, "Mozilla/5.0")
    page = client.send(Visit("", "/login"))[2]
    client.token = re.search(r'name="csrf[-_]token" (?:content|value)="([^"]+)"', page).group(1)
    assert client.send(Visit("", "/api/brain/items/common/door"))[0] == 401
    assert _ask(client)[0] == 401


def test_stage_addresses_come_from_the_table(server: FixtureServer) -> None:
    client = _client(server)

    def get(path: str) -> tuple[int, str]:
        status, _, body = client.send(Visit("", path))
        return status, body

    found = stage_addresses(get)
    assert "/brain?tab=inbox" in found and sum(one.startswith("/brain/items/") for one in found) == 12
    assert {client.send(Visit("", one))[0] for one in found} == {200}
