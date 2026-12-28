# smoke-select: repo-guard
"""템플릿을 옮기는 도구는 글자를 바꾸지 않고, 떼면 뜻이 달라지는 범위는 까닭을 말하고 만들지 않는다."""
from __future__ import annotations

from pathlib import Path

import pytest

from tests.support.moving_templates import ASSETS, FILES, NEW, OLD, ROWS, build, moved, refusal
from tests.support.random_templates import trial
from tools.qa import move_template
from tools.qa.code_tree import Tree


def read(root: Path, path: str) -> str:
    return (root / path).read_bytes().decode("utf-8")


@pytest.mark.parametrize("ending", ["\n", "\r\n"])
def test_letters_stay_as_they_were(tmp_path: Path, ending: str) -> None:
    moved(tmp_path, ending=ending)
    lines = FILES[OLD].replace("\n", ending).splitlines(keepends=True)
    assert read(tmp_path, ROWS) == f"{{# 주문 줄.{ending}#}}" + "".join(lines[10:18])
    assert read(tmp_path, NEW) == (f"{{# 현황판 화면.{ending}#}}" + "".join(lines[:10])
                                   + "{% include 'board/_rows.html' %}" + ending + "".join(lines[18:]))
    assert read(tmp_path, OLD) == "".join(lines)


def test_names_and_assets_follow_the_table(tmp_path: Path) -> None:
    moved(tmp_path, {"assets": {**ASSETS, "js/board.js": ""}, "keep_calling": {"templates/partials/pager.html": "templates/shared/pager.html"}},
          {"templates/shared/pager.html": FILES["templates/partials/pager.html"]})
    page = read(tmp_path, NEW)
    assert page.count("dist/board.css") == 1
    assert "board-more" not in page
    assert "<script" not in page
    assert "{% include 'shared/pager.html' %}" in page


#: 떼면 뜻이 달라지는 범위 → (옛 글, 처음, 끝, 까닭에 든 말)
REFUSED = {
    "set": ("{% set a = 1 %}\n<p></p>\n{{ a }}\n", 1, 1, "이름 a 을 바깥에서 씀"),
    "macro": ("{% macro m() %}x{% endmacro %}\n<p></p>\n{{ m() }}\n", 1, 1, "매크로 m 을 바깥에서 씀"),
    "import": ("{% import 'macros.html' as money %}\n<p></p>\n{{ money.money(1) }}\n", 1, 1, "money 을 바깥에서 씀"),
    "block": ("<div>\n{% block k %}x{% endblock %}\n</div>\n", 2, 2, "block"),
    "extends": ("{% extends 'base.html' %}\n{% block content %}x{% endblock %}\n", 1, 1, "extends"),
    "block 안에서 읽는 set": ("{% set a = 1 %}\n{% block k %}{{ a }}{% endblock %}\n", 1, 1, "이름 a 을 바깥에서 씀"),
    "loop": ("{% for x in xs %}\n{{ loop.index }}\n{% endfor %}\n", 2, 2, "loop"),
    "caller": ("{% macro m() %}\n{{ caller() }}\n{% endmacro %}\n{% call m() %}x{% endcall %}\n", 2, 2, "caller"),
    "super": ("{% extends 'base.html' %}\n{% block head %}\n{{ super() }}\n{% endblock %}\n", 3, 3, "super"),
    "autoescape": ("{% autoescape false %}\n{{ a }}\n{% endautoescape %}\n", 2, 2, "autoescape"),
    "태그의 반쪽": ("{% if a %}\n<p></p>\n{% endif %}\n", 1, 2, ""),
}


@pytest.mark.parametrize("name", REFUSED)
def test_cuts_that_change_the_meaning_are_refused(tmp_path: Path, name: str) -> None:
    old, first, last, words = REFUSED[name]
    why = refusal(tmp_path, old, first, last)
    assert why
    assert any(words in line for line in why), why


#: 비슷해 보이지만 떼어도 되는 범위.
FINE = {
    "조각 안에서만 쓰는 set": ("<p></p>\n{% set a = 1 %}\n{{ a }}\n<p></p>\n", 2, 3),
    "바깥에서 정한 값": ("{% set a = 1 %}\n{{ a }}\n", 2, 2),
    "다시 정한 뒤에 읽기": ("{% set a = 1 %}\n{% set a = 2 %}\n{{ a }}\n", 1, 1),
    "for 의 값": ("{% for x in xs %}\n{{ x }}\n{% endfor %}\n", 2, 2),
    "for 째": ("{% for x in xs %}\n{{ loop.index }}\n{% endfor %}\n<p></p>\n", 1, 3),
    "빈칸을 지우는 경계": ("<b>a</b>  \n{%- if a %} x {% endif -%}\n  <i></i>\n", 2, 2),
    "매크로가 받은 값": ("{% macro m(a) %}\n{{ a }}\n{% endmacro %}\n{{ m(1) }}\n", 2, 2),
}


@pytest.mark.parametrize("name", FINE)
def test_harmless_cuts_are_accepted(tmp_path: Path, name: str) -> None:
    assert refusal(tmp_path, *FINE[name]) == []


def test_a_macro_other_files_take_is_not_cut(tmp_path: Path) -> None:
    old = "{% macro m() %}x{% endmacro %}\n<p></p>\n"
    user = {"templates/user.html": "{% from 'old.html' import m %}{{ m() }}\n"}
    assert any("다른 파일이 꺼내 씀" in line for line in refusal(tmp_path, old, 1, 1, user))


def test_random_cuts_draw_the_same_page(tmp_path: Path) -> None:
    """아무렇게나 만든 템플릿을 아무 데나 떼어, 도구가 받아 준 것은 그려서 옛것과 견준다."""
    tree = Tree(tmp_path)
    tried = [trial(seed, tree) for seed in range(600)]
    assert sum(taken for taken, _ in tried) > 100
    assert [text for _, text in tried if text] == []


#: 틀린 표 → 도구가 말하는 것
TABLES = {
    "없는 파일": ({NEW: {"from": ["templates/no.html"]}}, "templates/no.html"),
    "없는 줄": ({NEW: {"from": [f"{OLD}:20-99"]}}, "99"),
    "겹친 범위": ({NEW: {"from": [f"{OLD}:9-12"]}, ROWS: {"from": [f"{OLD}:11-18"]}}, "서로 걸치는"),
    "자리 둘": ({NEW: {"from": [f"{OLD}:9-12", f"{OLD}:14-15"]}}, "하나"),
}


@pytest.mark.parametrize("name", TABLES)
def test_wrong_tables_say_what_is_wrong(tmp_path: Path, name: str, capsys: pytest.CaptureFixture[str]) -> None:
    moves, words = TABLES[name]
    assert move_template.main([str(build(tmp_path, {"moves": moves}))], tmp_path) == 1
    assert words in capsys.readouterr().out


def test_nothing_is_written_without_write_or_over_a_file(tmp_path: Path) -> None:
    table = build(tmp_path)
    assert move_template.main([str(table)], tmp_path) == 0
    assert not (tmp_path / NEW).exists()
    assert not (tmp_path / ROWS).exists()
    (tmp_path / ROWS).parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / ROWS).write_text("먼저 있던 것", encoding="utf-8")
    assert move_template.main([str(table), "--write"], tmp_path) == 1
    assert read(tmp_path, ROWS) == "먼저 있던 것"
    assert not (tmp_path / NEW).exists()
    assert move_template.main([str(table), "--write", "--force"], tmp_path) == 0
    assert "먼저" not in read(tmp_path, ROWS)
