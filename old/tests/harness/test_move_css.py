# smoke-select: repo-guard
"""CSS 를 옮기는 도구는 규칙을 자르거나 빠뜨리지 않고, 새 화면이 쓰는 규칙을 가려 알려 준다."""
from __future__ import annotations

from pathlib import Path

import pytest

from tests.support.moving_styles import BOARD, COMMON, MAIN, NEW, OLD, build, judged, moved
from tools.qa import move_css
from tools.qa.css_names import Names, script_names, template_names, used
from tools.qa.template_judge import DECLARED, SAME


def run(root: Path, table: Path, capsys: pytest.CaptureFixture[str], *more: str) -> tuple[int, str]:
    capsys.readouterr()
    code = move_css.main([str(table), *more], root)
    return code, capsys.readouterr().out


def test_a_whole_file_keeps_every_letter(tmp_path: Path) -> None:
    table = moved(tmp_path, files={OLD: BOARD.replace("../img", "/static/img")})
    text = (tmp_path / NEW).read_text(encoding="utf-8")
    assert BOARD.replace("../img", "/static/img").strip() in text
    assert judged(tmp_path, table) == [(SAME, "")]


def test_a_relative_url_follows_the_new_folder(tmp_path: Path) -> None:
    table = moved(tmp_path)
    assert 'url("../../../static/img/a.png")' in (tmp_path / NEW).read_text(encoding="utf-8")
    (verdict, why), = judged(tmp_path, table)
    assert verdict == DECLARED
    assert "url 의 길" in why


@pytest.mark.parametrize(("pick", "wanted", "unwanted"), [
    (f"{OLD}:4-5", ["/* 늦은 줄 */", ".bd-row.is-late"], [".bd-pic", "color: red"]),
    (f"{OLD}:@13", [".bd-old"], [".bd-cell", ".bd-row"]),
    (f"{OLD}:.bd-row", ["color: red", "@media (max-width: 600px)", "color: green"], [".is-late", "@supports"]),
    (f"{OLD}:.bd-c*", ["@supports (display: grid)", "padding: 2px"], [".bd-row", "color: green"]),
    (f"{OLD}:@keyframes bd-spin", ["from { opacity: 0; }"], [".bd-tone"]),
])
def test_only_the_picked_rules_move(tmp_path: Path, pick: str, wanted: list[str], unwanted: list[str]) -> None:
    table = moved(tmp_path, [pick])
    text = (tmp_path / NEW).read_text(encoding="utf-8")
    assert [word for word in wanted if word not in text] == []
    assert [word for word in unwanted if word in text] == []
    assert judged(tmp_path, table) == [(SAME, "")]


@pytest.mark.parametrize(("moves", "more", "why"), [
    ([f"{OLD}:9-90"], {}, "옛 파일에 없는 줄"),
    ([f"{OLD}:.bd-nothing"], {}, "그 자리에 규칙이 없음"),
    (["static/css/none.css"], {}, "옛 파일이 없음"),
    ([OLD, f"{OLD}:.bd-old"], {}, "두 번 적은 규칙"),
    ([OLD], {"leaves": []}, "모르는 칸: leaves"),
    ([OLD], {"loads": {"olds": []}}, "loads 에는 old 와 new 만"),
])
def test_a_wrong_table_stops_with_the_reason(tmp_path: Path, capsys: pytest.CaptureFixture[str], moves: list[str], more: dict[str, object], why: str) -> None:
    code, out = run(tmp_path, build(tmp_path, moves, **more), capsys, "--write")
    assert (code, (tmp_path / NEW).exists()) == (1, False)
    assert why in out


def test_a_rule_is_never_cut_in_half(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, out = run(tmp_path, build(tmp_path, [f"{OLD}:1-3"], {OLD: ".a { top: 0; }\n.b {\n  top: 1px;\n}\n"}), capsys, "--write")
    assert (code, (tmp_path / NEW).exists()) == (1, False)
    assert "규칙 한가운데를 자름. .b 은 2-4줄" in out


@pytest.mark.parametrize(("text", "why"), [(".a { color: red;", "읽지 못함"), (".a { color: red; } }", "읽지 못함"), ('.a { content: "x; }\n', "읽지 못함")])
def test_broken_css_is_refused(tmp_path: Path, capsys: pytest.CaptureFixture[str], text: str, why: str) -> None:
    code, out = run(tmp_path, build(tmp_path, files={OLD: text}), capsys)
    assert code == 1
    assert why in out


def test_a_long_file_is_split_between_rules(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    long = "".join(f"/* {n} */\n.r{n} {{\n  top: {n}px;\n}}\n" for n in range(300)) + "@media print {\n" + "".join(f"  .p{n} {{ top: 0; }}\n" for n in range(600)) + "}\n"
    table = build(tmp_path, files={OLD: long})
    assert run(tmp_path, table, capsys, "--write")[0] == 0
    parts = sorted((tmp_path / NEW).parent.glob("page-*.css"))
    assert len(parts) >= 4
    assert max(part.read_text(encoding="utf-8").count("\n") for part in parts) <= 500
    assert "@import './page-1.css';" in (tmp_path / NEW).read_text(encoding="utf-8")
    assert judged(tmp_path, table) == [(SAME, "")]


def test_an_existing_file_is_kept_unless_forced(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    table = moved(tmp_path)
    (tmp_path / NEW).write_text("/* 손본 것 */", encoding="utf-8")
    code, out = run(tmp_path, table, capsys, "--write")
    assert (code, (tmp_path / NEW).read_text(encoding="utf-8")) == (1, "/* 손본 것 */")
    assert "덮지 않음" in out
    assert run(tmp_path, table, capsys, "--write", "--force")[0] == 0


def test_rules_are_sorted_by_who_uses_them(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    table = build(tmp_path, [OLD, f"{COMMON}:.cm-chip"])
    code, out = run(tmp_path, table, capsys)
    assert code == 0
    assert f"{COMMON}:@1 .cm-btn" in out.split("표에 없는 규칙")[1].split("옮기지만")[0]
    assert f"{COMMON}:@3 .cm-chip  ← templates/other.html" in out
    assert f"{OLD}:@13 .bd-old" in out.split("아무도 안 쓰는")[1].split("이어 붙여")[0]
    assert f"{OLD}:@12 .bd-tone-warm" in out.split("이어 붙여")[1]
    assert "bd-spin" not in out


@pytest.mark.parametrize("maker", ["el.className = 'bd-old' + '';", "el.className = 'bd-' + kind;", "x = `<b class=\"bd-${kind}\">`;"])
def test_a_name_another_screen_builds_is_not_called_unused(tmp_path: Path, capsys: pytest.CaptureFixture[str], maker: str) -> None:
    table = build(tmp_path, files={"static/js/other.js": maker})
    assert "아무도 안 쓰는" not in run(tmp_path, table, capsys)[1]


def test_left_rules_stay_behind(tmp_path: Path) -> None:
    table = moved(tmp_path, leave=[f"{OLD}:.bd-old"])
    assert ".bd-old" not in (tmp_path / NEW).read_text(encoding="utf-8")
    assert [verdict for verdict, _ in judged(tmp_path, table)] == [DECLARED]


def test_it_tells_which_import_is_missing(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    table = build(tmp_path, files={MAIN: "/* 현황판. */\n"})
    assert f"{MAIN}  @import './css/page.css';" in run(tmp_path, table, capsys)[1]


def test_names_are_read_from_templates_and_scripts() -> None:
    names = Names()
    template_names("""<i id="top" class="a {{ 'b' if x else 'c-d' }} e-{{ kind }} {% if y %}f{% endif %}" data-row-id="1"></i>{# class="no" #}
                      <script>q.classList.add('g'); // 'no2'\nr = `h-${k}__i`; s.dataset.menuOpen = 1;</script>""", names)
    script_names("el.closest('.j > #k'); name = 'm--' + tone;", names)
    for name in ("top", "a", "b", "c-d", "e-late", "f", "data-row-id", "g", "h-x__i", "data-menu-open", "j", "k", "m--warm"):
        assert names.has(name), name
    assert not any(map(names.has, ("no", "no2", "h-x", "zz")))
    assert names.guessed("e-late")
    assert not names.guessed("c-d")


@pytest.mark.parametrize(("selector", "expected"), [
    (".a .b", True), (".a .zz", False), (".a:not(.zz)", True), (":is(.zz, .a)", True), (":is(.zz)", False), ("[data-x] .a", True), ("[data-y]", False), ("div > p", True)])
def test_a_rule_is_needed_when_every_name_is_used(selector: str, expected: bool) -> None:
    assert used(selector, Names({"a", "b", "data-x"})) is expected
