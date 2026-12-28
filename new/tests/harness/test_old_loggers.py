# smoke-select: repo-guard
"""옮긴 코드도 기록에 옛 로거 이름을 남긴다. 새 파일마다 제 로거를 두되, 변수 이름과 기록에 남는 이름은 옛것 그대로다."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from tests.support import moved_in_place
from tests.support.moving_code import NEW, OLD, QUERIES, build
from tests.support.two_codes import FOLDER, TABLE, TwoCodes
from tools.qa import clean_area, leave_names, move_code, same_code
from tools.qa.areas import SHARED
from tools.qa.code_tree import Tree
from tools.qa.move_table import read_table

REPO = Path(__file__).resolve().parents[2]
OTHER = "foms/other.py"
BODY = '''

def total(ns):
    logger.info("합 %s", ns)
    return sum(ns)


def late(n):
    logger.warning("늦음 %s", n)
    return n + 1
'''
OWN = "logger = logging.getLogger(__name__)\n"
KEPT = 'logger = logging.getLogger("foms.old")\n'
FILES = {"foms/__init__.py": "", OLD: f"import logging\n\n{OWN}{BODY}"}
SPLIT = {NEW: ["total"], QUERIES: ["late"]}


def table_of(moves: dict[str, list[str]], old: str = OLD) -> dict[str, object]:
    """새 파일마다 옮길 이름. 경로를 안 적은 이름은 ``old`` 의 것이다."""
    return {"moves": {new: {"about": "표본의 셈.", "from": [name if ":" in name else f"{old}:{name}" for name in names]}
                      for new, names in moves.items()}}


def moved(root: Path, files: dict[str, str], moves: dict[str, list[str]]) -> Path:
    """표대로 새 파일을 만들고 표의 경로를 준다."""
    table = build(root, files, table_of(moves))
    assert move_code.main([str(table), "--write"], root) == 0
    return table


def read(root: Path, name: str) -> str:
    return (root / name).read_text(encoding="utf-8")


def verdicts(root: Path, table: Path) -> dict[str, str]:
    tree = Tree(root)
    return {result.new.name: result.verdict for result in same_code.Judge(read_table(table, tree), tree, tree).results()}


# 새 파일의 로거


def test_every_new_file_gets_its_own_logger_with_the_old_name(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    moved(tmp_path, FILES, SPLIT)
    said = capsys.readouterr().out
    assert said.count("로거를 옛 이름으로 둠: logger — foms.old") == 2 and said.count("옮길 것 1개") == 2
    assert "아직 옛 자리" not in said
    for name in SPLIT:
        text = read(tmp_path, name)
        assert text.count(KEPT) == 1 and text.count("import logging\n") == 1 and "foms.old import" not in text


@pytest.mark.parametrize("variable", ["log", "_logger", "LOG", "_LOGGER"])
def test_variable_may_have_any_name(tmp_path: Path, variable: str) -> None:
    moved(tmp_path, {**FILES, OLD: FILES[OLD].replace("logger", variable)}, SPLIT)
    assert f'{variable} = logging.getLogger("foms.old")\n' in read(tmp_path, NEW)


@pytest.mark.parametrize(("head", "name"), [
    ('import logging\n\nlogger = logging.getLogger("foms.rum")\n', "foms.rum"),
    ("from logging import getLogger\n\nlogger = getLogger(__name__)\n", "foms.old"),
    ("import logging as records\n\nlogger: records.Logger = records.getLogger(__name__)\n", "foms.old"),
])
def test_name_in_the_records_is_the_old_one(tmp_path: Path, head: str, name: str) -> None:
    table = moved(tmp_path, {**FILES, OLD: head + BODY}, SPLIT)
    assert f'logger = logging.getLogger("{name}")\n' in read(tmp_path, NEW)
    assert set(verdicts(tmp_path, table).values()) <= {same_code.SAME, same_code.DECLARED}


def test_logger_of_a_package_is_named_after_the_package(tmp_path: Path) -> None:
    package = "foms/pack/__init__.py"
    moved(tmp_path, {**FILES, package: FILES[OLD]}, {NEW: [f"{package}:total"]})
    assert 'getLogger("foms.pack")' in read(tmp_path, NEW)


@pytest.mark.parametrize("made", ["getLogger(__name__ + '.x')", "getLogger()", "getLogger(NAME)", "getLogger(__name__).getChild('x')"])
def test_logger_whose_name_is_not_plain_stays_in_the_old_place(tmp_path: Path, made: str) -> None:
    moved(tmp_path, {**FILES, OLD: f"import logging\n\nNAME = 'x'\nlogger = logging.{made}\n{BODY}"}, SPLIT)
    assert "from foms.old import logger\n" in read(tmp_path, NEW)


def test_get_logger_of_something_else_is_not_a_logger(tmp_path: Path) -> None:
    made = "from foms.records import getLogger\n\nlogger = getLogger(__name__)\n"
    moved(tmp_path, {**FILES, "foms/records.py": "import logging\n\n\ndef getLogger(n):\n    return logging.getLogger(n)\n", OLD: made + BODY}, SPLIT)
    assert "from foms.old import logger\n" in read(tmp_path, NEW)


def test_file_that_records_nothing_gets_no_logger(tmp_path: Path) -> None:
    moved(tmp_path, {**FILES, OLD: f"{FILES[OLD]}\n\ndef quiet(n):\n    return n\n"}, {NEW: ["quiet"]})
    assert "logging" not in read(tmp_path, NEW)


# 표에 로거를 적었을 때


def test_logger_in_the_table_keeps_the_old_name_too(tmp_path: Path) -> None:
    table = moved(tmp_path, FILES, {NEW: ["*"]})
    assert read(tmp_path, NEW).count(KEPT) == 1 and "__name__" not in read(tmp_path, NEW)
    assert verdicts(tmp_path, table) == {"logger": same_code.DECLARED, "total": same_code.DECLARED, "late": same_code.DECLARED}


def test_logger_moved_to_one_file_is_not_borrowed_by_the_other(tmp_path: Path) -> None:
    moved(tmp_path, FILES, {NEW: ["logger as records", "total"], QUERIES: ["late"]})
    assert 'records = logging.getLogger("foms.old")\n' in read(tmp_path, NEW) and "records.info(" in read(tmp_path, NEW)
    text = read(tmp_path, QUERIES)
    assert 'records = logging.getLogger("foms.old")\n' in text and "records.warning(" in text and "areas" not in text


TWO = {**FILES, OTHER: FILES[OLD].replace("late", "early").replace("total", "whole")}


def test_two_old_loggers_in_one_file_stop_until_named_apart(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    table = build(tmp_path, TWO, table_of({NEW: ["total", f"{OTHER}:whole"]}))
    assert move_code.main([str(table), "--write"], tmp_path) == 1
    assert "새 파일에서 로거의 변수 이름이 겹침: logger (foms.other). 표에 as 로 다른 이름을 적을 것" in capsys.readouterr().out
    assert not (tmp_path / NEW).exists()
    moved(tmp_path, TWO, {NEW: ["total", f"{OTHER}:logger as other_logger", f"{OTHER}:whole"]})
    text = read(tmp_path, NEW)
    assert KEPT in text and 'other_logger = logging.getLogger("foms.other")\n' in text and 'other_logger.info("합' in text


def test_two_old_files_with_one_logger_name_share_it(tmp_path: Path) -> None:
    named = {name: text.replace("__name__", '"foms.rum"') for name, text in TWO.items()}
    moved(tmp_path, named, {NEW: ["total", f"{OTHER}:whole"]})
    assert read(tmp_path, NEW).count("getLogger(") == 1


@pytest.mark.parametrize("names", [["total", f"{OTHER}:logger"], ["total", f"{OTHER}:sent"], [f"{OTHER}:sent", "total"]])
def test_logger_name_taken_by_something_else_stops(tmp_path: Path, capsys: pytest.CaptureFixture[str], names: list[str]) -> None:
    files = {**FILES, "foms/senders.py": "def logger(n):\n    return n\n",
             OTHER: "from foms.senders import logger\n\n\ndef sent(n):\n    return logger(n)\n"}
    if f"{OTHER}:logger" in names:
        files[OTHER] = "def logger(n):\n    return n\n"
    assert move_code.main([str(build(tmp_path, files, table_of({NEW: names}))), "--write"], tmp_path) == 1
    out = capsys.readouterr().out
    assert "겹침: logger" in out and "표에 as 로 다른 이름을 적을 것" in out


# 견주기


def test_only_the_place_of_the_logger_differs(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    table = moved(tmp_path, FILES, SPLIT)
    assert verdicts(tmp_path, table) == {"total": same_code.DECLARED, "late": same_code.DECLARED}
    capsys.readouterr()
    assert same_code.main([str(table)], tmp_path) == 0
    assert "새로 생긴 것" not in capsys.readouterr().out


def test_file_made_before_that_borrows_the_old_logger_is_still_same(tmp_path: Path) -> None:
    table = moved(tmp_path, FILES, SPLIT)
    text = read(tmp_path, NEW).replace("import logging\n", "from foms.old import logger\n").replace(KEPT, "")
    (tmp_path / NEW).write_text(text, encoding="utf-8")
    assert verdicts(tmp_path, table)["total"] == same_code.SAME


@pytest.mark.parametrize("made", ['getLogger("foms.new")', "getLogger(__name__)"])
def test_another_logger_name_is_caught(tmp_path: Path, made: str) -> None:
    table = moved(tmp_path, FILES, SPLIT)
    (tmp_path / NEW).write_text(read(tmp_path, NEW).replace('getLogger("foms.old")', made), encoding="utf-8")
    assert verdicts(tmp_path, table)["total"] == same_code.CALLS


# 옮긴 뒤


def test_records_and_fakes_work_as_before(tmp_path: Path) -> None:
    """기록 이름을 살피는 시험과 옛 로거에 끼운 가짜가 두 새 파일에서 모두 통한다."""
    sample = '''import logging
from unittest import mock

from foms import old


def test_name(caplog):
    with caplog.at_level(logging.INFO, logger="foms.old"):
        old.total([1])
        old.late(1)
    assert [(r.name, r.levelname) for r in caplog.records] == [("foms.old", "INFO"), ("foms.old", "WARNING")]


def test_fake(monkeypatch):
    fake = mock.Mock()
    monkeypatch.setattr(old, "logger", fake)
    old.total([1])
    old.late(1)
    assert fake.info.call_count == fake.warning.call_count == 1


def test_fake_by_name():
    with mock.patch("foms.old.logger") as fake:
        old.late(1)
    assert fake.warning.called


def test_fake_on_the_logger_itself():
    with mock.patch.object(old.logger, "warning") as fake:
        old.late(1)
    assert fake.called
'''
    for number, moves in enumerate((SPLIT, {NEW: ["logger", "total"], QUERIES: ["late"]}, {NEW: ["logger as records", "total"], QUERIES: ["late"]})):
        root = tmp_path / str(number)
        moved(root, {**FILES, "pytest.ini": "[pytest]\n", "tests/test_sample.py": sample}, moves)
        env = {**os.environ, "PYTHONPATH": str(REPO), "PYTHONUTF8": "1", moved_in_place.TABLES: "table.json", moved_in_place.OLD_CODE: ""}
        done = subprocess.run([sys.executable, "-m", "pytest", "-p", "tests.support.moved_in_place", "-p", "no:cacheprovider", "-q"],
                              cwd=root, env=env, capture_output=True, text=True, encoding="utf-8", check=False)
        assert "4 passed" in done.stdout, done.stdout + done.stderr


def test_thinned_old_file_still_works(tmp_path: Path) -> None:
    table = moved(tmp_path, FILES, SPLIT)
    assert leave_names.main([str(table), "--write"], tmp_path) == 0
    call = "import logging; logging.basicConfig(format='%(name)s'); from foms.old import late; late(1); print(late.__module__)"
    done = subprocess.run([sys.executable, "-X", "utf8", "-c", call], cwd=tmp_path, capture_output=True, text=True, encoding="utf-8", check=False)
    assert (done.stdout.strip(), done.stderr.strip()) == ("foms.areas.sample.queries", "foms.old")


def test_clean_area_check_accepts_the_logger(tmp_path: Path) -> None:
    moved(tmp_path, FILES, SPLIT)
    assert clean_area.problems(tmp_path, ["sample"]) == []
    (tmp_path / NEW).write_text(read(tmp_path, NEW).replace(KEPT, f"{KEPT}seen = {{}}\n"), encoding="utf-8")
    assert len(clean_area.problems(tmp_path, ["sample"])) == 1


# 옛 파일이 고쳐졌을 때


def test_logger_comes_along_when_an_old_fix_needs_it(tmp_path: Path) -> None:
    quiet = FILES[OLD].replace('    logger.info("합 %s", ns)\n', "")
    codes = TwoCodes(tmp_path, {**FILES, OLD: quiet}, table_of(SPLIT))
    codes.move()
    assert "logging" not in codes.read(NEW)
    codes.change(OLD, "    return sum(ns)\n", '    logger.info("합 %s", ns)\n    return sum(ns)\n')
    codes.run("copy", TABLE)
    assert codes.gaps() == [] and codes.read(NEW).count(KEPT) == 1 and codes.read(QUERIES).count(KEPT) == 1


def test_logger_already_there_is_left_alone_by_an_old_fix(tmp_path: Path) -> None:
    codes = TwoCodes(tmp_path, FILES, table_of(SPLIT))
    codes.move()
    borrowed = codes.read(NEW).replace("import logging\n", "from foms.old import logger\n").replace(KEPT, "")
    codes.write(NEW, borrowed)
    assert codes.run("seen", FOLDER, "--area", SHARED) == 0
    codes.change(OLD, "return sum(ns)", "return sum(ns) + 1")
    codes.change(OLD, "return n + 1", "return n + 2")
    codes.run("copy", TABLE)
    assert codes.gaps() == []
    assert codes.read(NEW) == borrowed.replace("return sum(ns)", "return sum(ns) + 1")
    assert codes.read(QUERIES).count("getLogger(") == 1 and "return n + 2" in codes.read(QUERIES)
