# smoke-select: repo-guard
"""옮기는 도구는 원문을 글자 그대로 옮기고, 풀지 못한 것이 하나라도 있으면 만들지 않는다."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from tests.support.moving_code import FILES, NEW, OLD, QUERIES, build
from tools.qa import move_code


def move(root: Path, table: Path, *flags: str) -> int:
    return move_code.main([str(table), *flags], root)


def moved(root: Path, old: str, table: dict[str, object] | None = None) -> str:
    """옛 파일 하나를 옮긴 글."""
    assert move(root, build(root, {**FILES, OLD: old}, table), "--write") == 0
    return (root / NEW).read_text(encoding="utf-8")


def test_only_shows_until_told_to_write(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    table = build(tmp_path)
    assert move(tmp_path, table, "--show") == 0
    assert "def many(count, least=1):" in capsys.readouterr().out
    assert not (tmp_path / NEW).exists()


def test_words_move_as_they_are(tmp_path: Path) -> None:
    assert move(tmp_path, build(tmp_path), "--write") == 0
    text = (tmp_path / NEW).read_text(encoding="utf-8")
    old = FILES[OLD]
    assert text.startswith('"""표본의 셈."""\n')
    assert text.endswith(old[old.index("# 위에 붙은 주석"):])
    assert "#: 한 번에 보일 주문 수\nLIMIT = 30\n" in text


def test_moved_file_runs(tmp_path: Path) -> None:
    assert move(tmp_path, build(tmp_path, table={"lift_imports": True}), "--write") == 0
    call = "from foms.areas.sample.service import many, saved; print(many(29), many(30), saved(1000) == __import__('foms.old').old.saved(1000))"
    done = subprocess.run([sys.executable, "-X", "utf8", "-c", call], cwd=tmp_path, capture_output=True, text=True, encoding="utf-8", check=False)
    assert done.stdout.split() == ["True", "False", "True"], done.stderr


def test_line_endings_follow_the_old_file(tmp_path: Path) -> None:
    assert move(tmp_path, build(tmp_path, ending="\r\n"), "--write") == 0
    raw = (tmp_path / NEW).read_bytes()
    assert raw.count(b"\r\n") == raw.count(b"\n") > 20
    assert "원 단위로 적는다".encode() in raw


def test_never_covers_a_file_unless_forced(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    table = build(tmp_path, {**FILES, NEW: "MINE = 1\n"})
    assert move(tmp_path, table, "--write") == 1
    assert "덮지 않음" in capsys.readouterr().out
    assert (tmp_path / NEW).read_text(encoding="utf-8") == "MINE = 1\n"
    assert move(tmp_path, table, "--write", "--force") == 0
    assert "def many" in (tmp_path / NEW).read_text(encoding="utf-8")


def test_lifts_imports_and_drops_decorators_when_told(tmp_path: Path) -> None:
    text = moved(tmp_path, FILES[OLD], {"lift_imports": True, "drop_decorators": ["checked"]})
    assert "from foms.helpers import dollar\n" in text.split("def ")[0]
    assert "    from foms.helpers" not in text
    assert "checked" not in text
    assert "# 위에 붙은 주석도 따라온다\ndef many" in text


def test_calls_the_place_the_table_says(tmp_path: Path) -> None:
    text = moved(tmp_path, FILES[OLD], {"keep_calling": {"foms.again:won": "foms.helpers:won"}})
    assert "from foms.helpers import won\n" in text
    assert "foms.again" not in text


def test_new_files_call_each_other_and_the_rest_stays(tmp_path: Path) -> None:
    moves = {NEW: {"about": "", "from": [f"{OLD}:saved"]}, QUERIES: {"about": "", "from": [f"{OLD}:label as price_label"]}}
    assert move(tmp_path, build(tmp_path, table={"moves": moves}), "--write") == 0
    service = (tmp_path / NEW).read_text(encoding="utf-8")
    assert "from foms.areas.sample.queries import price_label\n" in service
    assert "json.dumps([price_label(row), dollar(row)])" in service
    assert "def price_label(price):" in (tmp_path / QUERIES).read_text(encoding="utf-8")


def test_a_name_left_behind_is_called_and_told(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    moves = {NEW: {"about": "", "from": [f"{OLD}:many"]}}
    assert move(tmp_path, build(tmp_path, table={"moves": moves}), "--write") == 0
    assert "from foms.old import LIMIT\n" in (tmp_path / NEW).read_text(encoding="utf-8")
    assert "아직 옛 자리에서 부름: foms/old.py:LIMIT" in capsys.readouterr().out


def test_dotted_imports_become_full_names(tmp_path: Path) -> None:
    assert "from foms.helpers import won\n" in moved(tmp_path, "from .helpers import won\n\n\ndef a(n):\n    return won(n)\n")


STOPS = {
    "어디서 온 이름인지 모름": "def a():\n    return nobody()\n",
    "함께 만드는 이름은 함께": "A, B = 1, 2\n",
    "점으로 시작하는 import": "def a():\n    try:\n        from .helpers import won\n    except ImportError:\n        return 0\n    return won(1)\n",
}


@pytest.mark.parametrize("why", STOPS)
def test_stops_when_something_is_unsolved(tmp_path: Path, why: str, capsys: pytest.CaptureFixture[str]) -> None:
    name = "A" if why.startswith("함께") else "a"
    table = build(tmp_path, {**FILES, OLD: STOPS[why]}, {"moves": {NEW: {"about": "", "from": [f"{OLD}:{name}"]}}})
    assert move(tmp_path, table, "--write") == 1
    assert why in capsys.readouterr().out
    assert not (tmp_path / NEW).exists()


def test_stops_when_new_files_call_in_a_circle(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    old = "def a():\n    return b()\n\n\ndef b():\n    return a()\n"
    moves = {NEW: {"about": "", "from": [f"{OLD}:a"]}, QUERIES: {"about": "", "from": [f"{OLD}:b"]}}
    assert move(tmp_path, build(tmp_path, {OLD: old}, {"moves": moves}), "--write") == 1
    assert "돌고 도는 import" in capsys.readouterr().out


def test_stops_when_one_name_means_two_things(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    files = {OLD: "from foms.helpers import won\n\n\ndef a():\n    return won(1)\n",
             "foms/other.py": "from foms.helpers import dollar as won\n\n\ndef b():\n    return won(1)\n"}
    moves = {NEW: {"about": "", "from": [f"{OLD}:a", "foms/other.py:b"]}}
    assert move(tmp_path, build(tmp_path, {**FILES, **files}, {"moves": moves}), "--write") == 1
    assert "두 가지를 가리킴" in capsys.readouterr().out


@pytest.mark.parametrize(("table", "why"), [
    ({"moves": {NEW: {"from": [f"{OLD}:ghost"]}}}, "없는 이름"),
    ({"moves": {NEW: {"from": ["foms/ghost.py:*"]}}}, "옛 파일이 없음"),
    ({"moves": {NEW: {"from": [f"{OLD}:many", f"{OLD}:*"]}}}, "두 번 적은"),
    ({"moves": {NEW: {"from": [f"{OLD}:many", f"{OLD}:label as many"]}}}, "새 자리가 겹침"),
    ({"lift_import": True}, "모르는 칸"),
    ({"moves": {NEW: {}}}, "표를 읽지 못했습니다"),
])
def test_wrong_tables_are_refused(tmp_path: Path, table: dict[str, object], why: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert move(tmp_path, build(tmp_path, table=table), "--write") == 1
    assert why in capsys.readouterr().out
