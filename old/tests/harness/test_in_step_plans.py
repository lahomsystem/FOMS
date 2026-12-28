"""옮기기 전에 미리 넣어 둔 표와 합본, 표가 아닌 json 을 in_step.py 가 어떻게 보는지 본다."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests.support.moving_code import FILES, NEW, OLD, QUERIES
from tests.support.two_codes import FOLDER, SEEN, TABLE, TwoCodes
from tools.qa import in_step, move_code
from tools.qa.areas import OWNERS, SHARED, owners

HELPERS = "foms/helpers.py"
OTHER = "foms/areas/sample/money.py"
MANY = f"{OLD}:many → {NEW}:many"
MORE = ("count < LIMIT", "count <= LIMIT")

Said = pytest.CaptureFixture[str]


def table_of(name: str) -> str:
    """구역 폴더에 있는 다른 표의 경로."""
    return TABLE.replace("rows", name)


def moves(**new_files: list[str]) -> str:
    """새 파일마다 옮길 줄을 적은 표. ``service=`` 는 service.py 다."""
    listed = {f"foms/areas/sample/{name}.py": {"about": "표본.", "from": lines} for name, lines in new_files.items()}
    return json.dumps({"moves": listed}, ensure_ascii=False)


@pytest.fixture
def codes(tmp_path: Path) -> TwoCodes:
    """그대로 옮기고 장부까지 적은 저장소."""
    made = TwoCodes(tmp_path)
    made.move()
    return made


def test_redirected_name_that_differs_is_only_settled(tmp_path: Path, capsys: Said) -> None:
    """옮긴 것이 아니라 새 바탕의 것을 부르게 돌린 이름이다. 다시 옮기라고 하면 안 된다."""
    codes = TwoCodes(tmp_path, FILES | {"foms/core.py": "def won(n):\n    return f'{n:,}원'\n"}, {"keep_calling": {"foms.again:won": "foms.core:won"}})
    codes.move()
    assert codes.run() == 0
    codes.write("foms/core2.py", "def won(n):\n    return str(n) + '원'\n")
    codes.change(TABLE, "foms.core:won", "foms.core2:won")
    codes.change(NEW, "foms.core import", "foms.core2 import")
    codes.git("add", ".")
    capsys.readouterr()
    assert codes.run() == 1
    said = capsys.readouterr().out
    assert "새로 생긴 짝인데 옛것과 새것이 같지 않습니다(다름): foms/helpers.py:won → foms/core2.py:won" in said
    assert "in_step.py copy" not in said
    assert "in_step.py seen" in said


# 아직 옮기지 않은 표


def test_plans_come_before_the_code(tmp_path: Path, capsys: Said) -> None:
    codes = TwoCodes(tmp_path)
    codes.write(table_of("wrong"), moves(money=["foms/never.py:gone"]))
    codes.git("add", ".")
    assert codes.run() == 0
    assert f"아직 옛 코드에서 옮긴 것이 없어 보지 않은 구역: {FOLDER}" in capsys.readouterr().out


def test_new_code_without_a_ledger_is_told(tmp_path: Path, capsys: Said) -> None:
    codes = TwoCodes(tmp_path)
    assert move_code.main([str(tmp_path / TABLE), "--write"], tmp_path) == 0
    assert codes.gaps() == [FOLDER]
    assert codes.run() == 1
    assert f'in_step.py seen {FOLDER} --area "{SHARED}"' in capsys.readouterr().out
    assert codes.run("seen", FOLDER, "--area", SHARED) == 0
    assert codes.run() == 0


def test_folder_name_may_differ_from_the_new_code(tmp_path: Path, capsys: Said) -> None:
    codes = TwoCodes(tmp_path)
    codes.write("tools/qa/moves/plan-7/R7-j1.json", codes.read(TABLE))
    (tmp_path / TABLE).unlink()
    assert move_code.main([str(tmp_path / "tools/qa/moves/plan-7/R7-j1.json"), "--write"], tmp_path) == 0
    codes.git("add", ".")
    assert codes.run("seen", "plan-7", "--area", SHARED) == 0
    codes.change(HELPERS, "달러", "불")
    capsys.readouterr()
    assert codes.run() == 1
    assert "새 코드는 foms/areas/sample 에 있습니다" in capsys.readouterr().out


def test_core_tables_have_no_area(tmp_path: Path, capsys: Said) -> None:
    core = {"foms/core/money.py": {"about": "돈.", "from": [f"{HELPERS}:won"]}}
    codes = TwoCodes(tmp_path, table={"moves": core})
    assert move_code.main([str(tmp_path / TABLE), "--write"], tmp_path) == 0
    codes.git("add", ".")
    assert codes.run() == 1
    assert '--area "없음"' in capsys.readouterr().out
    assert codes.run("seen", FOLDER, "--area", "없음") == 0
    codes.change(HELPERS, "달러", "불")
    assert codes.run() == 0, "표에 없는 옛 코드는 보지 않는다"
    codes.change(HELPERS, "원'", "만원'")
    assert codes.gaps() == [f"{HELPERS}:won → foms/core/money.py:won"]


@pytest.mark.parametrize("target", ["foms/core/money.py", "foms/platform/money.py"])
def test_shared_code_is_not_an_area(tmp_path: Path, target: str, capsys: Said) -> None:
    codes = TwoCodes(tmp_path, table={"moves": {target: {"about": "돈.", "from": [f"{HELPERS}:won"]}}})
    assert move_code.main([str(tmp_path / TABLE), "--write"], tmp_path) == 0
    assert codes.run() == 1
    assert '--area "없음"' in capsys.readouterr().out


def test_area_can_be_changed(codes: TwoCodes, capsys: Said) -> None:
    assert codes.run("seen", FOLDER, "--area", "없음") == 0
    codes.change(HELPERS, "달러", "불")
    assert codes.run() == 0
    assert codes.run("seen", FOLDER, "--area", SHARED) == 0
    codes.change(HELPERS, "불", "달러")
    assert codes.gaps() == [HELPERS]
    before = codes.read(SEEN)
    capsys.readouterr()
    assert codes.run("seen", FOLDER, "--area", "없는 구역") == 1
    assert "그런 구역이 없습니다: 없는 구역" in capsys.readouterr().out
    assert codes.read(SEEN) == before


def test_waiting_names_may_change(tmp_path: Path) -> None:
    codes = TwoCodes(tmp_path)
    codes.write(table_of("later"), moves(money=[f"{HELPERS}:dollar"]))
    codes.move()
    codes.change(HELPERS, "달러", "불")
    assert codes.run() == 0, "옮길 때 그때의 옛 코드를 가져간다"
    codes.change(HELPERS, "원'", "만원'")
    assert codes.gaps() == [HELPERS]


def test_table_moved_in_part(tmp_path: Path, capsys: Said) -> None:
    codes = TwoCodes(tmp_path, table={"moves": json.loads(moves(service=[f"{OLD}:*"], money=[f"{HELPERS}:won"]))["moves"]})
    whole = codes.read(TABLE)
    codes.write(TABLE, moves(service=[f"{OLD}:*"]))
    assert move_code.main([str(tmp_path / TABLE), "--write"], tmp_path) == 0
    codes.write(TABLE, whole)
    codes.git("add", ".")
    assert codes.run("seen", FOLDER, "--area", SHARED) == 0
    codes.change(HELPERS, "원'", "만원'")
    assert codes.run() == 0, "아직 옮기지 않은 won 은 기다린다"
    codes.change(OLD, *MORE)
    assert codes.gaps() == [MANY]
    assert codes.run("copy", TABLE) == 0
    codes.write(OTHER, "def won(n):\n    return f'{n:,}만원'\n")
    capsys.readouterr()
    assert codes.gaps() == ["rows"]
    assert codes.run() == 1
    assert f"아직 장부에 없습니다: {OTHER}" in capsys.readouterr().out
    assert codes.run("seen", TABLE) == 0
    assert codes.run() == 0


def test_newly_moved_table_is_told(codes: TwoCodes, capsys: Said) -> None:
    codes.write(table_of("later"), moves(money=[f"{HELPERS}:dollar"]))
    codes.write(OTHER, "def dollar(n):\n    return f'{n:,}달러'\n")
    assert codes.gaps() == ["later"]
    codes.run()
    assert f'in_step.py seen {FOLDER} "later"' in capsys.readouterr().out
    assert codes.run("seen", FOLDER, "later") == 0
    assert codes.run() == 0


def test_lost_new_file_is_told(codes: TwoCodes, capsys: Said) -> None:
    (codes.root / NEW).unlink()
    assert codes.gaps() == [NEW]
    codes.run()
    assert f"새 파일이 없어졌습니다: {NEW}" in capsys.readouterr().out


def test_copy_refuses_a_waiting_table(codes: TwoCodes, capsys: Said) -> None:
    codes.write(table_of("later"), moves(money=[f"{HELPERS}:dollar"]))
    assert codes.run("copy", table_of("later")) == 1
    assert "move_code.py" in capsys.readouterr().out
    assert not (codes.root / OTHER).exists()


def test_name_dropped_from_a_waiting_table(tmp_path: Path) -> None:
    codes = TwoCodes(tmp_path)
    codes.write(table_of("later"), moves(money=[f"{HELPERS}:dollar"]))
    codes.move()
    (codes.root / table_of("later")).unlink()
    assert codes.gaps() == [HELPERS]


# 합본


def test_combined_table_is_not_counted_twice(codes: TwoCodes) -> None:
    codes.write(table_of("all"), moves(service=[f"{OLD}:*"], money=[f"{HELPERS}:dollar"]))
    assert codes.run() == 0
    codes.change(OLD, *MORE)
    assert codes.gaps() == [MANY]
    assert codes.run("copy", TABLE) == 0
    assert codes.run() == 0
    assert list(json.loads(codes.read(SEEN))["tables"]) == ["rows"]


def test_shared_line_is_told_once_and_settled_together(tmp_path: Path) -> None:
    names = {"service": [f"{OLD}:LIMIT", f"{OLD}:many"], "queries": [f"{OLD}:label"]}
    codes = TwoCodes(tmp_path, table={"moves": json.loads(moves(**names))["moves"]})
    codes.write(table_of("more"), moves(queries=[f"{OLD}:label"], money=[f"{HELPERS}:dollar"]))
    for table in (TABLE, table_of("more")):
        move_code.main([str(tmp_path / table), "--write"], tmp_path)
    codes.git("add", ".")
    assert codes.run("seen", FOLDER, "--area", SHARED) == 0
    assert list(json.loads(codes.read(SEEN))["tables"]) == ["more", "rows"]
    codes.change(OLD, '" 받음"', '" 받았음"')
    assert codes.gaps() == [f"{OLD}:label → {QUERIES}:label"]
    assert codes.run("copy", TABLE) == 0
    assert codes.run() == 0


# 표가 아닌 json


@pytest.mark.parametrize("name", ["borrowed", "rows.by_hand", "seen"])
def test_other_json_is_not_a_table(codes: TwoCodes, name: str) -> None:
    if name == "borrowed":
        codes.write(table_of(name), '[{"from": "foms/old.py:many"}]')
    if name == "rows.by_hand":
        codes.write(table_of(name), '{"many": {"why": "표로 바꿨다", "test": "tests/test_rows.py"}}')
    assert codes.run() == 0
    assert codes.run("seen", table_of(name)) == 1
    assert codes.run("copy", table_of(name)) == 1
    assert list(json.loads(codes.read(SEEN))["tables"]) == ["rows"]


def test_folder_with_only_borrowed_names(tmp_path: Path, capsys: Said) -> None:
    codes = TwoCodes(tmp_path)
    (tmp_path / TABLE).unlink()
    codes.write(table_of("borrowed"), "{}")
    assert codes.run() == 0
    assert FOLDER not in capsys.readouterr().out
    assert in_step.look(tmp_path) == {}


# 주인 표


def test_shared_file_is_watched_by_every_owner(tmp_path: Path, capsys: Said) -> None:
    codes = TwoCodes(tmp_path)
    codes.write(OWNERS, f"파일\t구역\t새 폴더\t메모\n{HELPERS}\t알림\tnotify\t\n{HELPERS}\t{SHARED}\tcore\t\n")
    codes.move()
    codes.change(HELPERS, "달러", "불")
    assert codes.gaps() == [HELPERS], "둘째로 적힌 구역에서도 본다"
    # 주인 표는 한 번만 읽어 둔다. 표를 고친 다음 실행은 새 프로그램이다.
    codes.write(OWNERS, f"파일\t구역\t새 폴더\t메모\n{HELPERS}\t알림\tnotify\t\n")
    owners.cache_clear()
    capsys.readouterr()
    assert codes.run() == 1
    assert f"옛 파일이 '{SHARED}' 구역에서 빠졌습니다: {HELPERS}" in capsys.readouterr().out
    assert codes.run("seen", FOLDER) == 0
    assert codes.run() == 0
