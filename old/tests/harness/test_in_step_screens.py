"""옛 화면 스크립트 · 템플릿 · CSS 만 고치고 새 코드를 그대로 두면 in_step.py 가 알아채는지 본다."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from tests.support.moving_code import FILES, MOVES, NEW, OLD
from tests.support.two_codes import FOLDER, TABLE, TwoCodes
from tools.qa import in_step, in_step_now

MANY = f"{OLD}:many → {NEW}:many"
MORE = ("count < LIMIT", "count <= LIMIT")

Said = pytest.CaptureFixture[str]


# 화면 스크립트

JS = "static/js/sample.js"
TS = "frontend/sample/sample.ts"
SCRIPT_FILES = {
    JS: "(function () {\n  'use strict';\n  var LIMIT = 3;\n  function many(count) {\n    return count > LIMIT;\n  }\n  function shown(count) { return many(count) ? '많음' : count; }\n  shown(1);\n})();\n",
    TS: "const LIMIT = 3;\n\n/** 많은가. */\nexport function many(count: number): boolean {\n  return count > LIMIT;\n}\n\n"
        "export function shown(count: number): string | number { return many(count) ? '많음' : count; }\n",
}
SCRIPT_MOVES = {TS: {"from": [f"{JS}:{name}" for name in ("LIMIT", "many", "shown")]}}
needs_node = pytest.mark.skipif(not (in_step.ROOT / "node_modules/vite").is_dir(), reason="node_modules 가 있어야 화면 스크립트를 견준다")


@pytest.fixture
def scripts(tmp_path: Path) -> TwoCodes:
    made = TwoCodes(tmp_path, SCRIPT_FILES, {"moves": SCRIPT_MOVES})
    made.git("add", ".")
    assert made.run("seen", FOLDER, "--area", "공용 틀 · 로그인") == 0
    return made


@needs_node
def test_script_fix_is_copied(scripts: TwoCodes) -> None:
    assert scripts.run() == 0
    scripts.change(JS, "count > LIMIT", "count >= LIMIT")
    assert scripts.gaps() == [f"{JS}:many → {TS}:many"]
    assert scripts.run("copy", TABLE) == 0
    assert "/** 많은가. */\nexport function many(count: number): boolean {\n  return count >= LIMIT;\n}" in scripts.read(TS)
    assert scripts.run() == 0


@needs_node
def test_script_copy_does_not_leave_a_broken_file(scripts: TwoCodes) -> None:
    scripts.change(TS, "return count > LIMIT;", "return (count > LIMIT);")
    assert scripts.run("seen", FOLDER) == 0
    scripts.change(JS, "return count > LIMIT;", "var over = count; return over > LIMIT;")
    assert scripts.run("copy", TABLE) == 0
    assert "export function many(count) {\n  const over = count; return over > LIMIT;\n}" in scripts.read(TS)
    assert scripts.run() == 0


@needs_node
def test_same_script_fix_asks_only_for_the_ledger(scripts: TwoCodes) -> None:
    scripts.change(JS, "count > LIMIT", "count >= LIMIT")
    scripts.change(TS, "count > LIMIT", "count >= LIMIT")
    assert scripts.gaps() == ["rows"]
    assert scripts.run("seen", FOLDER, "rows") == 0
    assert scripts.run() == 0


@needs_node
def test_script_left_out_of_the_table(scripts: TwoCodes) -> None:
    scripts.change(JS, "  shown(1);", "  shown(2);")
    assert scripts.gaps() == [JS]
    assert scripts.run("seen", FOLDER, JS) == 0
    assert scripts.run() == 0


def test_moves_between_new_scripts_are_passed_over(tmp_path: Path, capsys: Said) -> None:
    shared = "frontend/shell/sample.ts"
    made = TwoCodes(tmp_path, {TS: SCRIPT_FILES[TS], shared: SCRIPT_FILES[TS]}, {"moves": {shared: {"from": [f"{TS}:many"]}}})
    made.git("add", ".")
    assert made.run() == 0
    assert f"보지 않은 구역: {FOLDER}" in capsys.readouterr().out


@needs_node
def test_only_the_old_rows_of_a_mixed_table_are_compared(tmp_path: Path) -> None:
    shared = "frontend/shell/sample.ts"
    moves = {**SCRIPT_MOVES, shared: {"from": [f"{TS}:many"]}}
    made = TwoCodes(tmp_path, {**SCRIPT_FILES, shared: SCRIPT_FILES[TS]}, {"moves": moves})
    made.git("add", ".")
    assert made.run("seen", FOLDER, "--area", "공용 틀 · 로그인") == 0
    made.change(JS, "count > LIMIT", "count >= LIMIT")
    assert made.gaps() == [f"{JS}:many → {TS}:many"]


@needs_node
def test_scripts_without_node_are_told(scripts: TwoCodes, monkeypatch: pytest.MonkeyPatch, capsys: Said) -> None:
    monkeypatch.setattr(in_step_now.shutil, "which", lambda name: None)
    assert scripts.run() == 0, "바뀌지 않았으면 node 를 부르지 않는다"
    scripts.change(JS, "count > LIMIT", "count >= LIMIT")
    assert scripts.run() == 1
    assert "npm ci" in capsys.readouterr().out


# 템플릿 안에 든 스크립트

PAGE, SCREEN = "templates/old.html", "templates/sample/page.html"
PAGE_FILES = {
    PAGE: "<p>{{ title }}</p>\n<script>\nconst LIMIT = {{ limit }};\nfunction many(count) { return count > LIMIT; }\nfunction left() { return 1; }\n</script>\n",
    SCREEN: '<p data-most="{{ limit }}">{{ title }}</p>\n',
    TS: "const LIMIT = Number(document.querySelector<HTMLElement>('[data-most]')?.dataset.most);\n"
        "export function many(count: number): boolean { return count > LIMIT; }\n",
}
IN_PAGE = f"{PAGE}#1:many → {TS}:many"


@pytest.fixture
def in_page(tmp_path: Path) -> TwoCodes:
    # 새 구역의 폴더가 있어야 templates/sample 도 새 코드로 친다.
    made = TwoCodes(tmp_path, {**PAGE_FILES, "foms/areas/sample/__init__.py": ""}, {"moves": {TS: {"from": [f"{PAGE}#1:LIMIT", f"{PAGE}#1:many"]}}, "screens": ["templates/sample/*.html"]})
    made.git("add", ".")
    assert made.run("seen", FOLDER, "--area", "공용 틀 · 로그인") == 0
    assert made.run() == 0
    return made


@needs_node
def test_fix_inside_a_template_script_is_found(in_page: TwoCodes, capsys: Said) -> None:
    in_page.change(PAGE, "count > LIMIT", "count >= LIMIT")
    assert in_page.gaps() == [IN_PAGE, PAGE]
    capsys.readouterr()
    assert in_page.run() == 1
    assert len(re.findall(rf"git diff \w+ {PAGE}\n", capsys.readouterr().out)) == 2, "두 곳 모두 무엇이 바뀌었는지 보는 명령을 준다"
    in_page.change(TS, "count > LIMIT", "count >= LIMIT")
    assert in_page.gaps() == ["rows", PAGE]
    assert in_page.run("seen", FOLDER) == 0
    assert in_page.run() == 0


@needs_node
def test_template_script_fix_is_copied(in_page: TwoCodes) -> None:
    in_page.change(PAGE, "count > LIMIT", "count >= LIMIT")
    in_page.run("copy", TABLE)
    assert "return count >= LIMIT;" in in_page.read(TS)
    assert "Number(document.querySelector" in in_page.read(TS)
    assert in_page.run("seen", FOLDER, PAGE) == 0, "템플릿은 스크립트 말고도 볼 것이 있어 따로 확인한다"
    assert in_page.run() == 0


@needs_node
def test_value_is_read_from_the_attribute_the_new_screen_has(in_page: TwoCodes) -> None:
    in_page.change(PAGE, "count > LIMIT", "count > {{ limit }}")
    in_page.run("copy", TABLE)
    assert "count > Number(document.querySelector<HTMLElement>('[data-most]')?.dataset.most)" in in_page.read(TS)


@needs_node
def test_template_script_left_out_of_the_table(in_page: TwoCodes) -> None:
    """표에 없는 부분은 템플릿을 볼 때 알린다. 몇 번째 스크립트인지로 또 알리지 않는다."""
    in_page.change(PAGE, "return 1;", "return 2;")
    assert f"{PAGE}#1" not in in_page.gaps()
    assert PAGE in in_page.gaps()


@needs_node
def test_value_dropped_from_the_new_screen_is_found(in_page: TwoCodes) -> None:
    """스크립트는 그대로여도, 새 템플릿의 data-* 가 다른 값을 찍으면 화면이 달라진다."""
    in_page.change(SCREEN, "{{ limit }}", "{{ other }}")
    assert in_page.gaps() == [f"{PAGE}#1:LIMIT → {TS}:LIMIT"]


# 템플릿과 CSS 가 함께 적힌 표


@pytest.mark.parametrize("path", ["templates/old.html", "static/css/old.css", "static/js/old.js"])
def test_changed_file_that_is_not_python_is_told(tmp_path: Path, path: str) -> None:
    made = TwoCodes(tmp_path, {**FILES, path: ".row { color: red; }\n"}, {"moves": MOVES})
    made.move()
    made.write(path, ".row { color: blue; }\n")
    assert made.gaps() == [path]


def test_sheets_in_a_table_are_passed_over(tmp_path: Path) -> None:
    """템플릿과 CSS 는 다른 도구가 견준다. 여기서는 새 파일이 생겼다고 되풀이해 알리지 않고, 파이썬 줄은 그대로 견준다."""
    page, style = "templates/sample/page.html", "frontend/sample/css/page.css"
    olds = {"templates/old.html": "<b>{{ rows }}</b>\n", "static/css/old.css": ".row { color: red; }\n"}
    moves = {**MOVES, page: {"from": ["templates/old.html"]}, style: {"from": ["static/css/old.css"]}}
    made = TwoCodes(tmp_path, {**FILES, **olds}, {"moves": moves})
    made.move()
    made.write(page, olds["templates/old.html"])
    made.write(style, olds["static/css/old.css"])
    made.git("add", ".")
    assert made.run() == 0
    assert made.run("seen", FOLDER) == 0
    assert made.run() == 0
    made.write(page, "<i>{{ rows }}</i>\n")
    assert made.run() == 0
    made.change(OLD, *MORE)
    assert made.gaps() == [MANY]
