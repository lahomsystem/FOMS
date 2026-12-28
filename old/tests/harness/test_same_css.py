# smoke-select: repo-guard
"""CSS 를 견주는 도구는 틀리게 옮긴 규칙과 화면이 달라지는 차례를 '같음'이라 하지 않는다."""
from __future__ import annotations

from collections import Counter
from pathlib import Path

import pytest

from tests.support.moving_styles import BOARD, COMMON, MAIN, NEW, OLD, build, judged, moved, order_only
from tests.support.wrong_styles import CHANGES, wrong_sheets
from tools.qa import same_css
from tools.qa.css_order import overlaps, weight
from tools.qa.template_judge import DECLARED, DIFFERENT, GONE, NEW as ADDED, REORDERED, SAME

PLAIN = BOARD.replace("../img", "/static/img")


def change(root: Path, before: str, after: str) -> None:
    text = (root / NEW).read_text(encoding="utf-8")
    assert text.count(before) == 1, before
    (root / NEW).write_text(text.replace(before, after), encoding="utf-8")


#: 일부러 틀리게 옮긴 것 → (바꿀 글, 틀린 글, 판정)
WRONG = {
    "선언 빠짐": ("; margin: 0 4px", "", DIFFERENT),
    "값": ("0 4px", "0 5px", DIFFERENT),
    "important": (" !important", "", DIFFERENT),
    "선언 차례": ("padding-top: 1px; padding: 2px;", "padding: 2px; padding-top: 1px;", DIFFERENT),
    "선택자 이음": ("> .bd-cell:hover", ".bd-cell:hover", DIFFERENT),
    "선택자 하나 빠짐": (".bd-row.is-late, ", "", DIFFERENT),
    "조건": ("600px", "601px", DIFFERENT),
    "안쪽 조건": ("(display: grid) {", "(display: flex) {", DIFFERENT),
    "움직임": ("opacity: 0;", "opacity: 0.5;", DIFFERENT),
    "따옴표 안": ("/* 글 */", "/* 말 */", DIFFERENT),
    "다른 그림": ("/static/img/a.png", "/static/img/b.png", DIFFERENT),
    "규칙 빠짐": (".bd-old { color: gray; }\n", "", GONE),
}


@pytest.mark.parametrize("name", WRONG)
def test_a_wrong_copy_is_caught(tmp_path: Path, name: str) -> None:
    before, after, verdict = WRONG[name]
    table = moved(tmp_path, files={OLD: PLAIN})
    change(tmp_path, before, after)
    assert judged(tmp_path, table)[0][0] == verdict


#: 화면이 그대로인 차이 → (바꿀 글, 바꾼 글)
HARMLESS = {
    "주석": ("/* 늦은 줄 */", "/* 늦은 주문 */"), "빈칸": (".bd-row { color: red; margin: 0 4px; }", ".bd-row{color:red;margin:0  4px}"),
    "선택자 빈칸": (".bd-row > .bd-cell", ".bd-row>.bd-cell"), "줄바꿈": (".bd-old {", ".bd-old\n{"),
}


@pytest.mark.parametrize("name", HARMLESS)
def test_a_harmless_difference_is_the_same(tmp_path: Path, name: str) -> None:
    table = moved(tmp_path, files={OLD: PLAIN})
    change(tmp_path, *HARMLESS[name])
    assert judged(tmp_path, table) == [(SAME, "")]


def test_a_new_rule_is_reported(tmp_path: Path) -> None:
    table = moved(tmp_path, files={OLD: PLAIN})
    change(tmp_path, ".bd-old {", ".bd-new { top: 0; }\n.bd-old {")
    assert [verdict for verdict, _ in judged(tmp_path, table)] == [SAME, ADDED]


@pytest.mark.parametrize(("one", "two", "verdict"), [
    (".a { color: red; }", ".b { color: blue; }", REORDERED),
    (".a { color: red; }", ".b { top: 0; }", SAME),
    (".a { color: red; }", ".b { color: red; }", SAME),
    (".a { color: red; }", ".b .c { color: blue; }", SAME),
    (".a { color: red; }", ".b { color: blue !important; }", SAME),
    (".a { margin-top: 1px; }", ".b { margin: 0; }", REORDERED),
    (".a { margin-top: 1px; }", ".b { margin-left: 0; }", SAME),
    (".a { border: 0; }", ".b { border-radius: 4px; }", SAME),
    (".a { word-wrap: normal; }", ".b { overflow-wrap: anywhere; }", REORDERED),
    (".a { flex: 1; }", ".b { flex-direction: column; }", SAME),
    (".a { all: unset; }", ".b { color: blue; }", REORDERED),
    (".a::before { color: red; }", ".a::after { color: blue; }", SAME),
    ("#a { color: red; }", "#b { color: blue; }", SAME),
    ("@media print { .a { color: red; } }", ".a { color: blue; }", REORDERED),
    ("@keyframes x { from { top: 0; } }", "@keyframes x { from { top: 1px; } }", REORDERED),
])
def test_order_matters_only_when_the_screen_can_change(tmp_path: Path, one: str, two: str, verdict: str) -> None:
    assert order_only(tmp_path, f"{one}\n{two}\n", f"{two}\n{one}\n") == verdict


def test_order_between_files_follows_what_the_screen_loads(tmp_path: Path) -> None:
    table = build(tmp_path, [f"{COMMON}:.cm-chip", OLD], {COMMON: ".cm-chip { color: red; }\n", OLD: ".bd { color: blue; }\n",
                  NEW: ".cm-chip { color: red; }\n.bd { color: blue; }\n"}, loads={"old": [OLD, COMMON]})
    assert REORDERED in [verdict for verdict, _ in judged(tmp_path, table)]


def test_a_file_the_screen_does_not_load_is_noted(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    table = moved(tmp_path)
    (tmp_path / MAIN).write_text("/* 비었음. */\n", encoding="utf-8")
    capsys.readouterr()
    assert same_css.main([str(table)], tmp_path) == 0
    out = capsys.readouterr().out
    assert f"새 화면이 싣지 않는 파일: {NEW}" in out
    assert "표대로만 다름 1(" in out


def test_the_command_reads_the_old_css_from_a_folder(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    before, now = tmp_path / "before", tmp_path / "now"
    build(before)
    table = moved(now)
    (now / OLD).unlink()
    assert same_css.main([str(table)], now) == 1
    assert same_css.main([str(table), "--old", str(before)], now) == 0
    assert DECLARED in capsys.readouterr().out


def test_every_kind_of_wrong_copy_is_caught(tmp_path: Path) -> None:
    """종류마다 여러 개를 넣는다. 차례를 바꾼 것 가운데 화면이 그대로인 것만 '같음'이다."""
    table = moved(tmp_path, files={OLD: PLAIN})
    good = (tmp_path / NEW).read_text(encoding="utf-8")
    kinds, missed = Counter[str](), []
    for kind, what, text in wrong_sheets(NEW, good, 6):
        (tmp_path / NEW).write_text(text, encoding="utf-8")
        kinds[kind] += 1
        if {verdict for verdict, _ in judged(tmp_path, table)} == {SAME}:
            missed.append((kind, what))
    assert set(kinds) == set(CHANGES)
    assert sum(kinds.values()) > 40
    assert [row for row in missed if row[0] != "규칙 차례 바꾸기"] == []


@pytest.mark.parametrize(("selector", "expected"), [
    ("*", (0, 0, 0)), ("li", (0, 0, 1)), ("ul ol+li", (0, 0, 3)), ("h1 + *[rel=up]", (0, 1, 1)), ("li.red.level", (0, 2, 1)), ("#x34y", (1, 0, 0)),
    ("#s12:not(foo)", (1, 0, 1)), (".foo :is(.bar, #baz)", (1, 1, 0)), (":where(#a) p::before", (0, 0, 2)), ("a:hover", (0, 1, 1)),
    ("tr:nth-child(2n of .on)", (0, 2, 1))])
def test_weight_follows_the_css_rules(selector: str, expected: tuple[int, int, int]) -> None:
    assert weight(selector) == expected


@pytest.mark.parametrize(("one", "two", "expected"), [
    ("background", "background-color", True), ("border-color", "border-top", True), ("border-color", "border-width", False), ("border-left", "border-right", False),
    ("inset", "top", True), ("padding-inline", "padding-left", True), ("min-width", "width", False), ("font", "line-height", True), ("font-size", "font-weight", False),
    ("gap", "row-gap", True), ("grid-area", "grid-row-start", True), ("place-items", "align-items", True), ("align-items", "align-self", False),
    ("white-space", "text-wrap", True), ("overflow", "overflow-x", True), ("--a", "all", False), ("transition", "transform", False)])
def test_overlapping_properties(one: str, two: str, expected: bool) -> None:
    assert (overlaps(one, two), overlaps(two, one)) == (expected, expected)
