"""새벽 견주기: 다른 것을 찾아내는지, 자료 · 바깥 · 로그를 건드리지 않는지. PostgreSQL 은 tests/postgres/test_night_compare_pg.py."""
from __future__ import annotations

import io
import json
import os
import re
import subprocess
import sys
import tempfile
import zipfile
from collections import Counter
from pathlib import Path

import pytest
from flask import Flask, jsonify, request

from foms.platform import area_switch
from tests.support import night_compare_checks
from tools.cron import compare_areas, compare_areas_child, compare_areas_text, nightly
from tools.qa.before_after import clean

ROOT = Path(__file__).resolve().parents[2]
SLEEPER = """
import pathlib, sys, time
sys.path.insert(0, ".")
from tools.cron.compare_areas_child import save
place, side = pathlib.Path(sys.argv[1], sys.argv[3]), sys.argv[2]
if side == "old":
    save(place / "plan.json", {"whole": True, "visits": [["관리자", "/a"], ["관리자", "/b"]]})
save(place / f"{side}_0.json", {"code": 200, "body": "", "to": "", "wrote": False})
time.sleep(600)
"""
#: 첫 구역은 세 쪽이 모두 다 보고, 둘째 구역을 보다가 까닭을 남기지 못하고 죽는다.
#: 서로 기다리지 않으면 먼저 죽은 하나 때문에 나머지가 다 적기 전에 끊긴다.
DIES = """
import pathlib, sys, time
sys.path.insert(0, ".")
from tools.cron.compare_areas_child import save
first, side = pathlib.Path(sys.argv[1], sys.argv[3].split(",")[0]), sys.argv[2]
save(first / "plan.json", {"whole": True, "visits": [["관리자", "/a"]]})
save(first / f"{side}_0.json", {"code": 200, "body": "", "to": "", "wrote": False})
save(first / f"{side}.done.json", 0)
while len(list(first.glob("*.done.written"))) < 3:
    time.sleep(0.01)
raise SystemExit(7)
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
    [("records, settlement records", (["records", "settlement"], [])), ("all", ([], ["completion", "settlement"])),
     ("settlement,all", (["settlement"], ["completion"]))],
)
def test_all_adds_every_other_area_with_a_list(monkeypatch, asked, chosen) -> None:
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
pathlib.Path(sys.argv[1], sys.argv[2] + ".error").write_text(repr(said))
raise SystemExit(1)""")
    monkeypatch.setenv("FOMS_MY_TASKS", "cron")
    monkeypatch.setenv("WEB__FOMS_MY_TASKS", "web")
    monkeypatch.setenv("WEB__CHANNEL_WAM_ENABLED", "1")
    before = dict(os.environ)
    assert compare_areas.main() == 1
    assert capsys.readouterr().out == (
        "웹 서버의 기능 스위치 2개를 함께 씀\n모두 볼 구역 1개 · 하룻밤에 40번씩 나눠 볼 구역 0개\n"
        "미리 견주기 completion: 견주지 못함 (['web', '1', []])\n"
        "미리 견주기 모음: 비교 0 · 같음 0() · 본 만큼 같음 0() · 열린 것 없음 0() · 다름 0() · 다 못 봄 0() · 견주지 못함 1(completion)\n")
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
    said = capsys.readouterr().out
    assert said.startswith("웹 서버의 기능 스위치를 받지 못해, 꺼진 화면끼리 견줌\n") and "\n미리 견주기 completion: " in said
    assert "\n미리 견주기 모음(스위치 없이): " in said


def test_a_child_that_never_ends_is_cut_off(monkeypatch, capsys, child) -> None:
    child(SLEEPER)
    monkeypatch.setattr(compare_areas, "GRACE", 2.0)
    assert compare_areas.main(budget=3.0) == 0
    assert "비교 1 · 다름 0 · 그사이 바뀜 0 · 못 봄 1 · 저장하려 함 0\n" in capsys.readouterr().out


def test_a_broken_child_fails_the_step(capsys, child) -> None:
    child("import pathlib, sys\npathlib.Path(sys.argv[1], sys.argv[2] + '.error').write_text('KeyError x.py:3')\nraise SystemExit(1)")
    assert compare_areas.main() == 1
    assert "미리 견주기 completion: 견주지 못함 (KeyError x.py:3)\n" in capsys.readouterr().out


def test_what_was_seen_before_a_child_died_still_counts(monkeypatch, capsys, child) -> None:
    child(DIES)
    monkeypatch.setenv(compare_areas.AREAS_ENV, "completion,records")
    assert compare_areas.main() == 1
    said = capsys.readouterr().out
    assert "미리 견주기 completion: 비교 1 · 다름 0 · 그사이 바뀜 0 · 못 봄 0 · 저장하려 함 0\n" in said
    assert "미리 견주기 records: 견주지 못함 (종료 코드 7)\n" in said


def test_every_area_is_looked_at_once_and_the_time_is_shared(monkeypatch, capsys) -> None:
    areas, given = [f"area_{number}" for number in range(40)], []
    monkeypatch.setenv(compare_areas.AREAS_ENV, ",".join(areas))
    monkeypatch.setattr(compare_areas, "compare", lambda some, _, seconds: given.append((some, seconds)) or {area: opened_once() for area in some})
    assert compare_areas.main(budget=4000.0) == 0
    assert sorted(area for some, _ in given for area in some) == sorted(areas)
    assert all(len(some) <= compare_areas.BUNDLE for some, _ in given)
    assert [round(seconds, -1) for _, seconds in given] == [1000, 1330, 2000, 4000]  # 가짜는 시간을 쓰지 않아 남은 것을 다음이 받는다
    assert "같음 40(" in capsys.readouterr().out


def opened_once(**found: object) -> compare_areas.Tally:
    return compare_areas.Tally(roles={"관리자": Counter(열림=1)}, **found)


def test_a_named_area_comes_first_and_is_seen_whole(monkeypatch) -> None:
    given = []
    monkeypatch.setattr(compare_areas, "area_names", lambda: ["board", "completion", "records"])
    monkeypatch.setenv(compare_areas.AREAS_ENV, "completion,all")
    monkeypatch.setattr(compare_areas, "compare", lambda *asked: given.append(asked) or {area: compare_areas.Tally() for area in asked[0]})
    assert compare_areas.main(budget=600.0) == 0
    assert [(some, most, round(seconds)) for some, most, seconds in given] == [(["completion"], 0, 600), (["board", "records"], compare_areas.A_NIGHT, 600)]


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


@pytest.fixture()
def pages(tmp_path, monkeypatch):
    """`pages(답, 구역, …)` 은 앱 없이 그 답만 돌려주는 자식을 차례로 돌린다. 답은 `답(쪽, 주소)`. 연 주소를 쪽마다 모아 준다."""
    opened: dict[str, list[str]] = {}

    def run(answer, areas: list[str], until: float = 1e9, clock=lambda: 0.0) -> dict[str, list[str]]:
        monkeypatch.setattr(compare_areas_child, "ready_app", lambda: None)
        monkeypatch.setattr(compare_areas_child, "take_side", lambda *_: None)
        for area in areas:
            (tmp_path / area).mkdir()
        for side in compare_areas.SIDES:
            def ask(_browser, _role, path, side=side):
                opened.setdefault(side, []).append(path)
                return {"code": 200, "body": answer(side, path), "to": "", "wrote": False}

            monkeypatch.setattr(compare_areas_child.Browser, "ask", ask)
            compare_areas_child.visit_all(tmp_path, side, areas, 0, until, now=clock if side == "old" else lambda: 0.0)
        return opened

    monkeypatch.setattr(compare_areas_child, "make_plan", lambda _app, area, _most: {
        "switches": {}, "people": {}, "whole": True, "visits": [["관리자", f"/{area}/{n}"] for n in range(5)]})
    return run


def test_stops_opening_when_time_is_up(tmp_path, pages) -> None:
    clock = iter(range(100))
    pages(lambda *_: "", ["completion"], until=6, clock=lambda: next(clock))
    found = compare_areas.collect(tmp_path / "completion")
    assert (found.seen, found.missed) == (3, 2)


def test_opens_the_old_side_again_only_where_the_answers_differ(tmp_path, pages) -> None:
    opened = pages(lambda side, path: side if path.endswith("3") else "같은 글", ["completion"])
    assert opened["old"] == opened["new"] == [f"/completion/{n}" for n in range(5)]
    assert opened["again"] == ["/completion/3"]
    found = compare_areas.collect(tmp_path / "completion")
    assert (found.seen, found.wrong, found.moved, found.missed) == (5, 1, 0, 0)


def test_one_broken_area_does_not_stop_the_next(tmp_path, monkeypatch, pages) -> None:
    plan = compare_areas_child.make_plan
    monkeypatch.setattr(compare_areas_child, "make_plan", lambda *asked: {}["없음"] if asked[1] == "records" else plan(*asked))
    pages(lambda *_: "", ["records", "completion"])
    with pytest.raises(compare_areas.Broken, match="KeyError"):
        compare_areas.collect(tmp_path / "records")
    assert compare_areas.collect(tmp_path / "completion").seen == 5


def test_waits_for_the_side_ahead(tmp_path, monkeypatch) -> None:
    wanted, ended, naps = tmp_path / "old_0.json", tmp_path / "ended", []
    later = lambda _seconds: naps.append(1) or len(naps) == 3 and compare_areas_child.save(wanted, {})  # noqa: E731
    monkeypatch.setattr(compare_areas_child.time, "sleep", later)
    assert compare_areas_child.came(wanted, ended, 1.0, lambda: 0.0) and len(naps) == 3
    wanted.with_suffix(".written").unlink()
    assert not compare_areas_child.came(wanted, ended, 1.0, lambda: 1.0)
    ended.touch()
    assert not compare_areas_child.came(wanted, ended, 1.0, lambda: 0.0)


def test_half_written_answer_is_no_answer(tmp_path) -> None:
    answer = tmp_path / "new_0.json"
    answer.write_text('{"code": 2', encoding="utf-8")
    assert compare_areas._read(answer) is None
    compare_areas_child.save(answer, {"code": 200})
    assert compare_areas._read(answer) == {"code": 200}


def test_tells_the_others_only_after_writing(tmp_path, monkeypatch) -> None:
    """윈도우에서는 이름을 막 받은 파일이 잠깐 열리지 않는다. 이름을 바꿔 건네면 기다리던 쪽이 가끔 오류로 끝난다."""
    answer, seen, touch = tmp_path / "old_0.json", [], Path.touch
    monkeypatch.setattr(Path, "replace", lambda *_: pytest.fail("이름을 바꿔 건넴"))
    monkeypatch.setattr(Path, "touch", lambda path: seen.append(answer.read_text(encoding="utf-8")) or touch(path))
    compare_areas_child.save(answer, [1, 2])
    assert seen == ["[1, 2]"]


@pytest.mark.parametrize(("old", "new", "again", "differs", "moved"), [
    ("a", "a", None, 0, 0), ("a", "b", "b", 0, 1), ("a", "b", "a", 1, 0), ("a", "b", "c", 1, 0),
])
def test_differs_only_from_both_old_answers(old, new, again, differs, moved) -> None:
    tally = compare_areas.Tally()
    tally.add(compare_areas.Seen("관리자", "/", *(body and {"code": 200, "body": body, "wrote": False} for body in (old, new, again))))
    assert (tally.wrong, tally.moved) == (differs, moved)


def test_a_downloaded_sheet_is_compared_by_what_is_inside() -> None:
    def sheet(cell: str, made: str) -> str:
        kept = io.BytesIO()
        with zipfile.ZipFile(kept, "w") as packed:
            packed.writestr("xl/worksheets/sheet1.xml", cell)
            packed.writestr("docProps/core.xml", made)
        return compare_areas_child.readable(kept.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

    assert sheet("10", "1월 2일") == sheet("10", "1월 3일") != sheet("11", "1월 2일")
    assert compare_areas_child.readable(b"\x89PNG\x00", "image/png") != compare_areas_child.readable(b"\x89PNG\x01", "image/png")
    assert compare_areas_child.readable("글".encode(), "application/json") == "글"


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
        visits = compare_areas_child.in_turn(paths, ["관리자", "매니저"], day, 0)
        assert len(set(visits)) == 20
        nights.append(set(visits[:5]))
    assert set.union(*nights) == set(compare_areas_child.in_turn(paths, ["관리자", "매니저"], 0, 0))


def test_every_role_opens_every_address_once_when_the_nights_come_round() -> None:
    paths, roles = [f"/{n}" for n in range(10)], ["관리자", "매니저", "영업팀", "뷰어"]
    nights = [compare_areas_child.in_turn(paths, roles, day, 12) for day in range(700, 704)]
    assert sorted(visit for visits in nights for visit in visits) == sorted((role, path) for role in roles for path in paths)
    assert all(len(visits) == 10 and len({role for role, _ in visits}) == 4 for visits in nights)
    assert compare_areas_child.in_turn([], roles, 700, 12) == []


@pytest.mark.parametrize(("found", "kind"), [
    ({}, "같음"), ({"whole": False}, "본 만큼 같음"), ({"missed": 1}, "다 못 봄"), ({"whole": False, "wrong": 1, "missed": 1}, "다름"),
])
def test_an_area_seen_in_part_is_not_called_the_same(found, kind) -> None:
    assert opened_once(**found).kind == kind


@pytest.mark.parametrize(("code", "to", "kind"), [
    (200, "", "같음"), (302, "https://files.example/photo.jpg?X-Amz-Date=", "같음"),
    (302, "/login", "열린 것 없음"), (405, "", "열린 것 없음"), (500, "", "열린 것 없음"),
])
def test_an_area_where_nothing_opened_is_not_called_the_same(code, to, kind) -> None:
    answer = {"code": code, "body": "", "to": to, "wrote": False}
    found = compare_areas.Tally()
    found.add(compare_areas.Seen("관리자", "/files/1", answer, answer))
    assert found.kind == kind


def test_a_question_goes_out_with_its_body() -> None:
    app = Flask(__name__)
    app.secret_key = "test"
    app.add_url_rule("/ask", view_func=lambda: jsonify(heard=request.get_json()), methods=["POST"])
    browser = compare_areas_child.Browser(app, {"관리자": {"user_id": 1}})
    assert json.loads(browser.ask("관리자", 'POST /ask {"order_ids": [3]}')["body"]) == {"heard": {"order_ids": [3]}}
    assert browser.ask("관리자", "/ask")["code"] == 405


def test_the_signature_of_a_stored_file_is_left_out() -> None:
    address = "https://files.example/photo.jpg?X-Amz-Credential=key%2F{0}%2Fauto&amp;X-Amz-Date={0}T0102&X-Amz-Expires=3600&X-Amz-Signature=a{0}"
    first, second = (clean(f'{{"url": "{address.format(day)}"}}', "https://localhost") for day in (20270101, 20270102))
    assert first == second and "X-Amz-Expires=3600" in first and first.endswith('"}')


def test_lines_that_only_changed_places_are_a_difference(tmp_path, pages, capsys) -> None:
    pages(lambda side, _: "가\n나" if side != "new" else "나\n가", ["completion"])
    compare_areas.tell("completion", tmp_path / "completion", "")
    assert "다름 관리자 200 -> 200 · 줄 차례 · /completion/0\n" in capsys.readouterr().out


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


def test_a_cell_that_changes_every_time_is_left_out_of_a_json_answer():
    ticking = (r'\s*"age_seconds": \d+,?',)
    was, now, other = (compare_areas_text.left_after(json.dumps({"success": True, "rows": [{"name": name, "age_seconds": age}]}), ticking)
                       for name, age in (("일꾼", 3), ("일꾼", 70), ("딴 일꾼", 3)))
    assert compare_areas_text.changed_lines(was, now) == []
    assert compare_areas_text.changed_lines(was, other) == ['-   "name": "일꾼",', '+   "name": "딴 일꾼",']
