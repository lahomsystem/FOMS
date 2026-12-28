# smoke-select: repo-guard
"""앞 표를 적은 표는, 앞 표가 옮긴 이름을 모두 새 자리에서 부른다. 옮기는 도구도 견주는 도구도 같은 뜻으로 읽는다."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from tests.support import moved_in_place
from tests.support.moving_code import NEW, OLD, QUERIES, build
from tests.support.two_codes import FOLDER, TABLE, TwoCodes
from tools.qa import in_step, leave_names, move_code, same_code
from tools.qa.code_tree import Tree
from tools.qa.in_step_ledger import MOVES
from tools.qa.move_table import TableError, read_table
from tools.qa.moved_tables import read_tables

REPO = Path(__file__).resolve().parents[2]
PRICES = "foms/prices.py"
RULES = "foms/areas/rules/service/prices.py"
FIRST = "rules/prices.json"
MINE = "sample/rows.json"

FILES = {
    "foms/__init__.py": "",
    PRICES: "_TAX = 10\n\n\ndef rate():\n    return _TAX\n\n\ndef old_price(n):\n    return n * rate()\n",
    OLD: '''from foms import prices
from foms.prices import old_price


def total(ns):
    return sum(old_price(n) for n in ns)


def late(n):
    from foms.prices import rate
    return n + rate()


def whole(n):
    return prices.old_price(n)
''',
}
#: 앞 표. old_price 는 이름도 바꾼다.
PRICES_TABLE = {"moves": {RULES: {"about": "값의 규칙.", "from": [f"{PRICES}:_TAX", f"{PRICES}:rate", f"{PRICES}:old_price as price"]}}}


def table_of(*names: str, after: list[str] | None = None, new: str = NEW, **others: object) -> dict[str, object]:
    """``OLD`` 의 이름 몇을 옮기는 표."""
    table = {"moves": {new: {"about": "합.", "from": [f"{OLD}:{name}" for name in names]}}, **others}
    return table if after is None else {**table, "after": after}


def write_tables(root: Path, tables: dict[str, object]) -> None:
    for name, table in tables.items():
        path = root / MOVES / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(table, ensure_ascii=False), encoding="utf-8")


def move(root: Path, name: str, *flags: str) -> int:
    return move_code.main([str(root / MOVES / name), *flags], root)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """앞 표까지 옮긴 저장소."""
    build(tmp_path, FILES)
    write_tables(tmp_path, {FIRST: PRICES_TABLE, MINE: table_of("total", "late", after=[f"../{FIRST}"])})
    assert move(tmp_path, FIRST, "--write") == 0
    return tmp_path


def said(root: Path, capsys: pytest.CaptureFixture[str], name: str = MINE) -> str:
    capsys.readouterr()
    move(root, name)
    return capsys.readouterr().out


def verdicts(root: Path, name: str = MINE) -> dict[str, str]:
    tree = Tree(root)
    return {result.new.name: result.verdict for result in same_code.Judge(read_table(root / MOVES / name, tree), tree, tree).results()}


# 어디서 가져오는가


def test_names_moved_before_come_from_their_new_place(repo: Path) -> None:
    assert move(repo, MINE, "--write") == 0
    text = (repo / NEW).read_text(encoding="utf-8")
    assert "from foms.areas.rules.service.prices import price as old_price\n" in text
    assert "    from foms.areas.rules.service.prices import rate\n" in text
    assert "foms.prices" not in text


def test_without_after_the_old_place_is_called_as_before(repo: Path) -> None:
    write_tables(repo, {MINE: table_of("total", "late")})
    assert move(repo, MINE, "--write") == 0
    text = (repo / NEW).read_text(encoding="utf-8")
    assert "from foms.prices import old_price\n" in text and "    from foms.prices import rate\n" in text


def test_tables_before_the_one_before_count_too(repo: Path) -> None:
    write_tables(repo, {"sample/between.json": table_of("whole", after=[f"../{FIRST}"], new=QUERIES), MINE: table_of("total", after=["between.json"])})
    assert move(repo, MINE, "--write") == 0
    assert "from foms.areas.rules.service.prices import price as old_price\n" in (repo / NEW).read_text(encoding="utf-8")


def test_names_of_the_same_old_file_split_over_two_tables(repo: Path) -> None:
    write_tables(repo, {"rules/tax.json": {"moves": {QUERIES: {"about": "세금.", "from": [f"{PRICES}:_TAX as TAX", f"{PRICES}:rate"]}}},
                        FIRST: {"moves": {NEW: {"about": "값.", "from": [f"{PRICES}:old_price"]}}, "after": ["tax.json"]}})
    assert move(repo, "rules/tax.json", "--write") == 0 and move(repo, FIRST, "--write") == 0
    assert "from foms.areas.sample.queries import rate\n" in (repo / NEW).read_text(encoding="utf-8")
    assert verdicts(repo, FIRST) == {"old_price": same_code.SAME}


def test_new_place_is_called_even_after_the_old_file_is_thinned(repo: Path) -> None:
    assert leave_names.main([str(repo / MOVES / FIRST), "--write"], repo) == 0
    assert "return n * rate()" not in (repo / PRICES).read_text(encoding="utf-8")
    assert move(repo, MINE, "--write") == 0
    assert "from foms.areas.rules.service.prices import price as old_price\n" in (repo / NEW).read_text(encoding="utf-8")
    assert set(verdicts(repo).values()) <= {same_code.SAME, same_code.DECLARED}


def test_what_this_table_says_wins_over_the_table_before(repo: Path) -> None:
    (repo / "foms/other.py").write_text("def old_price(n):\n    return n\n", encoding="utf-8")
    write_tables(repo, {MINE: table_of("total", after=[f"../{FIRST}"], keep_calling={"foms.prices:old_price": "foms.other:old_price"})})
    assert move(repo, MINE, "--write") == 0
    assert "from foms.other import old_price\n" in (repo / NEW).read_text(encoding="utf-8")


# 틀린 표에서는 멈춘다


WRONG = {
    "서로 물림": ({FIRST: {**PRICES_TABLE, "after": [f"../{MINE}"]}, MINE: table_of("total", after=[f"../{FIRST}"])},
              "앞 표가 서로 물려 있어 무엇을 먼저 옮길지 정할 수 없습니다: sample/rows.json → rules/prices.json → sample/rows.json"),
    "저를 앞 표로 적음": ({MINE: table_of("total", after=["rows.json"])}, "sample/rows.json → sample/rows.json"),
    "없는 앞 표": ({MINE: table_of("total", after=["none.json"])}, "앞 표를 읽지 못했습니다"),
    "목록이 아님": ({MINE: {**table_of("total"), "after": "../rules/prices.json"}}, "after 에는 앞 표를"),
    "앞 표가 이미 옮긴 이름": ({"sample/again.json": table_of("total", new=QUERIES), MINE: table_of("total", after=["again.json"])},
                      f"앞 표가 이미 옮긴 이름: {OLD}:total → {QUERIES}:total"),
    "앞 표 둘이 함께 옮긴 이름": ({"sample/a.json": table_of("late", new=QUERIES), "sample/b.json": table_of("late as later", new=QUERIES),
                         MINE: table_of("total", after=["a.json", "b.json"])}, f"앞 표 둘이 함께 옮긴 이름: {OLD}:late"),
}


@pytest.mark.parametrize("name", WRONG)
def test_wrong_order_stops_with_the_reason(repo: Path, capsys: pytest.CaptureFixture[str], name: str) -> None:
    tables, why = WRONG[name]
    write_tables(repo, tables)
    assert move(repo, MINE, "--write") == 1
    assert why in capsys.readouterr().out
    assert not (repo / NEW).exists()


# 옮기되 알리는 것


@pytest.mark.parametrize("inside", ["queries", "routes"])
def test_warns_when_another_area_is_entered_past_its_service(repo: Path, capsys: pytest.CaptureFixture[str], inside: str) -> None:
    assert "다른 구역은" not in said(repo, capsys)
    write_tables(repo, {FIRST: {"moves": {f"foms/areas/rules/{inside}.py": PRICES_TABLE["moves"][RULES]}}})
    assert move(repo, FIRST, "--write") == 0
    out = said(repo, capsys)
    for name in ("price", "rate"):
        assert f"다른 구역은 service 만 불러야 함: {NEW} → foms.areas.rules.{inside}.{name}" in out
    assert move(repo, MINE, "--write") == 0


def test_own_area_may_call_its_own_queries(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    write_tables(repo, {"sample/first.json": {"moves": {QUERIES: PRICES_TABLE["moves"][RULES]}}, MINE: table_of("total", after=["first.json"])})
    assert move(repo, "sample/first.json", "--write") == 0
    assert "다른 구역은" not in said(repo, capsys)


def test_tells_when_a_call_through_the_module_stays_old(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert "모듈째" not in said(repo, capsys)
    write_tables(repo, {MINE: table_of("whole", after=[f"../{FIRST}"])})
    assert f"모듈째 가져와 옛 자리에서 부름: {OLD}:whole 의 prices.old_price — 새 자리는 {RULES}:price" in said(repo, capsys)
    write_tables(repo, {MINE: table_of("whole", after=[f"../{FIRST}"], keep_calling={"foms.prices": "foms.areas.rules.service.prices"})})
    assert "모듈째" not in said(repo, capsys)


def test_tells_when_the_table_before_is_not_moved_yet(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert "아직 없는 이름" not in said(repo, capsys)
    (repo / RULES).unlink()
    assert f"앞 표의 새 자리에 아직 없는 이름: {RULES}:price — 앞 표부터 옮길 것" in said(repo, capsys)


# 견주는 도구도 같은 뜻으로 읽는다


def test_same_when_the_table_before_moved_word_for_word(repo: Path) -> None:
    assert move(repo, MINE, "--write") == 0
    assert verdicts(repo) == {"total": same_code.SAME, "late": same_code.SAME}


def test_only_as_the_table_says_when_the_name_before_was_rewritten(repo: Path) -> None:
    assert move(repo, MINE, "--write") == 0
    text = (repo / RULES).read_text(encoding="utf-8")
    (repo / RULES).write_text(text.replace("    return _TAX\n", "    return _TAX + 0\n"), encoding="utf-8")
    assert verdicts(repo) == {"total": same_code.DECLARED, "late": same_code.DECLARED}


def test_calling_something_else_is_still_caught(repo: Path) -> None:
    assert move(repo, MINE, "--write") == 0
    text = (repo / NEW).read_text(encoding="utf-8")
    (repo / NEW).write_text(text.replace("import rate\n", "import price as rate\n"), encoding="utf-8")
    assert verdicts(repo)["late"] == same_code.CALLS


def test_leaves_names_when_the_new_file_calls_the_table_before(repo: Path) -> None:
    write_tables(repo, {MINE: table_of("total", "late", "whole", after=[f"../{FIRST}"])})
    assert move(repo, MINE, "--write") == 0
    assert leave_names.main([str(repo / MOVES / MINE), "--write"], repo) == 0
    call = "from foms.old import total, late, whole; print(total([1, 2]), late(1), whole(2), total.__module__)"
    done = subprocess.run([sys.executable, "-X", "utf8", "-c", call], cwd=repo, capture_output=True, text=True, encoding="utf-8", check=False)
    assert done.stdout.split() == ["30", "11", "20", "foms.areas.sample.service"], done.stderr


@pytest.mark.parametrize("fake", ["'rate', lambda: 3", "'_TAX', 3"], ids=["옮긴 코드가 부르는 이름", "앞 표 안에서만 쓰는 이름"])
def test_fake_on_an_old_name_reaches_through_the_table_before(repo: Path, fake: str) -> None:
    sample = f"from foms import prices\nfrom foms.old import total\n\n\ndef test_fake(monkeypatch):\n    monkeypatch.setattr(prices, {fake})\n    assert total([1, 2]) == 9\n"
    build(repo, {**FILES, "pytest.ini": "[pytest]\n", "tests/test_sample.py": sample})
    assert move(repo, MINE, "--write") == 0
    env = {**os.environ, "PYTHONPATH": str(REPO), "PYTHONUTF8": "1", moved_in_place.TABLES: f"{MOVES}/{MINE}", moved_in_place.OLD_CODE: ""}
    done = subprocess.run([sys.executable, "-m", "pytest", "-p", "tests.support.moved_in_place", "-p", "no:cacheprovider", "-q"],
                          cwd=repo, env=env, capture_output=True, text=True, encoding="utf-8", check=False)
    assert "1 passed" in done.stdout, done.stdout + done.stderr


def test_a_folder_of_tables_reads_each_table_once(repo: Path) -> None:
    write_tables(repo, {f"sample/{name}": {"tables": {}} for name in ("seen.json", "borrowed.json", "rows.by_hand.json")})
    write_tables(repo, {"sample/first.json": table_of("whole", new=QUERIES), MINE: table_of("total", after=["first.json"])})
    tree = Tree(repo)
    folder = repo / MOVES / "sample"
    assert {new.name for new in read_tables([folder], tree, with_before=True).table.moves.values()} == {"whole", "total"}
    assert {new.name for new in read_tables([folder / "rows.json"], tree).table.moves.values()} == {"total"}
    with pytest.raises(TableError, match="두 표에 함께 적은 이름"):
        write_tables(repo, {"sample/twice.json": table_of("whole", new=NEW)})
        read_tables([folder], tree)


# 장부


@pytest.fixture
def codes(tmp_path: Path) -> TwoCodes:
    """앞 표까지 옮기고 장부를 적은 저장소."""
    made = TwoCodes(tmp_path, FILES, table_of("total", "late", "whole", after=[f"../{FIRST}"]))
    write_tables(tmp_path, {FIRST: PRICES_TABLE})
    assert move(tmp_path, FIRST, "--write") == 0
    made.move()
    return made


def gaps(codes: TwoCodes) -> list[str]:
    """이 표의 폴더에서 어긋난 곳."""
    return [gap.name for gap in in_step.look(codes.root).get(FOLDER, [])]


def test_table_before_is_looked_at_again_when_it_changes(codes: TwoCodes, capsys: pytest.CaptureFixture[str]) -> None:
    assert gaps(codes) == []
    codes.change(f"{MOVES}/{FIRST}", "값의 규칙.", "값을 셈한다.")
    assert gaps(codes) == []
    codes.change(f"{MOVES}/{FIRST}", '"moves"', '"after": ["none.json"], "moves"')
    assert "앞 표를 읽지 못했습니다" in str(codes.run()) + capsys.readouterr().out


def test_old_fix_is_copied_with_the_new_place(codes: TwoCodes) -> None:
    codes.change(OLD, "return n + rate()", "return n + rate() + 1")
    codes.change(OLD, "sum(old_price(n) for n in ns)", "sum(old_price(n) for n in ns if n)")
    assert sorted(gaps(codes)) == [f"{OLD}:late → {NEW}:late", f"{OLD}:total → {NEW}:total"]
    codes.run("copy", TABLE)
    assert gaps(codes) == []
    text = codes.read(NEW)
    assert "sum(old_price(n) for n in ns if n)" in text and "return n + rate() + 1" in text and "foms.prices" not in text
