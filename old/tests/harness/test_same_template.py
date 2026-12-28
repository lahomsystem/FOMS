# smoke-select: repo-guard
"""템플릿을 견주는 도구는 틀리게 옮긴 것을 '같음'이라 하지 않고, 화면에 안 나오는 차이는 봐준다."""
from __future__ import annotations

from pathlib import Path

import pytest

from tests.support.moving_templates import ASSETS, FILES, NEW, OLD, ROWS, moved, verdicts, wrong_copies
from tools.qa import same_template
from tools.qa.template_judge import DECLARED, DIFFERENT, GONE, SAME, SPACES


def change(root: Path, before: str, after: str, path: str = NEW) -> None:
    text = (root / path).read_text(encoding="utf-8")
    assert text.count(before) == 1, before
    (root / path).write_text(text.replace(before, after), encoding="utf-8")


@pytest.mark.parametrize("ending", ["\n", "\r\n"])
def test_what_the_tool_moved_is_the_same(tmp_path: Path, ending: str) -> None:
    assert set(verdicts(tmp_path, moved(tmp_path, ending=ending)).values()) == {SAME}


def test_swapped_assets_are_only_declared(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    table = moved(tmp_path, {"assets": ASSETS})
    assert verdicts(tmp_path, table) == {NEW: DECLARED, ROWS: SAME}
    capsys.readouterr()
    assert same_template.main([str(table)], tmp_path) == 0
    out = capsys.readouterr().out
    assert "css/board-more.css" in out
    assert "표대로만 다름 1(" in out


#: 일부러 틀리게 옮긴 것 → (바꿀 글, 틀린 글, 파일, 판정)
WRONG = {
    "속성 빠짐": (' title="많음"', "", ROWS, DIFFERENT),
    "조건 뒤집힘": ("{% if order.late %}", "{% if not order.late %}", ROWS, DIFFERENT),
    "부등호": ("order.count > 3", "order.count >= 3", ROWS, DIFFERENT),
    "필터 빠짐": ("|upper", "", ROWS, DIFFERENT),
    "값 하나": ("'warm'", "'cool'", NEW, DIFFERENT),
    "조각을 두 번": ("{% include 'board/_rows.html' %}\n", "{% include 'board/_rows.html' %}\n" * 2, NEW, DIFFERENT),
    "조각을 for 바깥으로": ("{% include 'board/_rows.html' %}\n  {% endfor %}", "{% endfor %}\n{% include 'board/_rows.html' %}", NEW, DIFFERENT),
    "없던 빈칸이 생김": ("<b>{{", "<b> {{", ROWS, DIFFERENT),
    "있던 빈칸이 없어짐": ("</b> <i>", "</b><i>", ROWS, DIFFERENT),
    "따옴표 안의 빈칸": ('class="row ', 'class="row  ', ROWS, DIFFERENT),
    "들여쓰기만": ("    <b>{{", "  <b>{{", ROWS, SPACES),
    "Jinja 안의 빈칸": ("{{ order.id }}", "{{order.id}}", ROWS, SAME),
    "Jinja 주석": ("주문 줄.", "주문 한 줄.", ROWS, SAME),
    "묶음 이름": ("dist/board.js", "dist/bord.js", NEW, DIFFERENT),
}


@pytest.mark.parametrize("name", WRONG)
def test_wrong_moves_get_their_verdict(tmp_path: Path, name: str) -> None:
    before, after, path, expected = WRONG[name]
    table = moved(tmp_path, {"assets": ASSETS} if name == "묶음 이름" else None)
    change(tmp_path, before, after, path)
    assert verdicts(tmp_path, table)[NEW] == expected


@pytest.mark.parametrize("path", [NEW, ROWS])
def test_many_wrong_copies_are_all_caught(tmp_path: Path, path: str) -> None:
    table = moved(tmp_path)
    good = (tmp_path / path).read_text(encoding="utf-8")
    missed, count = [], 0
    for kind, line, copy in wrong_copies(good, 60, 1):
        (tmp_path / path).write_text(copy, encoding="utf-8")
        count += 1
        if verdicts(tmp_path, table)[NEW] != DIFFERENT:
            missed.append(f"{kind} {line}")
    assert count > 30
    assert missed == []


def test_a_changed_macro_file_is_different(tmp_path: Path) -> None:
    table = moved(tmp_path, {"moves": {NEW: {"from": [OLD]}, "templates/board/macros.html": {"from": ["templates/macros.html"]}}})
    assert set(verdicts(tmp_path, table).values()) == {DECLARED, SAME}
    change(tmp_path, "원{%", "won{%", "templates/board/macros.html")
    assert set(verdicts(tmp_path, table).values()) == {DIFFERENT}


def test_a_shared_piece_may_keep_the_old_name(tmp_path: Path) -> None:
    """표에 없는 조각은 옛 매크로 파일을 그대로 불러도 된다. 그 파일을 지우면 다름이다."""
    pager = {"templates/partials/pager.html": "{% import 'macros.html' as money %}<nav>{{ money.money(1) }}</nav>\n"}
    table = moved(tmp_path, {"moves": {NEW: {"from": [OLD]}, "templates/board/macros.html": {"from": ["templates/macros.html"]}}}, pager)
    assert verdicts(tmp_path, table)[NEW] == DECLARED
    (tmp_path / "templates/board/macros.html").rename(tmp_path / "templates/board/other.html")
    assert verdicts(tmp_path, table)[NEW] == DIFFERENT


def test_a_name_that_no_longer_reaches_is_different(tmp_path: Path) -> None:
    """글자가 모두 같아도 set 을 include 안으로 옮기면 바깥에서 그 값을 못 읽는다."""
    table = moved(tmp_path)
    change(tmp_path, "{% set tone = 'warm' %}\n", "{% include 'board/_tone.html' %}\n")
    (tmp_path / "templates/board/_tone.html").write_text("{% set tone = 'warm' %}\n", encoding="utf-8")
    assert verdicts(tmp_path, table)[NEW] == DIFFERENT


def test_gone_and_new_files_and_the_old_tree(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    table = moved(tmp_path / "repo")
    root, kept = tmp_path / "repo", tmp_path / "kept"
    for name in FILES:
        (kept / name).parent.mkdir(parents=True, exist_ok=True)
        (kept / name).write_text(FILES[name], encoding="utf-8")
    (root / OLD).unlink()
    (root / "templates/board/extra.html").write_text("<p></p>\n", encoding="utf-8")
    capsys.readouterr()
    assert same_template.main([str(table)], root) == 1
    assert same_template.main([str(table), "--old", str(kept)], root) == 0
    assert "[새것] templates/board/extra.html" in capsys.readouterr().out
    (root / ROWS).unlink()
    assert same_template.main([str(table), "--old", str(kept)], root) == 0
    assert f"[{GONE}]" in capsys.readouterr().out


def split(root: Path, first: int, last: int, switch: str = "board", path: str = OLD) -> None:
    """옛 템플릿의 그 줄들을 갈림 줄로 감싼다. 줄 수가 그대로여서 표를 고치지 않아도 된다."""
    lines = (root / path).read_text(encoding="utf-8").splitlines(keepends=True)
    lines[first - 1] = f"{{% if area_is_new('{switch}') %}}<p>새 화면</p>{{% else %}}{lines[first - 1]}"
    lines[last - 1] = lines[last - 1].removesuffix("\n") + "{% endif %}\n"
    (root / path).write_text("".join(lines), encoding="utf-8")


SPLITS = {"싣는 태그": (4, 5), "글 가운데": (9, 9), "조각을 부르는 줄": (21, 21), "for 통째로": (10, 19), "떼어 낸 조각 안": (13, 17)}


@pytest.mark.parametrize("first, last", SPLITS.values(), ids=SPLITS.keys())
def test_our_own_switch_around_old_lines_changes_nothing(tmp_path: Path, first: int, last: int) -> None:
    table = moved(tmp_path, {"assets": ASSETS})
    split(tmp_path, first, last)
    if first == 10:  # 새 파일이 떼어 낸 줄이 감싼 줄 안에 통째로 들어 있다
        split(tmp_path, 12, 12)
    assert verdicts(tmp_path, table) == {NEW: DECLARED, ROWS: SAME}


@pytest.mark.parametrize("before, after", [("많음", "적음"), ("order.done %}\n    <em>끝남", "order.late %}\n    <em>끝남")])
def test_a_change_inside_our_own_switch_is_different(tmp_path: Path, before: str, after: str) -> None:
    table = moved(tmp_path)
    split(tmp_path, 13, 17)
    assert set(verdicts(tmp_path, table).values()) == {SAME}
    change(tmp_path, before, after, OLD)
    assert set(verdicts(tmp_path, table).values()) == {DIFFERENT}


@pytest.mark.parametrize("condition", ["area_is_new('calendar')", "not area_is_new('board')", "area_is_new('board') and tone", "is_new('board')"])
def test_another_condition_is_not_taken_off(tmp_path: Path, condition: str) -> None:
    table = moved(tmp_path)
    split(tmp_path, 9, 9)
    change(tmp_path, "area_is_new('board')", condition, OLD)
    assert verdicts(tmp_path, table)[NEW] == DIFFERENT


def test_a_switch_inside_the_new_file_stays(tmp_path: Path) -> None:
    table = moved(tmp_path)
    split(tmp_path, 3, 3, path=ROWS)
    assert set(verdicts(tmp_path, table).values()) == {DIFFERENT}


def test_a_shared_frame_that_carries_our_switch_is_the_same(tmp_path: Path) -> None:
    """새 화면도 공용 틀을 그대로 부른다. 틀 안에 우리 갈림 줄이 있어도 두 화면이 부르는 틀은 같다."""
    table = moved(tmp_path)
    split(tmp_path, 1, 1, path="templates/base.html")
    split(tmp_path, 1, 1, path="templates/partials/pager.html")
    assert set(verdicts(tmp_path, table).values()) == {SAME}
