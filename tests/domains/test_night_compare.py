"""새벽 견주기: 다른 것을 찾아내는지, 자료 · 바깥 · 로그를 건드리지 않는지. PostgreSQL 은 tests/postgres/test_night_compare_pg.py."""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pytest

from foms.platform import area_switch
from tests.support import night_compare_checks
from tools.cron import compare_areas, compare_areas_child, compare_areas_text

ROOT = Path(__file__).resolve().parents[2]
SLEEPER = """
import json, pathlib, sys, time
folder, side = pathlib.Path(sys.argv[1]), sys.argv[2]
(folder / "plan.json").write_text(json.dumps({"visits": [["관리자", "/a"], ["관리자", "/b"]]}), encoding="utf-8")
(folder / f"{side}_0.json").write_text(json.dumps({"code": 200, "body": "", "to": "", "wrote": False}), encoding="utf-8")
time.sleep(600)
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


def test_a_child_that_never_ends_is_cut_off(monkeypatch, capsys, child) -> None:
    child(SLEEPER)
    monkeypatch.setattr(compare_areas, "GRACE", 2.0)
    assert compare_areas.main(budget=3.0) == 0
    assert "비교 1 · 다름 0 · 그사이 바뀜 0 · 못 봄 1 · 저장하려 함 0\n" in capsys.readouterr().out


def test_a_broken_child_fails_the_step(capsys, child) -> None:
    child("import pathlib, sys\npathlib.Path(sys.argv[1], 'old.error').write_text('KeyError x.py:3')\nraise SystemExit(1)")
    assert compare_areas.main() == 1
    assert "미리 견주기 completion: 견주지 못함 (KeyError x.py:3)\n" in capsys.readouterr().out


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


def test_only_what_people_see_is_compared() -> None:
    html = ("<head><title>x</title></head><script src='a.123.js'>hidden()</script><p>손님 <b>김비밀</b></p>"
            "<input value='3'><input type='hidden' value='token'>")
    assert compare_areas_text.seen_text(html) == "손님 김비밀\n[3]"


def test_logged_shapes_hide_the_data() -> None:
    assert compare_areas_text.masked("/api/orders/123/%EA%B9%80?q=김비밀&month=2026-12&status=김비밀") == "/api/orders/0/…?q=…&month=2026-12&status=…"
    known = {"customer_name"}
    assert compare_areas_text.shape('+  "customer_name": "김비밀 7,654,321",', known) == '+ "customer_name": "가 0",'
    assert compare_areas_text.shape('-  "kim": 3', known) == '- "a": 0'
