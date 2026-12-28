"""새 주소 셋이 옛 주소와 같은 사람에게 열리고 같은 답을 주는지, 스위치를 바꿔 가며 견준다."""

from __future__ import annotations

import hashlib
import json
import logging
import re
from collections.abc import Callable
from datetime import timedelta
from typing import Any

import pytest

from db import db_session
from foms.api import drawing_agent as old_agent
from foms.areas.drawing_agent.routes import agent as new_agent
from foms.areas.drawing_agent.routes import note_page as new_page
from foms.areas.drawing_agent.service import digest as new_digest
from foms.areas.drawing_agent.service import notes as new_notes
from foms.platform import area_switch
from foms.services import drawing_agent_digest as old_digest
from foms.services import drawing_agent_notes as old_notes
from models import DrawingPartMemory, SystemSetting
from tests.areas.drawing_agent import world
from tests.support.session_login import login_user

TOKEN = "지어낸-토큰-".encode().hex() + "x" * 20
DIGEST = "/api/drawing-agent/digest"
PAGE = "/erp/drawing-workbench/agent-note"
WHO = [("STAFF", "DRAWING"), ("VIEWER", "drawing"), ("MANAGER", "CS"), ("STAFF", None), ("ADMIN", None), None]

# 새 화면이 싣는 파일과 옛 화면이 싣던 파일. 화면에서 이 두 주소만 다르다.
FILES = {"css/contexts/drawing/agent-note.css": "dist/drawing-agent-note.css", "js/drawing/agent-note.js": "dist/drawing-agent-note.js"}


def _same_files(page: str) -> str:
    """새 화면의 파일 주소를 옛 주소로 바꿔 적고, 두 주소에 붙는 판 번호를 뗀다."""
    for old, new in FILES.items():
        page = re.sub(rf"/static/(?:{re.escape(old)}|{re.escape(new)})(?:\?[^\"]*)?\"", f'/static/{old}"', page)
    return page


@pytest.fixture(autouse=True)
def modes(monkeypatch: pytest.MonkeyPatch) -> dict[str, str]:
    """시험이 고쳐 쓰는 스위치 값. 바꾸면 다음 요청부터 바로 먹는다."""
    chosen: dict[str, str] = {}
    monkeypatch.delenv(area_switch.LOCAL_ENV, raising=False)
    monkeypatch.setattr(area_switch, "REMEMBER_SECONDS", 0)
    monkeypatch.setattr(area_switch, "_read", lambda: dict(chosen))
    for code in (old_notes, new_notes):
        monkeypatch.setattr(code, "now_utc_naive", lambda: world.NOW)
    return chosen


@pytest.fixture()
def ask_both(client: Any, modes: dict[str, str]) -> Callable[..., Any]:
    """같은 요청을 옛 코드와 새 코드에 보내 답과 저장한 것이 같은지 보고, 새 코드의 답을 돌려준다."""

    def ask(method: str, url: str, before: Callable[[], None] = lambda: None, **sent: Any) -> Any:
        seen = []
        for mode in ("old", "all"):
            modes["drawing_agent"] = mode
            before()
            response = client.open(url, method=method, **sent)
            db_session.rollback()
            seen.append((response.status_code, response.headers.get("Location"), response.headers.get("Cache-Control"),
                         _same_files(response.get_data(as_text=True)), world.saved()))
        assert seen[1] == seen[0]
        return response

    return ask


def _login(client: Any, who: tuple[str, str | None] | None) -> None:
    if who is not None:
        login_user(client, world.person(team=who[1], role=who[0]))


@pytest.fixture()
def book(app: Any) -> Callable[[], None]:
    """물을 것이 둘 있는 노트를 만들고, 답하기 전으로 되돌리는 함수를 준다."""
    labels = ["사진", "서랍 단면", "입체·내부", "정면·도어"]
    feats = [world.vector(1), world.vector(2, world.vector(1), 0.003), world.vector(3), world.vector(4, world.vector(3), 0.005)]
    ids = [world.memory(world.order({}), "a", feat, label) for feat, label in zip(feats, labels, strict=True)]
    old_notes.create_weekly_note(db_session, world.NOW)
    db_session.commit()
    value = world.saved()["book"]

    def rewind() -> None:
        row = db_session.get(SystemSetting, old_notes.SETTING_KEY)
        row.setting_value, row.version = json.loads(value[0][0]), value[0][1]
        for number, label in zip(ids, labels, strict=True):
            memory = db_session.get(DrawingPartMemory, number)
            memory.label, memory.src, memory.updated_by = label, "user", None
        db_session.commit()

    return rewind


@pytest.mark.parametrize("who", WHO)
def test_note_page(client: Any, ask_both: Any, book: Any, who: Any) -> None:
    _login(client, who)
    response = ask_both("GET", PAGE)
    assert response.status_code == (302 if who is None else 200)
    if who is not None:
        page = response.get_data(as_text=True)
        assert "서랍 단면" in page


@pytest.mark.parametrize("who", WHO)
def test_answer(client: Any, ask_both: Any, book: Any, who: Any) -> None:
    _login(client, who)
    response = ask_both("POST", "/api/drawing-agent/notes/2026-W11/answer", book, json={"qid": "q1", "choice": "a"})
    allowed = who in (("STAFF", "DRAWING"), ("VIEWER", "drawing"), ("ADMIN", None))
    if allowed:
        assert response.status_code == 200 and response.get_json()["data"]["question"]["answer"]["choice"] == "a"
    else:
        assert response.status_code in ((401, 302) if who is None else (403,))
    assert len({row[1] for row in world.saved()["memories"]}) == (3 if allowed else 4)


def test_answer_to_the_second_question(client: Any, ask_both: Any, book: Any) -> None:
    _login(client, ("STAFF", "DRAWING"))
    response = ask_both("POST", "/api/drawing-agent/notes/2026-W11/answer", book, json={"qid": "q2", "choice": "both"})
    assert response.get_json()["data"]["question"] == {
        "id": "q2", "answer": {"choice": "both", "text": "둘 다 맞아요(그림마다 달라요)", "name": response.get_json()["data"]["question"]["answer"]["name"]}}


def test_answer_without_a_name(client: Any, ask_both: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    for code in (old_notes, new_notes):
        monkeypatch.setattr(code, "answer", lambda *_args: {"questions": [{"id": "q1", "answer": {"choice": "a", "name": None}}]})
    _login(client, ("STAFF", "DRAWING"))
    response = ask_both("POST", "/api/drawing-agent/notes/2026-W11/answer", json={"qid": "q1", "choice": "a"})
    assert response.get_json()["data"]["question"]["answer"]["name"] == ""


class Watched:
    """세션을 그대로 쓰면서 커밋과 되돌리기를 부른 차례를 적는다."""

    def __init__(self, session: Any) -> None:
        self.session, self.calls = session, []

    def __getattr__(self, name: str) -> Any:
        if name in ("commit", "rollback"):
            self.calls.append(name)
        return getattr(self.session, name)


@pytest.mark.parametrize(("qid", "ends"), [("q1", ["commit"]), ("q9", ["rollback"])])
def test_answer_commits_or_rolls_back(client: Any, modes: dict[str, str], book: Any, monkeypatch: pytest.MonkeyPatch, qid: str,
                                      ends: list[str]) -> None:
    _login(client, ("STAFF", "DRAWING"))
    for mode, code in (("old", old_agent), ("all", new_agent)):
        watched = Watched(db_session)
        monkeypatch.setattr(code, "get_db", lambda watched=watched: watched)
        modes["drawing_agent"] = mode
        client.post("/api/drawing-agent/notes/2026-W11/answer", json={"qid": qid, "choice": "a"})
        assert watched.calls == ends


def test_note_page_shows_the_last_four(client: Any, ask_both: Any) -> None:
    world.store_book({"notes": [{"id": f"2026-W0{n}", "title": f"{n}째 노트"} for n in range(1, 7)], "asked": []})
    _login(client, ("STAFF", "CS"))
    page = ask_both("GET", PAGE).get_data(as_text=True)
    assert [n for n in range(1, 7) if f"{n}째 노트" in page] == [3, 4, 5, 6] and page.index("6째 노트") < page.index("3째 노트")


@pytest.mark.parametrize(("note", "sent", "status"), [
    ("2026-W11", {"json": {"qid": "q9", "choice": "a"}}, 404), ("2020-W01", {"json": {"qid": "q1", "choice": "a"}}, 404),
    ("깨진 번호", {"json": {"qid": "q1", "choice": "a"}}, 400), ("2026-W11", {"json": {"qid": "q1", "choice": "c"}}, 400),
    ("2026-W11", {"json": {"qid": 1, "choice": "a"}}, 400), ("2026-W11", {"json": {"qid": "1", "choice": "a"}}, 400),
    ("2026-W11", {"data": "깨진 글"}, 400)])
def test_wrong_answers(client: Any, ask_both: Any, book: Any, note: str, sent: Any, status: int) -> None:
    _login(client, ("STAFF", "DRAWING"))
    assert ask_both("POST", f"/api/drawing-agent/notes/{note}/answer", book, **sent).status_code == status


@pytest.mark.parametrize(("stored", "header", "status"), [
    (False, f"Bearer {TOKEN}", 404), (True, None, 401), (True, f"Basic {TOKEN}", 401), (True, f"Bearer {TOKEN}x", 401), (True, f"Bearer {TOKEN}", 200)])
@pytest.mark.parametrize("who", [None, ("ADMIN", None)])
def test_digest_token(client: Any, ask_both: Any, monkeypatch: pytest.MonkeyPatch, caplog: Any, stored: bool, header: str | None,
                      status: int, who: Any) -> None:
    monkeypatch.setenv(old_digest.TOKEN_ENV, hashlib.sha256(TOKEN.encode()).hexdigest() if stored else "")
    _login(client, who)
    with caplog.at_level(logging.WARNING):
        response = ask_both("GET", DIGEST, headers={"Authorization": header} if header else {})
    assert response.status_code == status and response.headers["Cache-Control"] == "no-store"
    denied = [(r.name, r.levelname, r.getMessage()) for r in caplog.records if "DIGEST_DENIED" in r.getMessage()]
    assert denied == [("foms.api.drawing_agent", "WARNING", "DRAWING_AGENT_DIGEST_DENIED ip=127.0.0.1")] * (2 if status == 401 else 0)


@pytest.mark.parametrize(("query", "status"), [
    ("", 200), ("?kind=summary", 200), ("?kind=memory", 200), ("?kind=memory&limit=1", 200), ("?kind=memory&limit=0&after=1", 200),
    ("?kind=sheets", 200), ("?kind=sheets&limit=1", 200), ("?kind=notes", 200), ("?kind=memory&since=2026-03-05T00:00:00Z", 200),
    ("?kind=orders", 400), ("?kind=memory&since=x", 400), ("?kind=memory&after=x", 400), ("?kind=sheets&limit=x", 400)])
def test_digest_pages(ask_both: Any, book: Any, monkeypatch: pytest.MonkeyPatch, query: str, status: int) -> None:
    monkeypatch.setenv(old_digest.TOKEN_ENV, hashlib.sha256(TOKEN.encode()).hexdigest())
    shape = world.wizard({"name": "주방", "objects": [{"type": "text", "text": "[SR]\n60*2440=2"}]})
    world.memory(world.order(shape), "a", None, "사진", at=world.LAST_WEEK + timedelta(days=3))
    assert ask_both("GET", DIGEST + query, headers={"Authorization": f"Bearer {TOKEN}"}).status_code == status


@pytest.mark.parametrize("secret", ["지어낸 비밀", b"made-up", "", None])
def test_digest_hands_over_what_was_asked(client: Any, modes: dict[str, str], monkeypatch: pytest.MonkeyPatch, secret: Any) -> None:
    """쪽 범위를 벗어난 수를 어디까지 줄이는지, 사람 번호를 가리는 비밀값을 넘기는지는 답만 보아서는 드러나지 않는다."""
    monkeypatch.setenv(old_digest.TOKEN_ENV, hashlib.sha256(TOKEN.encode()).hexdigest())
    monkeypatch.setitem(client.application.config, "SECRET_KEY", client.application.config["SECRET_KEY"])
    login = {"Authorization": f"Bearer {TOKEN}"}
    given: dict[str, list[Any]] = {"old": [], "all": []}
    for mode, code in (("old", old_digest), ("all", new_digest)):
        for name in ("memory_page", "sheets_page", "notes_digest"):
            monkeypatch.setattr(code, name, lambda _db, *args, to=given[mode], what=name, **named: to.append((what, args, named)) or {})
        modes["drawing_agent"] = mode
        client.application.config["SECRET_KEY"] = secret
        for query in ("kind=%20memory%20", "kind=memory&after=-5&limit=0", "kind=memory&after=99999999999&limit=9999", "kind=memory&after=&limit=",
                      "kind=sheets&since=2026-03-05T00:00:00Z", "kind=sheets&limit=9999&after=3", "kind=notes"):
            assert client.get(f"{DIGEST}?{query}", headers=login).status_code == 200
    assert given["all"] == given["old"] and len(given["old"]) == 7
    shown = str(secret or "")
    assert given["old"][2] == ("memory_page", (), {"since": None, "after": 2**31 - 1, "limit": 500, "secret": shown})
    assert given["old"][-1] == ("notes_digest", (shown,), {})


def test_new_routes_do_not_lean_on_the_old_code(client: Any, modes: dict[str, str], book: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """스위치를 켰는데 옛 코드가 답하면, 나란히 견준 시험이 모두 초록이어도 새 코드를 본 것이 아니다."""

    def refuse(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("새 주소가 옛 코드를 불렀다")

    for code, names in ((old_notes, ["load_book", "answer"]), (old_digest, ["token_configured", "token_ok", "summary", "sheets_page"])):
        for name in names:
            monkeypatch.setattr(code, name, refuse)
    monkeypatch.setenv(old_digest.TOKEN_ENV, hashlib.sha256(TOKEN.encode()).hexdigest())
    modes["drawing_agent"] = "all"
    _login(client, ("STAFF", "DRAWING"))
    assert new_agent.agent_notes is new_page.agent_notes is new_notes
    assert client.get(PAGE).status_code == 200
    assert client.get(DIGEST, headers={"Authorization": f"Bearer {TOKEN}"}).status_code == 200
    assert client.post("/api/drawing-agent/notes/2026-W11/answer", json={"qid": "q1", "choice": "b"}).status_code == 200
