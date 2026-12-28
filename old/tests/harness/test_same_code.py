# smoke-select: repo-guard
"""견주는 도구는 틀리게 옮긴 것을 '같음'이라 하지 않고, 바르게 옮긴 것은 꼴이 조금 달라도 '같음'이라 한다."""
from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from tests.support.moving_code import FILES, NEW, OLD, build
from tools.qa import move_code, same_code
from tools.qa.code_tree import Tree
from tools.qa.move_table import read_table


def moved(root: Path, files: dict[str, str] | None = None, table: dict[str, object] | None = None) -> Path:
    """옮기는 도구로 옮긴 저장소의 표."""
    where = build(root, files, table)
    assert move_code.main([str(where), "--write"], root) == 0
    return where


def verdicts(root: Path, table: Path) -> dict[str, str]:
    tree = Tree(root)
    return {result.new.name: result.verdict for result in same_code.Judge(read_table(table, tree), tree, tree).results()}


def change(root: Path, before: str, after: str, path: str = NEW) -> None:
    text = (root / path).read_text(encoding="utf-8")
    assert text.count(before) == 1, before
    (root / path).write_text(text.replace(before, after), encoding="utf-8")


def test_what_the_tool_moved_is_the_same(tmp_path: Path) -> None:
    assert set(verdicts(tmp_path, moved(tmp_path)).values()) == {same_code.SAME}


def test_lifted_imports_are_the_same_but_counted(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    table = moved(tmp_path, table={"lift_imports": True})
    assert set(verdicts(tmp_path, table).values()) == {same_code.SAME}
    assert same_code.main([str(table)], tmp_path) == 0
    assert "함수 안의 import 를 옮긴 것 1개" in capsys.readouterr().out


#: 일부러 틀리게 옮긴 것 → (바꿀 글, 틀린 글, 그 이름의 판정)
WRONG = {
    "부등호 하나": ("count < LIMIT", "count <= LIMIT", {"many": same_code.DIFFERENT}),
    "기본값 하나": ("least=1", "least=0", {"many": same_code.DIFFERENT}),
    "부르는 이름 하나": ("import won\n", "import dollar as won\n", {"label": same_code.CALLS, "saved": same_code.CALLS}),
    "상수 값 하나": ("LIMIT = 30", "LIMIT = 31", {"LIMIT": same_code.DIFFERENT, "many": same_code.CALLS}),
    "데코레이터 빠짐": ("@lru_cache\n", "", {"label": same_code.DIFFERENT, "saved": same_code.CALLS}),
    "데코레이터에 준 값": ("@checked(3)", "@checked(4)", {"many": same_code.DIFFERENT}),
    "함수 안에서 부르는 것": ("import dollar\n", "import won as dollar\n", {"saved": same_code.CALLS}),
    "글 하나": ('" 받음"', '" 받음 "', {"label": same_code.DIFFERENT, "saved": same_code.CALLS}),
    "글로 바뀐 숫자": ("LIMIT = 30", 'LIMIT = "30"', {"LIMIT": same_code.DIFFERENT, "many": same_code.CALLS}),
    "차례": ("[label(row), dollar(row)]", "[dollar(row), label(row)]", {"saved": same_code.CALLS}),
    "빠진 함수": ("def many", "def few", {"many": same_code.GONE, "few": same_code.NEW}),
}


@pytest.mark.parametrize("name", WRONG)
def test_wrong_moves_are_never_the_same(tmp_path: Path, name: str) -> None:
    before, after, expected = WRONG[name]
    table = moved(tmp_path, table={"keep_calling": {"foms.again:won": "foms.helpers:won"}} if name.startswith("부르는") else None)
    good = verdicts(tmp_path, table)
    change(tmp_path, before, after)
    assert {key: verdict for key, verdict in verdicts(tmp_path, table).items() if verdict != good.get(key)} == expected


NOTES = {
    "설명글": ('"""많은가."""', '"""주문이 많은가."""'),
    "주석": ("# 원 단위로 적는다", "# 원으로 적는다"),
    "타입 표기": ("def many(count, least=1):", "def many(count: int, least: int = 1) -> bool:"),
}


@pytest.mark.parametrize("name", NOTES)
def test_only_words_for_people_changed(tmp_path: Path, name: str) -> None:
    table = moved(tmp_path)
    change(tmp_path, *NOTES[name])
    assert sorted(verdicts(tmp_path, table).values()) == sorted([same_code.NOTES, *[same_code.SAME] * 3])


def test_a_name_from_another_road_is_the_same(tmp_path: Path) -> None:
    table = moved(tmp_path)
    change(tmp_path, "from foms.again import won\n", "from foms import helpers as h\n")
    change(tmp_path, "return won(price)", "return h.won(price)")
    assert set(verdicts(tmp_path, table).values()) == {same_code.SAME}


def test_a_local_name_never_hides_a_new_call(tmp_path: Path) -> None:
    old = "def a(n):\n    return n\n\n\ndef b(n):\n    return a(n)\n"
    table = moved(tmp_path, {OLD: old})
    change(tmp_path, "def b(n):", "def b(n, a=abs):")
    assert verdicts(tmp_path, table)["b"] == same_code.DIFFERENT


def test_wrong_inside_reaches_every_caller_in_a_circle(tmp_path: Path) -> None:
    old = "TOP = 3\n\n\ndef a(n):\n    return n and b(n - 1)\n\n\ndef b(n):\n    return n and a(n - TOP)\n"
    table = moved(tmp_path, {OLD: old})
    assert set(verdicts(tmp_path, table).values()) == {same_code.SAME}
    change(tmp_path, "TOP = 3", "TOP = 4")
    assert verdicts(tmp_path, table) == {"TOP": same_code.DIFFERENT, "a": same_code.CALLS, "b": same_code.CALLS}


def test_what_the_table_changed_is_told_apart(tmp_path: Path) -> None:
    files = {**FILES, "foms/core.py": "def won(n):\n    return format(n, ',') + '원'\n"}
    table = moved(tmp_path, files, {"keep_calling": {"foms.again:won": "foms.core:won"}, "drop_decorators": ["checked"]})
    assert verdicts(tmp_path, table) == {
        "LIMIT": same_code.SAME, "many": same_code.DECLARED, "label": same_code.DECLARED, "saved": same_code.DECLARED}


def test_another_place_with_the_very_same_body_is_the_same(tmp_path: Path) -> None:
    files = {**FILES, "foms/core.py": "def won(n):\n    return f'{n:,}원'\n"}
    table = moved(tmp_path, files, {"keep_calling": {"foms.again:won": "foms.core:won"}})
    assert set(verdicts(tmp_path, table).values()) == {same_code.SAME}


def test_a_second_box_is_not_the_same_box(tmp_path: Path) -> None:
    old = "BOX = {}\n\n\ndef put(key):\n    BOX[key] = 1\n"
    table = moved(tmp_path, {OLD: old}, {"moves": {NEW: {"about": "", "from": [f"{OLD}:put"]}}})
    assert verdicts(tmp_path, table) == {"put": same_code.SAME}
    change(tmp_path, "from foms.old import BOX\n", "BOX = {}\n")
    assert verdicts(tmp_path, table)["put"] == same_code.CALLS


def test_things_to_look_at_are_listed(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    old = 'BOX = {}\nprint("읽힘")\n\n\n@bp.route("/a")\ndef put(key):\n    global LAST\n    LAST = __name__\n\n\nLAST = ""\nbp = BOX\n'
    table = build(tmp_path, {OLD: old, "foms/user.py": 'WHERE = "foms.old.put"\n'})
    same_code.main([str(table)], tmp_path)
    said = capsys.readouterr().out
    for line in ("모듈에 담아 둔 값", "읽을 때 도는 줄", "이름으로 등록하는", "global 로 고치는", "파일 자리에 따라", "글자로 적은 곳: foms/user.py:1"):
        assert line in said


def test_old_code_comes_from_a_commit_after_it_is_gone(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    table = moved(tmp_path)
    who = ["-c", "user.name=t", "-c", "user.email=t@example.com"]
    for command in (["init", "-q"], ["add", "."], [*who, "commit", "-q", "-m", "old"]):
        subprocess.run(["git", "-C", str(tmp_path), *command], check=True, capture_output=True)
    (tmp_path / OLD).unlink()
    assert same_code.main([str(table)], tmp_path) == 1
    assert same_code.main([str(table), "--old", "HEAD"], tmp_path) == 0
    assert "가운데 같음 3(" in capsys.readouterr().out
    assert same_code.main([str(table), "--old", "no-such-commit"], tmp_path) == 1


def test_different_code_still_ends_well(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    table = moved(tmp_path)
    change(tmp_path, "least=1", "least=0")
    assert same_code.main([str(table)], tmp_path) == 0
    said = capsys.readouterr().out
    assert "-def many(count, least=1):" in said
    assert "+def many(count, least=0):" in said
    assert "같음 2(" in said
