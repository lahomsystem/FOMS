"""옛 코드만 고치고 새 코드를 그대로 두면 in_step.py 가 알아채고, 적어 준 명령으로 풀리는지 본다."""
from __future__ import annotations

from pathlib import Path

import pytest

from tests.support.moving_code import FILES, NEW, OLD
from tests.support.two_codes import FOLDER, SEEN, TABLE, TwoCodes

HELPERS = "foms/helpers.py"
MANY = f"{OLD}:many → {NEW}:many"
LABEL = f"{OLD}:label → {NEW}:label"
MORE = ("count < LIMIT", "count <= LIMIT")

Said = pytest.CaptureFixture[str]


@pytest.fixture
def codes(tmp_path: Path) -> TwoCodes:
    """그대로 옮기고 장부까지 적은 저장소."""
    made = TwoCodes(tmp_path)
    made.move()
    return made


@pytest.fixture
def rewritten(codes: TwoCodes) -> TwoCodes:
    """``many`` 만 사람이 새로 쓴 저장소."""
    codes.change(NEW, "return count >= least and count < LIMIT", "return least <= count < LIMIT")
    assert codes.run("seen", FOLDER) == 0
    return codes


# 어긋나지 않은 것


def test_untouched_code_is_in_step(codes: TwoCodes, capsys: Said) -> None:
    assert codes.run() == 0
    assert f"본 구역: {FOLDER}" in capsys.readouterr().out


def test_same_fix_on_both_sides_is_in_step(codes: TwoCodes) -> None:
    ledger = codes.read(SEEN)
    codes.change(OLD, *MORE)
    codes.change(NEW, *MORE)
    assert codes.run() == 0
    assert codes.read(SEEN) == ledger


@pytest.mark.parametrize("path", [OLD, HELPERS])
def test_comments_and_line_ends_do_not_count(rewritten: TwoCodes, path: str) -> None:
    rewritten.write(path, "# 새 주석\n\n" + rewritten.read(path).replace("many(count, least=1):", "many(count, least=1):  # 세기"))
    assert rewritten.run() == 0
    rewritten.write(path, rewritten.read(path).replace("\n", "\r\n"))
    assert rewritten.run() == 0


def test_rewritten_code_may_change_alone(rewritten: TwoCodes) -> None:
    rewritten.change(NEW, "return least <= count < LIMIT", "return count in range(least, LIMIT)")
    assert rewritten.run() == 0


# 그대로 옮긴 것


def test_old_fix_is_copied_by_the_told_command(codes: TwoCodes, capsys: Said) -> None:
    codes.change(OLD, *MORE)
    assert codes.run() == 1
    said = capsys.readouterr().out
    assert f"옛 코드가 바뀌었습니다: {MANY}" in said
    assert f'in_step.py copy {TABLE} "{MANY}"' in said
    assert codes.gaps() == [MANY]
    assert codes.run("copy", TABLE, MANY) == 0
    assert MORE[1] in codes.read(NEW)
    assert codes.run() == 0


def test_told_diff_shows_the_change(codes: TwoCodes, capsys: Said) -> None:
    codes.git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x")
    codes.change(OLD, *MORE)
    codes.run()
    command = next(line.split() for line in capsys.readouterr().out.splitlines() if "git diff" in line)
    codes.git(*command[1:])


def test_new_side_changed_alone(codes: TwoCodes, capsys: Said) -> None:
    codes.change(NEW, *MORE)
    assert codes.run() == 1
    assert f"새 코드가 바뀌었습니다: {MANY}" in capsys.readouterr().out
    assert codes.run("copy", TABLE) == 1, "사람이 고친 것은 이름을 적어야 옮긴다"
    assert MORE[1] in codes.read(NEW)
    assert codes.run("copy", TABLE, "many") == 0
    assert MORE[0] in codes.read(NEW)


def test_different_fixes_on_both_sides(codes: TwoCodes, capsys: Said) -> None:
    codes.change(OLD, *MORE)
    codes.change(NEW, "count < LIMIT", "count != LIMIT")
    assert codes.run() == 1
    assert "서로 다르게 바뀌었습니다" in capsys.readouterr().out


def test_copy_with_a_name_drops_what_people_changed(codes: TwoCodes, capsys: Said) -> None:
    codes.change(OLD, "return count >= least", "return count > least")
    codes.change(NEW, '    """많은가."""\n', '    """많은가."""\n    count += 1\n')
    assert codes.run("copy", TABLE, "many") == 0
    assert "count += 1" not in codes.read(NEW)
    assert "git diff 로 보고" in capsys.readouterr().out


def test_lost_from_new_code(codes: TwoCodes, capsys: Said) -> None:
    codes.write(NEW, codes.read(NEW).partition("def saved")[0])
    assert codes.run() == 1
    assert f"새 코드에서 없어졌습니다: {NEW}:saved" in capsys.readouterr().out
    assert codes.run("copy", TABLE, "saved") == 0
    assert "def saved(row):" in codes.read(NEW)


def test_name_left_out_of_new_code(codes: TwoCodes, capsys: Said) -> None:
    whole = codes.read(NEW)
    codes.write(NEW, whole.partition("def saved")[0])
    capsys.readouterr()
    assert codes.run("seen", FOLDER) == 0
    assert "표에는 있는데 새 파일에 없는 이름입니다" in capsys.readouterr().out
    assert codes.run() == 0
    codes.write(NEW, whole.replace("def saved(row):", "def saved(row):\n    row = None"))
    assert codes.gaps() == [f"{OLD}:saved → {NEW}:saved"], "나중에 만든 것은 처음부터 견준다"
    codes.write(NEW, whole.partition("def saved")[0])
    assert codes.run("copy", TABLE) == 0
    assert "def saved" not in codes.read(NEW), "이름을 적어야만 옮긴다"
    assert codes.run("copy", TABLE, "saved") == 0
    assert codes.read(NEW) == whole
    assert codes.run() == 0


def test_name_left_out_is_still_watched(codes: TwoCodes, capsys: Said) -> None:
    codes.write(NEW, codes.read(NEW).partition("def saved")[0])
    assert codes.run("seen", FOLDER) == 0
    codes.change(OLD, "def saved(row):", "def saved(row):\n    row = None")
    capsys.readouterr()
    assert codes.run() == 1
    assert "새 코드에는 이 이름이 없습니다" in capsys.readouterr().out
    assert codes.run("copy", TABLE) == 0
    assert "def saved" not in codes.read(NEW), "이름을 적어야만 옮긴다"


def test_rewritten_code_is_gone(rewritten: TwoCodes, capsys: Said) -> None:
    codes = rewritten
    codes.change(NEW, "def many(", "def plenty(")
    capsys.readouterr()
    assert codes.run() == 1
    assert "표에도 새 이름을 적은 뒤" in capsys.readouterr().out


def test_copy_leaves_other_functions_and_keeps_types(codes: TwoCodes) -> None:
    codes.change(NEW, "def many(count, least=1):", "def many(count: int, least: int = 1) -> bool:")
    codes.change(NEW, 'return won(price) + " 받음"', 'return f"{won(price)} 받음"')
    assert codes.run("seen", FOLDER) == 0
    codes.change(OLD, *MORE)
    codes.change(OLD, '" 받음"', '" 받았음"')
    assert codes.run("copy", TABLE) == 1, "새로 쓴 label 은 손으로 맞춰야 한다"
    new = codes.read(NEW)
    assert "def many(count: int, least: int = 1) -> bool:" in new
    assert MORE[1] in new
    assert 'return f"{won(price)} 받음"' in new
    assert codes.gaps() == [LABEL]


def test_copy_brings_new_imports(codes: TwoCodes) -> None:
    codes.change(OLD, "import json\n", "import json\nimport math\n")
    codes.change(OLD, "count < LIMIT", "count < math.floor(LIMIT)")
    assert codes.run("copy", TABLE) == 0
    assert "import math\n" in codes.read(NEW)


def test_copy_does_not_leave_a_broken_file(codes: TwoCodes) -> None:
    """괄호를 친 새 글과 문장을 둘로 나눈 옛 글을 합치면 문법이 깨진다. 그때는 옛 글로 갈아 끼운다."""
    codes.change(NEW, "return count >= least and count < LIMIT", "return (count >= least and count < LIMIT)")
    assert codes.run("seen", FOLDER) == 0
    split = "enough = count >= least\n    return enough and count < LIMIT"
    codes.change(OLD, "return count >= least and count < LIMIT", split)
    assert codes.run("copy", TABLE) == 0
    assert split in codes.read(NEW)
    assert codes.run() == 0


def test_copy_adds_a_function_the_star_picks_up(codes: TwoCodes) -> None:
    codes.write(OLD, codes.read(OLD) + "\n\ndef few(count):\n    return not many(count)\n")
    assert codes.run() == 1
    assert codes.run("copy", TABLE) == 0
    assert "def few(count):\n    return not many(count)\n" in codes.read(NEW)


def test_changed_callee_names_the_root_only(codes: TwoCodes) -> None:
    codes.change(OLD, '" 받음"', '" 받았음"')
    assert codes.gaps() == [LABEL], "label 을 부르는 saved 까지 알리지 않는다"


def test_changed_rule_that_was_dropped(tmp_path: Path, capsys: Said) -> None:
    codes = TwoCodes(tmp_path, table={"drop_decorators": ["checked"]})
    codes.move()
    codes.change(OLD, "@checked(3)", "@checked(5)")
    assert codes.run() == 1
    said = capsys.readouterr().out
    assert "@checked(3)" in said
    assert "@checked(5)" in said
    assert codes.run("seen", FOLDER, MANY) == 0
    assert codes.run() == 0


# 새로 쓴 것


def test_rewritten_code_is_settled_by_seen(rewritten: TwoCodes, capsys: Said) -> None:
    rewritten.change(OLD, *MORE)
    assert rewritten.run() == 1
    said = capsys.readouterr().out
    assert f"옛 코드가 바뀌었습니다: {OLD}:many" in said
    assert f"새 코드 {NEW}:many 도 같은 뜻으로" in said
    assert "in_step.py copy" not in said
    assert rewritten.run("seen", FOLDER, MANY) == 0
    assert rewritten.run() == 0


def test_seen_with_a_name_settles_only_that(codes: TwoCodes) -> None:
    codes.change(OLD, *MORE)
    codes.change(OLD, '" 받음"', '" 받았음"')
    assert codes.run("seen", FOLDER, "many") == 1
    assert codes.gaps() == [LABEL]


def test_seen_tells_what_is_no_longer_proven(codes: TwoCodes, capsys: Said) -> None:
    codes.change(NEW, *MORE)
    assert codes.run("seen", FOLDER) == 0
    assert MANY in capsys.readouterr().out


# 이름과 파일이 생기고 없어지는 것


def test_old_name_is_gone(tmp_path: Path, capsys: Said) -> None:
    names = [f"{OLD}:{name}" for name in ("LIMIT", "many", "label", "saved")]
    codes = TwoCodes(tmp_path, table={"moves": {NEW: {"about": "표본.", "from": names}}})
    codes.move()
    codes.write(OLD, codes.read(OLD).partition("def saved")[0])
    assert codes.run() == 1
    assert f"옛 이름이 없어졌습니다: {OLD}:saved" in capsys.readouterr().out
    assert codes.run("seen", FOLDER) == 1, "표에서 줄을 빼기 전에는 적지 않는다"
    codes.write(TABLE, codes.read(TABLE).replace(f', "{names[3]}"', ""))
    codes.write(NEW, codes.read(NEW).partition("def saved")[0])
    assert codes.run("seen", FOLDER) == 0
    assert codes.run() == 0


def test_old_name_is_gone_from_a_whole_file_move(codes: TwoCodes) -> None:
    codes.write(OLD, codes.read(OLD).partition("def saved")[0])
    assert codes.gaps() == [f"{OLD}:saved"]


def test_old_file_appears_and_goes(codes: TwoCodes, capsys: Said) -> None:
    codes.write("foms/extra.py", "def extra():\n    return 1\n")
    codes.git("add", "foms/extra.py")
    assert codes.run() == 1
    assert "이 구역에 새로 생겼습니다: foms/extra.py" in capsys.readouterr().out
    assert codes.run("seen", FOLDER, "foms/extra.py") == 0
    (codes.root / "foms/extra.py").unlink()
    assert codes.run() == 1
    assert "옛 파일이 없어졌습니다: foms/extra.py" in capsys.readouterr().out
    assert codes.run("seen", FOLDER, "foms/extra.py") == 0
    assert codes.run() == 0


def test_file_without_a_table_is_watched(codes: TwoCodes, capsys: Said) -> None:
    codes.change(HELPERS, "달러", "불")
    assert codes.gaps() == [HELPERS]
    codes.run()
    assert f'in_step.py seen {FOLDER} "{HELPERS}"' in capsys.readouterr().out
    assert codes.run("seen", FOLDER, HELPERS) == 0
    assert codes.gaps() == []


def test_new_name_in_a_fully_moved_file(tmp_path: Path, capsys: Said) -> None:
    names = [f"{OLD}:{name}" for name in ("LIMIT", "many", "label", "saved")]
    codes = TwoCodes(tmp_path, table={"moves": {NEW: {"about": "표본.", "from": names}}})
    codes.move()
    codes.write(OLD, codes.read(OLD) + "\n\ndef few(count):\n    return not many(count)\n")
    assert codes.run() == 1
    assert "표에 없는 것이 생겼습니다: foms/old.py\n   few" in capsys.readouterr().out


# 표와 장부


def test_first_seen_needs_the_area(tmp_path: Path, capsys: Said) -> None:
    codes = TwoCodes(tmp_path)
    assert codes.run("seen", FOLDER) == 1
    assert "--area" in capsys.readouterr().out


def test_removed_table(codes: TwoCodes) -> None:
    (codes.root / TABLE).unlink()
    assert "rows" in codes.gaps()


def test_unknown_names_and_broken_ledger_stop(codes: TwoCodes, capsys: Said) -> None:
    ledger = codes.read(SEEN)
    assert codes.run("seen", FOLDER, "nothing") == 1
    assert codes.run("copy", FOLDER) == 1
    assert codes.read(SEEN) == ledger
    codes.write(SEEN, "{}")
    assert codes.run() == 1
    assert "장부를 읽지 못했습니다" in capsys.readouterr().out


def test_wrong_syntax_names_the_file(codes: TwoCodes) -> None:
    codes.write(OLD, FILES[OLD] + "def (\n")
    assert codes.gaps() == [str(OLD)]
    assert codes.run("seen", FOLDER) == 1
    assert codes.run("copy", TABLE) == 1
