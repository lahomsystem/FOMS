"""새로 쓴 구역이 앱에 바르게 달렸는지, 그리고 새 주소가 옛 주소와 똑같이 답하는지."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import pytest
import time_machine
from flask import Flask

from db import db_session
from foms.areas.completion import routes as completion
from foms.areas.settlement import routes as settlement
from foms.areas.settlement.routes import sync
from foms.platform import area_switch, new_areas
from models import NaverSettleSyncRun
from tests.domains.test_auth_finance import _login, _make_user

URL = "/api/settlement/channel/sync/progress"
NOW = datetime(2026, 12, 16, 5, 0, 0)
STARTED = NOW - timedelta(seconds=90)
PROGRESS = {"phase": "case", "done": 3, "total": 9}
ACCOUNTS = [
    ("ADMIN", None, 200),
    ("MANAGER", "ACCOUNTING", 200),
    ("STAFF", "ACCOUNTING", 200),
    ("MANAGER", "CS", 403),
    ("MANAGER", None, 403),
    ("STAFF", "SALES", 403),
    ("STAFF", "PRODUCTION", 403),
    ("STAFF", "CONSTRUCTION", 403),
    ("VIEWER", "ACCOUNTING", 403),
]


@pytest.fixture(autouse=True)
def modes(monkeypatch) -> dict[str, str]:
    """시험이 고쳐 쓰는 스위치 값. 바꾸면 다음 요청부터 바로 먹는다."""
    chosen: dict[str, str] = {}
    monkeypatch.delenv(area_switch.LOCAL_ENV, raising=False)
    monkeypatch.setattr(area_switch, "REMEMBER_SECONDS", 0)
    monkeypatch.setattr(area_switch, "_read", lambda: dict(chosen))
    return chosen


@pytest.fixture()
def new_calls(app, monkeypatch) -> list[str]:
    """새 코드가 불릴 때마다 한 줄씩 는다."""
    calls: list[str] = []
    real = sync.current_user

    def counted() -> Any:
        calls.append(URL)
        return real()

    monkeypatch.setattr(sync, "current_user", counted)
    return calls


@pytest.fixture()
def ask_both(client, modes, new_calls):
    """같은 요청을 옛 코드와 새 코드에 보내 둘이 똑같은지 보고, 그 답을 돌려준다."""

    def ask(url: str = URL):
        answers = []
        for mode, calls in (("old", 0), ("all", 1)):
            modes["settlement"] = mode
            new_calls.clear()
            answers.append(client.get(url))
            assert len(new_calls) == calls, f"{mode}: 새 코드가 {len(new_calls)}번 불렸다"
        old, new = answers
        assert (new.status_code, new.content_type, new.data) == (old.status_code, old.content_type, old.data)
        return new

    return ask


def _run(status: str, **columns: Any) -> int:
    values = {"channel": "NAVER", "started_at": STARTED, "trigger": "MANUAL", "scope": {}, "dry_run": False}
    run = NaverSettleSyncRun(status=status, **{**values, **columns})
    db_session.add(run)
    db_session.commit()
    return run.id


def _small_app() -> Flask:
    small = Flask(__name__)
    for endpoint in [*settlement.NEW_VIEWS, *completion.NEW_VIEWS]:
        small.add_url_rule(f"/{endpoint}", endpoint, lambda: "old")
    return small


@pytest.mark.parametrize("area, name, views", [
    ("settlement", "정산", settlement.NEW_VIEWS), ("completion", "완료", completion.NEW_VIEWS),
])
def test_every_new_view_is_attached_to_the_real_app(app, area, name, views) -> None:
    assert app.extensions["area_switch"][area] == name
    assert views
    for endpoint in views:
        assert app.view_functions[endpoint].__code__.co_filename == area_switch.__file__


def test_unknown_endpoint_stops_the_app(monkeypatch) -> None:
    small = _small_app()
    new_areas.install_new_areas(small)
    monkeypatch.setitem(settlement.NEW_VIEWS, "settlement_channel_api.no_such_view", lambda: "new")
    with pytest.raises(KeyError, match="no_such_view"):
        new_areas.install_new_areas(small)


@pytest.mark.parametrize("role, team, status", ACCOUNTS)
def test_each_account_gets_the_same_answer(client, ask_both, role, team, status) -> None:
    _run("OK", finished_at=NOW)
    _login(client, _make_user(role, team))
    assert ask_both().status_code == status


def test_admin_only_mode(client, modes, new_calls) -> None:
    modes["settlement"] = "admin"
    _login(client, _make_user("MANAGER", "ACCOUNTING"))
    assert client.get(URL).status_code == 200 and not new_calls
    _login(client, _make_user("ADMIN"))
    assert client.get(URL).status_code == 200 and len(new_calls) == 1


def test_logged_out(client, modes) -> None:
    answers = []
    for mode in ("old", "all"):
        modes["settlement"] = mode
        answers.append(client.get(URL))
    old, new = answers
    assert (new.status_code, new.location, new.data) == (old.status_code, old.location, old.data)
    assert new.status_code in (302, 401)


@pytest.mark.parametrize("partner, status", [("1", 400), ("모름", 400), ("all", 400), ("", 200)])
def test_partner_filter(client, ask_both, partner, status) -> None:
    _login(client, _make_user("ADMIN"))
    assert ask_both(f"{URL}?partner_org={partner}").status_code == status


def test_never_ran(client, ask_both) -> None:
    _login(client, _make_user("ADMIN"))
    assert ask_both().get_json() == {"success": True, "data": None, "error": None}


@pytest.mark.parametrize("stats, progress", [
    ({"progress": PROGRESS}, PROGRESS),
    ({"progress": "꼴이 다름"}, None),
    ({}, None),
    (None, None),
    (["꼴이 다름"], None),
])
def test_running(client, ask_both, stats, progress) -> None:
    run_id = _run("RUNNING", stats=stats)
    with time_machine.travel(NOW.replace(tzinfo=timezone.utc), tick=False):
        _login(client, _make_user("ADMIN"))
        data = ask_both().get_json()["data"]
    assert data == {
        "run_id": run_id, "status": "RUNNING", "trigger": "MANUAL",
        "started_at": STARTED.isoformat(), "finished_at": None, "elapsed_seconds": 90,
        "error": None, "progress": progress,
    }


def test_running_time_grows_with_the_clock(client, ask_both) -> None:
    _run("RUNNING")
    with time_machine.travel(NOW.replace(tzinfo=timezone.utc), tick=False) as clock:
        _login(client, _make_user("ADMIN"))
        first = ask_both().get_json()["data"]["elapsed_seconds"]
        clock.shift(60)
        assert (first, ask_both().get_json()["data"]["elapsed_seconds"]) == (90, 150)


def test_failed_run_and_only_the_latest_naver_run(client, ask_both) -> None:
    _run("OK", finished_at=NOW)
    failed = _run("FAILED", finished_at=STARTED + timedelta(seconds=30.9), error="인증이 끊겼습니다")
    _run("OK", channel="OTHER", finished_at=NOW)
    _login(client, _make_user("ADMIN"))
    data = ask_both().get_json()["data"]
    assert (data["run_id"], data["status"], data["error"]) == (failed, "FAILED", "인증이 끊겼습니다")
    assert data["elapsed_seconds"] == 30


def test_finished_before_started_counts_as_zero(client, ask_both) -> None:
    _run("OK", finished_at=STARTED - timedelta(seconds=5))
    _login(client, _make_user("ADMIN"))
    assert ask_both().get_json()["data"]["elapsed_seconds"] == 0
