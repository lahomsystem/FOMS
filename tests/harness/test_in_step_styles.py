"""옛 CSS 에 있는 규칙이 새 CSS 에서 빠지면 in_step.py 가 알아채는지 본다."""
from __future__ import annotations

from pathlib import Path

import pytest

from tests.support.moving_code import FILES, MOVES
from tests.support.two_codes import FOLDER, SEEN, TwoCodes
from tools.qa.areas import SHARED
from tools.qa.in_step_ledger import MOVES as MOVES_AT

OLD_CSS, NEW_CSS = "static/css/old.css", "frontend/sample/css/page.css"
ROW, CELL = ".row { color: red; }\n", "@media print { .cell { color: blue; } }\n"
UNTOLD = "static/css/untold.css"
ADDED = ".added { color: green; }\n"

Said = pytest.CaptureFixture[str]


@pytest.fixture
def styles(tmp_path: Path) -> TwoCodes:
    # 표는 앞의 두 줄만 가리킨다. 그 뒤에 더한 규칙도 잡혀야 한다.
    moves = {**MOVES, NEW_CSS: {"from": [f"{OLD_CSS}:1-2"]}}
    made = TwoCodes(tmp_path, {**FILES, OLD_CSS: ROW + CELL}, {"moves": moves})
    made.write(NEW_CSS, ROW + CELL)
    made.move()
    assert made.run() == 0
    assert '"styles"' not in made.read(SEEN), "빠진 규칙이 없으면 장부에 칸을 만들지 않는다"
    return made


def test_rule_left_out_of_the_new_sheet_is_found(styles: TwoCodes, capsys: Said) -> None:
    styles.write(NEW_CSS, ROW)
    assert styles.gaps() == [OLD_CSS]
    capsys.readouterr()
    assert styles.run() == 1
    said = capsys.readouterr().out
    assert f"{OLD_CSS}:2  @media print .cell {{ color:blue }}" in said
    assert NEW_CSS in said
    assert f'seen {FOLDER} "{OLD_CSS}"' in said


def test_rule_added_to_the_old_sheet_is_found_until_it_is_moved(styles: TwoCodes, capsys: Said) -> None:
    styles.write(OLD_CSS, ADDED + ROW + CELL)
    assert styles.run() == 1
    assert f"{OLD_CSS}:1  .added {{ color:green }}" in capsys.readouterr().out
    styles.write(NEW_CSS, ROW + CELL + ADDED)
    styles.run("seen", FOLDER, OLD_CSS)
    assert "새 CSS 에는 없는 규칙" not in capsys.readouterr().out
    assert styles.run() == 0


@pytest.mark.parametrize("names", [(), (OLD_CSS,)], ids=["구역 모두", "옛 파일 하나"])
def test_rule_left_out_on_purpose_is_shown_once_and_listed(styles: TwoCodes, capsys: Said, names: tuple[str, ...]) -> None:
    styles.write(OLD_CSS, ROW + CELL + ADDED)
    capsys.readouterr()
    assert styles.run("seen", FOLDER, *names) == 0
    said = capsys.readouterr().out
    assert "일부러 뺀 것이면 그대로 두십시오" in said
    assert f"{OLD_CSS}:3  .added {{ color:green }}" in said
    assert '"|.added"' in styles.read(SEEN)
    assert styles.run() == 0
    capsys.readouterr()
    assert styles.run("seen", FOLDER) == 0
    assert ".added" not in capsys.readouterr().out, "이미 장부에 적은 규칙은 되풀이해 보여 주지 않는다"


def test_changed_declaration_is_found_even_if_the_rule_is_listed(styles: TwoCodes, capsys: Said) -> None:
    styles.write(OLD_CSS, ROW + CELL + ADDED)
    assert styles.run("seen", FOLDER) == 0
    styles.change(OLD_CSS, "green", "black")
    capsys.readouterr()
    assert styles.run() == 1
    assert ".added { color:black }" in capsys.readouterr().out
    styles.change(OLD_CSS, "black", "green")
    styles.change(OLD_CSS, "red", "pink")
    assert styles.run() == 1
    said = capsys.readouterr().out
    assert ".row { color:pink }" in said
    assert ".added" not in said


def test_only_five_rules_are_shown_at_a_time(styles: TwoCodes, capsys: Said) -> None:
    styles.write(OLD_CSS, ROW + CELL + "".join(f".more{number} {{ color: red; }}\n" for number in range(7)))
    capsys.readouterr()
    assert styles.run() == 1
    said = capsys.readouterr().out
    assert ".more4 " in said
    assert ".more5 " not in said
    assert "그 밖에 2개" in said


def test_sheet_still_being_moved_is_passed_over(styles: TwoCodes) -> None:
    """마저 옮길 새 파일이 생기면 그때 한꺼번에 본다."""
    later = "frontend/sample/css/later.css"
    styles.change(f"tools/qa/moves/{FOLDER}/rows.json", f'"{NEW_CSS}"', f'"{later}": {{"from": ["{OLD_CSS}:3"]}}, "{NEW_CSS}"')
    styles.write(OLD_CSS, ROW + CELL + ADDED)
    assert styles.run("seen", FOLDER) == 0
    assert '"styles"' not in styles.read(SEEN)
    styles.write(later, ".wrong { color: green; }\n")
    assert OLD_CSS in styles.gaps()


def test_unreadable_sheet_is_told(styles: TwoCodes, capsys: Said) -> None:
    styles.write(NEW_CSS, ROW + "@media print { .cell {")
    assert styles.gaps() == ["CSS"]
    capsys.readouterr()
    assert styles.run("seen", FOLDER) == 1
    assert "CSS 를 읽지 못해" in capsys.readouterr().out

def _without_a_table(tmp_path: Path, new: str) -> TwoCodes:
    """표에 적지 않은 옛 CSS 가 있는 저장소."""
    made = TwoCodes(tmp_path, {**FILES, UNTOLD: ROW + CELL})
    made.write(NEW_CSS, new)
    made.move()
    assert made.run() == 0
    return made


def test_sheet_in_no_table_is_compared_with_the_folder_it_moved_to(tmp_path: Path, capsys: Said) -> None:
    made = _without_a_table(tmp_path, ROW + CELL)
    made.write("frontend/other/css/page.css", ADDED)
    made.write(UNTOLD, ROW + CELL + ADDED + ".more { color: red; }\n")
    capsys.readouterr()
    assert made.run() == 1
    said = capsys.readouterr().out
    assert "규칙이 2개" in said, "다른 새 폴더에 있는 규칙은 옮긴 것으로 치지 않는다"
    assert f"{UNTOLD}:3  .added {{ color:green }}" in said
    assert "새 CSS 로 옮기십시오: frontend/sample/" in said
    assert made.run("seen", FOLDER, UNTOLD) == 0
    assert made.run() == 0
    assert '"|.added"' in made.read(SEEN)


def test_rule_kept_in_a_shared_sheet_is_not_missing(tmp_path: Path) -> None:
    made = _without_a_table(tmp_path, ROW)
    made.write("frontend/shared/added.css", ADDED)
    made.write("frontend/sample/main.css", '@import "../shared/added.css";\n@import "./css/page.css";\n')
    made.write(UNTOLD, ROW + ADDED)
    made.run("seen", FOLDER, UNTOLD)
    assert made.run() == 0
    assert ".added" not in made.read(SEEN)


def test_sheet_that_was_never_moved_is_only_told_as_changed(tmp_path: Path, capsys: Said) -> None:
    made = _without_a_table(tmp_path, ".other { color: red; }\n")
    made.write(NEW_CSS, ROW)  # 규칙 하나가 우연히 같다.
    made.write(UNTOLD, ROW + CELL + ADDED + ".a { top: 0; }\n.b { top: 0; }\n")
    capsys.readouterr()
    assert made.run() == 1
    said = capsys.readouterr().out
    assert UNTOLD in said
    assert "새 CSS 에는 없는 규칙" not in said


def test_area_kept_in_two_ledgers_is_told_once(tmp_path: Path) -> None:
    made = _without_a_table(tmp_path, ROW + CELL)
    made.write(f"{MOVES_AT}/again/rows.json", made.read(f"{MOVES_AT}/{FOLDER}/rows.json"))
    assert made.run("seen", "again", "--area", SHARED) == 0
    made.write(UNTOLD, ROW + CELL + ADDED)
    made.run("seen", "again", UNTOLD)
    made.run("seen", FOLDER, UNTOLD)
    assert made.run() == 0
    assert ".added" in made.read(SEEN)
    assert ".added" not in made.read(f"{MOVES_AT}/again/seen.json")
