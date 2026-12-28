"""새벽 견주기: 다른 것을 찾아내는지, 자료 · 바깥 · 로그를 건드리지 않는지. PostgreSQL 은 tests/postgres/test_night_compare_pg.py."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

from foms.platform import area_switch
from tests.support import night_compare_checks
from tools.cron import compare_areas, compare_areas_child, compare_areas_text, nightly

ROOT = Path(__file__).resolve().parents[2]
SLEEPER = """
import json, pathlib, sys, time
folder, side = pathlib.Path(sys.argv[1]), sys.argv[2]
(folder / "plan.json").write_text(json.dumps({"visits": [["관리자", "/a"], ["관리자", "/b"]]}), encoding="utf-8")
(folder / f"{side}_0.json").write_text(json.dumps({"code": 200, "body": "", "to": "", "wrote": False}), encoding="utf-8")
time.sleep(600)
"""
DOORS = """
import socket
from tools.cron import compare_areas_child as child
child.lock_the_doors()
for name in ("db.invalid", "elsewhere.invalid"):
    try:
        socket.getaddrinfo(name, 5432)
    except socket.gaierror:
        print(name, sum(child._stopped.values()))
"""


def test_sqlite_from_start_to_end(tmp_path, monkeypatch, capfd) -> None:
    night_compare_checks.check("sqlite:///" + (tmp_path / "night.db").as_posix(), tmp_path, monkeypatch, capfd)


@pytest.fixture()
def child(tmp_path, monkeypatch):
    """`child(코드)` 는 자식 대신 그 코드를 돌리게 한다. 임시 폴더는 `tmp_path/"left"` 에 생긴다."""
    left = tmp_path / "left"
    left.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(left))
    monkeypatch.setenv(compare_areas.AREAS_ENV, "completion")

    def use(code: str) -> None:
        path = tmp_path / "child.py"
        path.write_text(code, encoding="utf-8")
        monkeypatch.setattr(compare_areas, "CHILD", path)

    yield use
    assert list(left.iterdir()) == []


def test_does_nothing_without_areas(monkeypatch, capsys, child) -> None:
    child("raise SystemExit(9)")
    monkeypatch.setenv(compare_areas.AREAS_ENV, " , ")
    assert compare_areas.main() == 0
    assert "아무것도 하지 않음" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("asked", "chosen"),
    [("records, settlement records", ["records", "settlement"]), ("all", ["completion", "settlement"]), ("records,all", ["completion", "settlement"])],
)
def test_all_means_every_area_with_a_list(monkeypatch, asked, chosen) -> None:
    monkeypatch.setattr(compare_areas, "area_names", lambda: ["completion", "settlement"])
    monkeypatch.setenv(compare_areas.AREAS_ENV, asked)
    assert compare_areas.chosen_areas() == chosen


def test_the_nightly_step_outlasts_the_comparison() -> None:
    step = next(step for step in nightly.NIGHTLY_STEPS if step.name == "compare_areas")
    assert step.timeout > compare_areas.BUDGET + len(compare_areas.SIDES) * compare_areas.GRACE


def test_web_switches_reach_only_the_child(monkeypatch, capsys, child) -> None:
    child("""
import os, pathlib, sys
said = [os.environ.get("FOMS_MY_TASKS"), os.environ.get("CHANNEL_WAM_ENABLED"), [n for n in os.environ if n.startswith("WEB__")]]
pathlib.Path(sys.argv[1], "old.error").write_text(repr(said))
raise SystemExit(1)""")
    monkeypatch.setenv("FOMS_MY_TASKS", "cron")
    monkeypatch.setenv("WEB__FOMS_MY_TASKS", "web")
    monkeypatch.setenv("WEB__CHANNEL_WAM_ENABLED", "1")
    before = dict(os.environ)
    assert compare_areas.main() == 1
    assert capsys.readouterr().out == (
        "웹 서버의 기능 스위치 2개를 함께 씀\n미리 견주기 completion: 견주지 못함 (['web', '1', []])\n")
    assert dict(os.environ) == before

    given = []

    def runner(command, **options):
        given.append(options.get("env"))
        return subprocess.CompletedProcess(command, 0)

    for step in nightly.NIGHTLY_STEPS:
        nightly.run_step(step, runner)
    assert given == [None] * len(nightly.NIGHTLY_STEPS)
    assert dict(os.environ) == before


@pytest.mark.parametrize("name", [
    *compare_areas.DROPPED, "PGOPTIONS", "DATABASE_URL", "WD_CALCULATOR_DATABASE_URL", "SECRET_KEY", "PATH", "PYTHONPATH", "PGHOST",
    "FOMS_SKIP_TEMPLATE_WARM", "FOMS_TEST_DATABASE_URL", "FOMS_CS_PC_SWITCH_TOKEN", "FOMS_DEV_SIGNING_SECRET", "FOMS_SIGNING_KEY_NEXT",
    "FOMS_X_PASSWORD", "CHANNEL_ID", "CHANNEL_KEY_ENABLED",
])
def test_the_web_server_cannot_replace_what_protects_the_data(monkeypatch, name) -> None:
    monkeypatch.setenv("SECRET_KEY", "own")
    before = compare_areas.child_env()
    monkeypatch.setenv(f"WEB__{name}", "from web")
    assert compare_areas.child_env() == before


def test_says_when_no_switch_came(monkeypatch, capsys, child) -> None:
    child("raise SystemExit(1)")
    monkeypatch.setenv("WEB__FOMS_MY_TASKS", "")
    monkeypatch.setenv("WEB__DATABASE_URL", "x")
    compare_areas.main()
    assert capsys.readouterr().out.startswith("웹 서버의 기능 스위치를 받지 못해, 꺼진 화면끼리 견줌\n미리 견주기 completion: ")


def test_a_child_that_never_ends_is_cut_off(monkeypatch, capsys, child) -> None:
    child(SLEEPER)
    monkeypatch.setattr(compare_areas, "GRACE", 2.0)
    assert compare_areas.main(budget=3.0) == 0
    assert "비교 1 · 다름 0 · 그사이 바뀜 0 · 못 봄 1 · 저장하려 함 0\n" in capsys.readouterr().out


def test_a_broken_child_fails_the_step(capsys, child) -> None:
    child("import pathlib, sys\npathlib.Path(sys.argv[1], 'old.error').write_text('KeyError x.py:3')\nraise SystemExit(1)")
    assert compare_areas.main() == 1
    assert "미리 견주기 completion: 견주지 못함 (KeyError x.py:3)\n" in capsys.readouterr().out


def test_only_the_database_name_can_be_looked_up() -> None:
    """서버의 DB 는 다른 컴퓨터에 있다. 그 이름까지 막으면 앱이 뜨지 못한다."""
    env = {name: value for name, value in os.environ.items() if not name.startswith("PG")}
    env["DATABASE_URL"] = "postgresql://reader@db.invalid:5432/orders"
    said = subprocess.run([sys.executable, "-c", DOORS], cwd=ROOT, env=env, capture_output=True, text=True, timeout=60, check=True)
    assert said.stdout == "db.invalid 0\nelsewhere.invalid 1\n"


def test_a_failure_is_traced_back_to_its_first_cause() -> None:
    try:
        try:
            int("홍길동")
        except ValueError as cause:
            raise LookupError("손님 이름") from cause
    except LookupError as error:
        told = compare_areas_child.reasons(error)
    assert re.fullmatch(r"LookupError test_night_compare\.py:\d+ <- ValueError test_night_compare\.py:\d+", told)
    assert compare_areas_child.reasons(KeyError("손님 이름")) == "KeyError"


def test_stops_opening_when_time_is_up(tmp_path, monkeypatch) -> None:
    plan = {"switches": {}, "people": {}, "visits": [["관리자", f"/{n}"] for n in range(5)]}
    monkeypatch.setattr(compare_areas_child, "ready_app", lambda _area: None)
    monkeypatch.setattr(compare_areas_child, "make_plan", lambda *_: plan)
    monkeypatch.setattr(compare_areas_child, "take_side", lambda *_: None)
    monkeypatch.setattr(compare_areas_child.Browser, "ask",
                        lambda *_: {"code": 200, "body": "", "to": "", "wrote": False})
    clock = iter(range(100))
    for side in compare_areas.SIDES:
        compare_areas_child.visit_all(tmp_path, side, "completion", 3, now=lambda: next(clock) if side == "old" else 0)
    seen, missed = compare_areas.collect(tmp_path)
    assert (len(seen), missed) == (3, 2)


@pytest.mark.parametrize(("old", "new", "again", "differs"), [
    ("a", "a", "a", False), ("a", "b", "b", False), ("a", "a", "b", False), ("a", "b", "a", True), ("a", "b", "c", True),
])
def test_differs_only_from_both_old_answers(old, new, again, differs) -> None:
    assert compare_areas.Seen("관리자", "/", *({"body": body} for body in (old, new, again))).differs is differs


def test_pretended_switch_is_not_read_again(monkeypatch) -> None:
    monkeypatch.setattr(area_switch, "_remembered", area_switch._remembered)

    def no_read(*_args):
        raise AssertionError("DB 에서 다시 읽었다")

    monkeypatch.setattr(area_switch, "_read", no_read)
    monkeypatch.setattr(area_switch, "_stored", no_read)
    area_switch.pretend({"completion": "all", "flow": "old"})
    assert area_switch.uses_new("completion") and not area_switch.uses_new("flow")
    assert area_switch.uses_new_offline("completion", None) and not area_switch.uses_new_offline("flow", None)


def test_only_the_night_comparison_pretends() -> None:
    files = [ROOT / "app.py", *(ROOT / "foms").rglob("*.py"), *(ROOT / "tools").rglob("*.py"), *(ROOT / "scripts").rglob("*.py")]
    callers = {path.relative_to(ROOT).as_posix() for path in files if "pretend(" in path.read_text(encoding="utf-8")}
    assert callers == {"foms/platform/area_switch.py", "tools/cron/compare_areas_child.py"}


def test_every_address_comes_first_within_four_nights() -> None:
    paths, nights = [f"/{n}" for n in range(10)], []
    for day in range(4):
        visits = compare_areas_child.in_turn(paths, ["관리자", "매니저"], day)
        assert len(set(visits)) == 20
        nights.append(set(visits[:5]))
    assert set.union(*nights) == set(compare_areas_child.in_turn(paths, ["관리자", "매니저"], 0))


def test_other_orders_come_first_each_night() -> None:
    body = json.dumps({"success": True, "orders": [1, 2, 3, 4, 5], "empty": []})
    assert json.loads(compare_areas_child.turned(body, 7)) == {"success": True, "orders": [3, 4, 5, 1, 2], "empty": []}
    assert compare_areas_child.turned("<p>주문 1", 7) == "<p>주문 1"


def test_only_what_people_see_is_compared() -> None:
    html = ("<head><title>x</title></head><script src='a.123.js'>hidden()</script><p>손님 <b>김비밀</b></p>"
            "<input value='3'><input type='hidden' value='token'>")
    assert compare_areas_text.seen_text(html) == "손님 김비밀\n[3]"


def test_logged_shapes_hide_the_data() -> None:
    assert compare_areas_text.masked("/api/orders/123/%EA%B9%80?q=김비밀&month=2026-12&status=김비밀") == "/api/orders/0/…?q=…&month=2026-12&status=…"
    known = {"customer_name"}
    assert compare_areas_text.shape('+  "customer_name": "김비밀 7,654,321",', known) == '+ "customer_name": "가 0",'
    assert compare_areas_text.shape('-  "kim": 3', known) == '- "a": 0'


def test_text_changed_on_purpose_is_left_out_on_both_sides():
    left_after = compare_areas_text.left_after
    old, new = "홈\n메뉴 관리\n주문 3건", "홈\n주문 3건"
    assert left_after(old, ("메뉴 .*",)) == left_after(new, ("메뉴 .*",)) == new
    assert left_after(new, ("주문",)) == new, "통째로 맞는 줄만 지운다"
    assert left_after(old, ()) == old
