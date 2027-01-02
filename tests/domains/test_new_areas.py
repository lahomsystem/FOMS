"""새로 쓴 구역이 앱에 바르게 달렸는지, 그리고 새 주소가 옛 주소와 똑같이 답하는지."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from importlib import import_module
from importlib.util import find_spec
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
import time_machine
from flask import Flask, render_template_string

from db import db_session
from foms import areas
from foms.areas.settlement.routes import sync
from foms.platform import area_switch, new_areas
from models import NaverSettleSyncRun, SystemSetting, User
from tests.domains.test_auth_finance import _login, _make_user
from tools.qa import area_profiles

ROOT = Path(__file__).resolve().parents[2]
#: 옛 코드와 화면이 구역의 새 코드로 갈지 묻는 곳.
ASKED = re.compile(r"""\b(?:uses_new|uses_new_offline|area_is_new)\(\s*["'](\w+)["']""")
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
    monkeypatch.setattr(area_switch, "_remembered", area_switch._remembered)  # 켜 둔 값이 3초 동안 남아 다음 시험을 새 코드로 보내지 않게 한다
    monkeypatch.setattr(area_switch, "_read", lambda: dict(chosen))
    monkeypatch.setattr(area_switch, "_broken", set())  # 견본 구역이 넘어진 표시를 다음 시험에 남기지 않는다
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


def _routes(area: str) -> ModuleType | None:
    name = f"foms.areas.{area}.routes"
    return import_module(name) if find_spec(name) else None


def _new_views(area: str) -> dict[str, Any]:
    return getattr(_routes(area), "NEW_VIEWS", {})


def _small_app() -> Flask:
    """구역들이 찾는 옛 주소만 있는 앱. ``old_page`` 는 어느 구역도 달지 않은 주소다."""
    small = Flask(__name__)
    for endpoint in ["old_page", *(endpoint for area in new_areas.area_names() for endpoint in _new_views(area))]:
        small.add_url_rule(f"/{endpoint}", endpoint, lambda: "old")
    return small


def _wrapping_files(view: Any) -> list[str]:
    """겉에서 안으로 감싼 함수마다의 파일. 요청 횟수 제한은 스위치를 단 뒤에 한 겹 더 감싼다."""
    files = []
    while view is not None:
        files.append(view.__code__.co_filename)
        view = getattr(view, "__wrapped__", None)
    return files


def _addresses(app: Flask) -> list[list[str]]:
    return sorted([rule.rule, rule.endpoint, " ".join(sorted(rule.methods))] for rule in app.url_map.iter_rules())


def test_every_folder_is_an_area() -> None:
    """``__init__.py`` 를 빠뜨린 폴더는 말없이 지나친다."""
    folders = {path.relative_to(ROOT / "foms/areas").parts[0] for path in (ROOT / "foms/areas").rglob("*.py")}
    assert folders == set(new_areas.area_names())


def test_no_area_failed(app) -> None:
    assert new_areas.failures(app) == {}


@pytest.mark.parametrize("area", new_areas.area_names())
def test_every_new_view_is_attached_to_the_real_app(app, area) -> None:
    routes, views = _routes(area), _new_views(area)
    blueprints = getattr(routes, "BLUEPRINTS", ())
    assert routes is None or views or blueprints, "routes 가 있는데 내놓은 주소가 없다"
    has_switch = views or not blueprints and new_areas.has_switch(area)
    assert app.extensions["area_switch"].get(area) == (new_areas.title_of(area) if has_switch else None)
    for endpoint in views:
        assert area_switch.__file__ in _wrapping_files(app.view_functions[endpoint])
    for blueprint in blueprints:
        assert app.blueprints[blueprint.name] is blueprint


def test_switch_and_what_it_turns_go_together(app) -> None:
    """눌러도 바뀌는 것이 없는 스위치가 화면에 나오지 않고, 스위치가 없는 구역을 묻는 코드도 없다. 그런 물음은 늘 옛 코드로 답한다."""
    asked = {name for folder, kind in (("foms", "*.py"), ("templates", "*.html")) for path in (ROOT / folder).rglob(kind)
             for name in ASKED.findall(path.read_text(encoding="utf-8"))}
    turning = {area for area in new_areas.area_names() if _new_views(area)} | asked
    assert app.extensions["area_switch"].keys() == turning


def test_night_comparison_looks_at_every_switch(app) -> None:
    assert app.extensions["area_switch"].keys() == set(area_profiles.area_names())


def test_endpoints_do_not_overlap() -> None:
    times = Counter(endpoint for area in new_areas.area_names() for endpoint in _new_views(area))
    assert [endpoint for endpoint, count in times.items() if count > 1] == []


def test_switch_screen_is_in_no_area(app) -> None:
    """구역이 깨져도 이 화면으로 되돌릴 수 있어야 한다."""
    screen = {"admin.area_switches", "admin.turn_area_switch"}
    assert screen <= app.view_functions.keys()
    assert not [area for area in new_areas.area_names() if screen & _new_views(area).keys()]


def _boot_addresses(turned_on: str) -> list[list[str]]:
    """이 구역들을 켜고 앱을 따로 띄워 받은 주소 표."""
    code = ("import json; from app import app; from tests.domains.test_new_areas import _addresses; "
            "print('ADDRESSES' + json.dumps(_addresses(app)))")
    done = subprocess.run(
        [sys.executable, "-X", "utf8", "-c", code], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=180, check=False,
        env={**os.environ, "DATABASE_URL": "sqlite:///:memory:", area_switch.LOCAL_ENV: turned_on},
    )
    assert done.returncode == 0, done.stderr
    printed = next(line for line in done.stdout.splitlines() if line.startswith("ADDRESSES"))
    return json.loads(printed.removeprefix("ADDRESSES"))


def test_all_areas_on_app_boots() -> None:
    """모두 켜고 띄운 앱과 모두 끄고 띄운 앱의 주소 표가 같다. 함께 쓰는 ``app`` 에는 다른 시험이 단 주소가 섞여 있어 견주지 못한다."""
    with ThreadPoolExecutor() as pool:
        turned_on, turned_off = pool.map(_boot_addresses, (",".join(new_areas.area_names()), ""))
    assert turned_on == turned_off


GOOD_VIEW = "'old_page': lambda: 'new'"
SAME_BLUEPRINT = """from flask import Blueprint
def page(): return 'new'
first = Blueprint('broken_pages', __name__)
first.add_url_rule('/broken-first', view_func=page)
BLUEPRINTS = (first, Blueprint('broken_pages', __name__))
"""


@pytest.fixture()
def add_area(monkeypatch, tmp_path):
    """``foms/areas/`` 에 구역 폴더 하나를 더 둔 것처럼 만든다."""
    loaded = set(sys.modules)

    def add(name: str, init: str, routes: str) -> None:
        (tmp_path / name / "routes").mkdir(parents=True)
        (tmp_path / name / "__init__.py").write_text(init, encoding="utf-8")
        (tmp_path / name / "routes/__init__.py").write_text(routes, encoding="utf-8")
        monkeypatch.setattr(areas, "__path__", [*areas.__path__, str(tmp_path)])

    yield add
    for module in [module for module in sys.modules if module not in loaded and module.startswith(("foms.areas.a_", "foms.areas.z_"))]:
        del sys.modules[module]


@pytest.mark.parametrize("name, init, routes, reason", [
    ("a_broken", "TITLE = '견본'", "NEW_VIEWS = {", "SyntaxError"),
    ("a_broken", "TITLE = '견본'", "from foms.core.db import no_such_name", "no_such_name"),
    ("a_broken", "TITLE = '견본'", f"NEW_VIEWS = {{{GOOD_VIEW}, 'no_such.view': print}}", "no_such.view"),
    ("z_broken", "TITLE = '견본'", f"NEW_VIEWS = {{{GOOD_VIEW}, 'settlement_channel_api.api_settlement_channel_sync_progress': print}}", "(settlement)"),
    ("a_broken", "", f"NEW_VIEWS = {{{GOOD_VIEW}}}", "TITLE"),
    ("a_broken", "TITLE = '견본'", f"{SAME_BLUEPRINT}NEW_VIEWS = {{{GOOD_VIEW}}}", "broken_pages"),
], ids=["문법 오류", "없는 이름", "없는 주소", "남이 단 주소", "이름 없음", "겹친 blueprint"])
def test_one_broken_area_does_not_stop_the_app(add_area, caplog, modes, name, init, routes, reason) -> None:
    healthy, small = _small_app(), _small_app()
    new_areas.install_new_areas(healthy)
    add_area(name, init, routes)
    new_areas.install_new_areas(small)

    assert list(new_areas.failures(small)) == [name]
    assert reason in new_areas.failures(small)[name]
    assert name in caplog.text
    # 넘어진 구역은 하나도 달리지 않고, 나머지는 모두 달린다
    assert small.extensions["area_switch"] == healthy.extensions["area_switch"]
    assert _addresses(small) == _addresses(healthy)
    assert small.blueprints.keys() == healthy.blueprints.keys()
    assert small.view_functions["old_page"]() == "old"
    # 켤 수 없고, 값이 이미 켜져 있어도 옛 쪽이다
    modes[name] = "all"
    with small.test_request_context():
        assert not area_switch.uses_new(name)
        with pytest.raises(ValueError):
            area_switch.turn(db_session, name, "all")


@pytest.mark.parametrize("mode, answer", [("old", "False"), ("admin", "False"), ("all", "True")])
def test_template_knows_which_side_draws_it(app, modes, mode, answer) -> None:
    modes["settlement"] = mode
    with app.test_request_context():
        assert render_template_string("{{ area_is_new('settlement') }}") == answer


def test_work_without_a_request_follows_the_switch_at_once(app, monkeypatch) -> None:
    monkeypatch.setenv(area_switch.LOCAL_ENV, "sample")
    assert not area_switch.uses_new_offline("sample", db_session)
    row = SystemSetting(setting_key=area_switch.SETTING_KEY, setting_value={})
    db_session.add(row)
    answers = []
    for value in ({"other": "all"}, {"sample": "old"}, {"sample": "admin"}, {"sample": "all"}, {"sample": "old"}, ["sample"]):
        row.setting_value = value
        db_session.commit()
        answers.append(area_switch.uses_new_offline("sample", db_session))
    assert answers == [False, False, False, True, False, False]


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


@pytest.mark.parametrize("mode, before, inside, after", [("old", 0, 0, 0), ("admin", 0, 1, 0), ("all", 1, 1, 1)])
def test_admin_inside_another_account(client, modes, new_calls, mode, before, inside, after) -> None:
    """관리자가 직원 계정으로 대신 들어간 동안만 '관리자만' 단계에서 새 코드를 본다."""
    modes["settlement"] = mode
    staff = _make_user("MANAGER", "ACCOUNTING")
    staff_id = staff.id

    def count() -> int:
        new_calls.clear()
        assert client.get(URL).status_code == 200
        return len(new_calls)

    _login(client, staff)
    assert count() == before
    _login(client, _make_user("ADMIN"))
    client.post(f"/switch-user/{staff_id}")
    with client.session_transaction() as session:
        assert session["user_id"] == staff_id
    assert count() == inside
    client.post("/switch-back")
    _login(client, db_session.get(User, staff_id))
    assert count() == after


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
