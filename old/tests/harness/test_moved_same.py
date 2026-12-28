# smoke-select: repo-guard
"""옛것과 달라진 함수는 까닭과 시험이 적혀 있어야만 넘어간다."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests.support import moving_styles, moving_templates
from tests.support.moving_code import MOVES, NEW, OLD, build
from tools.qa import move_code, moved_same

Said = pytest.CaptureFixture[str]
TEST = "tests/test_sample.py"
WHY = {"why": "하루에 보일 수를 바꿨다", "test": f"{TEST}::test_many"}
needs_node = pytest.mark.skipif(not (moved_same.ROOT / "node_modules/vite").is_dir(), reason="node_modules 가 있어야 화면 스크립트를 견준다")


def write(path: Path, content: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content if isinstance(content, str) else json.dumps(content, ensure_ascii=False), encoding="utf-8")


class Sample:
    """옮긴 함수가 든 작은 저장소."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.moves = root / moved_same.MOVES / "samples"
        assert move_code.main([str(build(root)), "--write"], root) == 0
        write(self.moves / "S1.json", {"moves": MOVES})
        write(root / TEST, "def test_many(): ...\n")

    def change(self, before: str, after: str) -> None:
        text = (self.root / NEW).read_text(encoding="utf-8")
        assert text.count(before) == 1, before
        write(self.root / NEW, text.replace(before, after))

    def reasons(self, reasons: object, table: str = "S1") -> None:
        write(self.moves / f"{table}.by_hand.json", reasons)

    def run(self, *words: str, area: str = "sample", kind: str = "py") -> int:
        return moved_same.main([area, "--kind", kind, *words], self.root)


@pytest.fixture
def sample(tmp_path: Path) -> Sample:
    return Sample(tmp_path)


def test_moved_code_needs_no_reason(sample: Sample, capsys: Said) -> None:
    assert sample.run() == 0
    assert "표 1개를 견줌 · 모자란 것 0개" in capsys.readouterr().out


def test_a_changed_function_fails_until_its_reason_is_written(sample: Sample, capsys: Said) -> None:
    sample.change("least=1", "least=0")
    assert sample.run() == 1
    assert f"[다름] {OLD}:many → {NEW}: 까닭이 없습니다" in capsys.readouterr().out
    sample.reasons({"many": WHY})
    assert sample.run() == 0


def test_the_callers_of_a_changed_value_need_no_reason_of_their_own(sample: Sample) -> None:
    """LIMIT 을 고치면 그것을 부르는 many 도 '부르는 것이 다름'이 된다. 까닭은 LIMIT 에만 적는다."""
    sample.change("LIMIT = 30", "LIMIT = 31")
    sample.reasons({"LIMIT": WHY})
    assert sample.run() == 0


def test_calling_something_else_needs_a_reason(sample: Sample, capsys: Said) -> None:
    """몸은 글자 하나 안 다른데, 불러온 이름이 다른 함수를 가리킨다."""
    sample.change("import won\n", "import dollar as won\n")
    assert sample.run() == 1
    said = capsys.readouterr().out
    assert f"[부르는 것이 다름] {OLD}:label → {NEW}: 까닭이 없습니다" in said
    assert "모자란 것 1개" in said


def test_a_different_helper_outside_the_table_needs_a_reason(tmp_path: Path, capsys: Said) -> None:
    """달라진 것이 표에 없는 짝이면, 까닭을 적을 자리는 그것을 부르는 함수뿐이다."""
    sample = Sample(tmp_path)
    write(sample.moves / "S1.json", {"moves": {NEW: {"from": [f"{OLD}:LIMIT", f"{OLD}:label", f"{OLD}:saved"]}}})
    sample.change("원 단위로", "원 단위로만")
    assert sample.run() == 0, "주석만 다르다"
    write(sample.moves / "S1.json", {"moves": {NEW: {"from": [f"{OLD}:saved"]}}})
    sample.change('" 받음"', '" 냄"')
    assert sample.run() == 1
    assert f"{OLD}:saved → {NEW}: 까닭이 없습니다" in capsys.readouterr().out


def test_a_function_that_was_dropped_needs_a_reason(sample: Sample, capsys: Said) -> None:
    sample.change("def saved(row)", "def kept(row)")
    assert sample.run() == 1
    assert f"[없어짐] {OLD}:saved" in capsys.readouterr().out


@pytest.mark.parametrize(("reason", "said"), [
    ({"why": "  ", "test": TEST}, "까닭(why)이 비어 있습니다"),
    ({"why": "바꿨다"}, "적은 시험 파일이 없습니다: (빈칸)"),
    ({"why": "바꿨다", "test": "tests/test_nowhere.py::test_many"}, "적은 시험 파일이 없습니다: tests/test_nowhere.py"),
    ({"why": "바꿨다", "test": OLD}, "적은 시험 파일이 없습니다"),
    ({"why": "바꿨다", "test": f"{TEST}::test_other"}, "그 시험이 없습니다: test_other"),
])
def test_a_weak_reason_does_not_count(sample: Sample, capsys: Said, reason: dict[str, str], said: str) -> None:
    sample.change("least=1", "least=0")
    sample.reasons({"many": reason})
    assert sample.run() == 1
    assert said in capsys.readouterr().out


def test_reasons_no_longer_needed_are_pointed_out(sample: Sample, capsys: Said) -> None:
    sample.reasons({"many": WHY, "never": WHY})
    assert sample.run() == 0
    said = capsys.readouterr().out
    assert "[알림] S1.by_hand.json 에서 지울 것: 'many' 는 이미 '같음' 입니다" in said
    assert "'never' 는 표에 없는 이름입니다" in said


def test_a_name_in_two_files_must_say_which(sample: Sample, capsys: Said) -> None:
    other, there = "foms/other.py", "foms/areas/sample/other.py"
    write(sample.root / other, "def many():\n    return 1\n")
    write(sample.root / there, "def many():\n    return 2\n")
    write(sample.moves / "S1.json", {"moves": {**MOVES, there: {"from": [f"{other}:many"]}}})
    sample.reasons({"many": WHY})
    assert sample.run() == 1
    assert "'many' 라는 이름이 2개입니다" in capsys.readouterr().out
    sample.reasons({f"{other}:many": WHY})
    assert sample.run() == 0


@pytest.mark.parametrize("broken", ["{", '["many"]', '{"many": "바꿨다"}'])
def test_a_broken_reason_file_fails(sample: Sample, capsys: Said, broken: str) -> None:
    sample.reasons(broken)
    assert sample.run() == 1
    assert "까닭을 적은 파일을 읽지 못했습니다: S1.by_hand.json" in capsys.readouterr().out


def test_a_wrong_table_fails(sample: Sample, capsys: Said) -> None:
    write(sample.moves / "S1.json", {"moves": {NEW: {"from": [f"{OLD}:nothing"]}}})
    assert sample.run() == 1
    assert f"옛 파일에 없는 이름: {OLD}:nothing" in capsys.readouterr().out
    write(sample.moves / "S1.json", "{")
    assert sample.run() == 1


def test_only_the_tables_of_the_area_are_compared(sample: Sample, capsys: Said) -> None:
    """다른 구역의 표 · 아직 옮기지 않은 표 · 작은 표들을 모은 합본은 견주지 않는다."""
    sample.change("least=1", "least=0")
    sample.reasons({"many": WHY})
    write(sample.moves / "S2.json", {"moves": {"foms/areas/sample/later.py": {"from": [f"{OLD}:many"]}}})
    write(sample.moves / "all.json", {"moves": {**MOVES, "foms/areas/sample/later.py": {"from": [f"{OLD}:many"]}}})
    write(sample.moves / "seen.json", {"area": "표본"})
    assert sample.run() == 0
    said = capsys.readouterr().out
    assert "새 파일이 아직 없어 견주지 않은 표: S2.json" in said
    assert "표 1개를 견줌" in said


def test_a_union_of_smaller_tables_is_left_out(sample: Sample, capsys: Said) -> None:
    sample.change("least=1", "least=0")
    half = {"moves": {NEW: {"from": [f"{OLD}:LIMIT", f"{OLD}:many"]}}}
    rest = {"moves": {NEW: {"from": [f"{OLD}:label", f"{OLD}:saved"]}}}
    whole = {"moves": {NEW: {"from": [*half["moves"][NEW]["from"], *rest["moves"][NEW]["from"]]}}}
    for name, table in {"S1": half, "S2": rest, "all": whole}.items():
        write(sample.moves / f"{name}.json", table)
    sample.reasons({"many": WHY})
    assert sample.run() == 0
    said = capsys.readouterr().out
    assert "표 2개를 견줌" in said
    assert "== samples/all.json" not in said


def test_a_union_as_small_as_its_only_table_is_left_out(sample: Sample, capsys: Said) -> None:
    """구역에 표가 하나뿐이라 합본과 줄이 같으면, 어느 컴퓨터에서나 까닭이 적힌 작은 표를 견준다."""
    sample.change("least=1", "least=0")
    sample.reasons({"many": WHY})
    (sample.moves / "S1.json").rename(sample.moves / "R1.json")
    (sample.moves / "S1.by_hand.json").rename(sample.moves / "R1.by_hand.json")
    write(sample.moves / "area-sample.json", {"moves": MOVES})
    assert sample.run() == 0
    said = capsys.readouterr().out
    assert "표 1개를 견줌" in said
    assert "== samples/area-sample.json" not in said


def test_another_area_in_the_same_table_is_not_judged(sample: Sample) -> None:
    sample.change("least=1", "least=0")
    write(sample.root / "foms/helpers2.py", "def plain():\n    return 1\n")
    write(sample.root / "foms/areas/second/plain.py", "def plain():\n    return 1\n")
    write(sample.moves / "S1.json", {"moves": {**MOVES, "foms/areas/second/plain.py": {"from": ["foms/helpers2.py:plain"]}}})
    assert sample.run(area="second") == 0
    assert sample.run() == 1


def test_an_area_without_tables_is_said_to_have_none(sample: Sample, capsys: Said) -> None:
    assert sample.run(area="nowhere") == 0
    assert "[알림] 견줄 py 표가 없습니다: nowhere" in capsys.readouterr().out


def test_the_table_folder_can_be_chosen(sample: Sample, tmp_path: Path) -> None:
    sample.change("least=1", "least=0")
    write(tmp_path / "elsewhere/S9.json", {"moves": {NEW: {"from": [f"{OLD}:label"]}}})
    assert sample.run() == 1
    assert sample.run("--tables", str(tmp_path / "elsewhere")) == 0


SCRIPT, TYPED = "static/js/list.js", "frontend/sample/list.ts"
OLD_SCRIPT = """const LIMIT = 3;
function few(rows) { return rows.length < LIMIT; }
function titles(rows) { return rows.map((row) => row.title); }
"""
NEW_SCRIPT = """export const LIMIT = 3;
export function few(rows: string[]): boolean { return rows.length < LIMIT; }
export function titles(rows: { title: string }[]): string[] { return rows.map((row) => row.title); }
"""


@pytest.fixture
def script(tmp_path: Path) -> Sample:
    sample = Sample(tmp_path)
    write(tmp_path / SCRIPT, OLD_SCRIPT)
    write(tmp_path / TYPED, NEW_SCRIPT)
    write(sample.moves / "S1.json", {"moves": {TYPED: {"about": "목록.", "from": [f"{SCRIPT}:LIMIT", f"{SCRIPT}:few", f"{SCRIPT}:titles"]}}})
    return sample


@needs_node
def test_moved_scripts_need_no_reason(script: Sample) -> None:
    assert script.run(kind="ts") == 0


@needs_node
@pytest.mark.parametrize("name", ["few", f"{SCRIPT}:few", "few@2", "@2"])
def test_a_changed_script_needs_a_reason(script: Sample, capsys: Said, name: str) -> None:
    write(script.root / TYPED, NEW_SCRIPT.replace("length < LIMIT", "length <= LIMIT"))
    assert script.run(kind="ts") == 1
    assert f"[다름] {SCRIPT}:few → {TYPED}: 까닭이 없습니다" in capsys.readouterr().out
    script.reasons({name: WHY})
    assert script.run(kind="ts") == 0


@needs_node
def test_a_script_calling_an_unknown_name_needs_a_reason(script: Sample, capsys: Said) -> None:
    """표에 없는 다른 이름을 부르면, 같은 일을 하는지는 사람이 적어야 한다."""
    write(script.root / SCRIPT, OLD_SCRIPT.replace("row.title);", "clean(row.title));"))
    write(script.root / TYPED, "import { tidy } from './tidy';\n" + NEW_SCRIPT.replace("row.title);", "tidy(row.title));"))
    assert script.run(kind="ts") == 1
    assert f"{SCRIPT}:titles → {TYPED}: 까닭이 없습니다" in capsys.readouterr().out


@needs_node
def test_a_dropped_script_needs_a_reason_and_a_wrong_table_fails(script: Sample, capsys: Said) -> None:
    write(script.root / TYPED, NEW_SCRIPT.replace("function titles", "function names"))
    assert script.run(kind="ts") == 1
    assert f"[없어짐] {SCRIPT}:titles" in capsys.readouterr().out
    script.reasons({"titles": WHY})
    assert script.run(kind="ts") == 0
    write(script.moves / "S1.json", {"moves": {TYPED: {"from": [f"{SCRIPT}:nothing"]}}})
    assert script.run(kind="ts") == 1
    assert "nothing 이 없다" in capsys.readouterr().out


# 템플릿과 CSS


@pytest.fixture(params=["html", "css"])
def sheets(request: pytest.FixtureRequest, tmp_path: Path) -> tuple[Path, str, str]:
    """옮긴 템플릿이나 CSS 가 든 작은 저장소: (저장소, 갈래, 새 파일). 표에는 다른 갈래의 줄도 섞여 있다."""
    kind, tool = request.param, {"html": moving_templates, "css": moving_styles}[request.param]
    table = tool.moved(tmp_path)
    moves = json.loads(table.read_text(encoding="utf-8"))["moves"]
    others = {"foms/areas/board/rows.py": {"from": ["foms/rows.py:rows"]}, "frontend/board/rows.ts": {"from": ["static/js/rows.js:rows"]}}
    write(tmp_path / moved_same.MOVES / "board/S1.json", {"moves": {**others, **moves}})
    table.unlink()
    return tmp_path, kind, tool.NEW


def test_moved_sheets_pass_in_a_mixed_table(sheets: tuple[Path, str, str], capsys: Said) -> None:
    root, kind, _ = sheets
    assert moved_same.main(["board", "--kind", kind], root) == 0
    assert "표 1개를 견줌 · 모자란 것 0개" in capsys.readouterr().out


class Sheet:
    """옛것과 다르게 고친 템플릿이나 CSS 가 든 작은 저장소. ``key`` 는 까닭을 적을 이름이다."""

    def __init__(self, root: Path, kind: str, new: str) -> None:
        self.root, self.kind, self.new = root, kind, new
        self.key = {"html": moving_templates.OLD, "css": moving_styles.OLD}[kind]
        self.text = (root / new).read_text(encoding="utf-8")
        write(root / new, self.text.replace('data-tone="' if kind == "html" else "is-late", "changed"))
        write(root / TEST, "def test_many(): ...\n")

    def reasons(self, reasons: object) -> None:
        write(self.root / moved_same.MOVES / "board/S1.by_hand.json", reasons)

    def run(self, area: str = "board") -> int:
        return moved_same.main([area, "--kind", self.kind], self.root)


@pytest.fixture
def sheet(sheets: tuple[Path, str, str]) -> Sheet:
    return Sheet(*sheets)


def test_a_changed_sheet_fails_without_a_reason(sheet: Sheet, capsys: Said) -> None:
    """견주는 도구는 다른 것이 있어도 0 으로 끝난다. 적은 글을 읽지 않으면 놓친다."""
    assert sheet.run() == 1
    assert f"{sheet.key} → {sheet.new}: 까닭이 없습니다" in capsys.readouterr().out
    assert sheet.run("second") == 0, "다른 구역은 이 표를 보지 않는다"


def test_a_changed_sheet_with_a_reason_passes_but_is_shown(sheet: Sheet, capsys: Said) -> None:
    sheet.reasons({sheet.key: WHY})
    assert sheet.run() == 0
    said = capsys.readouterr().out
    line = next(line for line in said.splitlines() if line.startswith("[알림] 한 번 볼 것: "))
    assert line.endswith(f"{sheet.key} → {sheet.new}: {WHY['why']}")
    assert "지울 것" not in said


@pytest.mark.parametrize(("reason", "said"), [
    ({"why": WHY["why"], "test": " "}, "적은 시험 파일이 없습니다: (빈칸)"),
    ({"why": " ", "test": WHY["test"]}, "까닭(why)이 비어 있습니다"),
])
def test_a_weak_reason_does_not_count_for_a_sheet(sheet: Sheet, capsys: Said, reason: dict[str, str], said: str) -> None:
    sheet.reasons({sheet.key: reason})
    assert sheet.run() == 1
    told = capsys.readouterr().out
    assert said in told
    assert "한 번 볼 것" not in told


def test_a_reason_counts_only_for_the_name_as_shown(sheet: Sheet, capsys: Said) -> None:
    sheet.reasons({sheet.key.rpartition("/")[2]: WHY, f"{sheet.key}:1": WHY, sheet.new: WHY})
    assert sheet.run() == 1
    said = capsys.readouterr().out
    assert f"{sheet.key} → {sheet.new}: 까닭이 없습니다" in said
    assert f"'{sheet.new}' 는 표에 없는 이름입니다" in said


def test_a_sheet_reason_no_longer_needed_is_pointed_out(sheet: Sheet, capsys: Said) -> None:
    write(sheet.root / sheet.new, sheet.text)
    sheet.reasons({sheet.key: WHY})
    assert sheet.run() == 0
    assert f"[알림] S1.by_hand.json 에서 지울 것: '{sheet.key}' 는 이미 '" in capsys.readouterr().out


def test_a_missing_template_needs_a_reason(tmp_path: Path, capsys: Said) -> None:
    table = moving_templates.moved(tmp_path)
    write(tmp_path / moved_same.MOVES / "board/S1.json", table.read_text(encoding="utf-8"))
    (tmp_path / moving_templates.ROWS).unlink()
    write(tmp_path / TEST, "def test_many(): ...\n")
    part = f"{moving_templates.OLD}:11-18"
    write(tmp_path / moved_same.MOVES / "board/S1.by_hand.json", {moving_templates.OLD: WHY})
    assert moved_same.main(["board", "--kind", "html"], tmp_path) == 1
    assert f"[모자람] S1.json: [없어짐] {part} → {moving_templates.ROWS}: 까닭이 없습니다" in capsys.readouterr().out
    write(tmp_path / moved_same.MOVES / "board/S1.by_hand.json", {moving_templates.OLD: WHY, part: WHY})
    assert moved_same.main(["board", "--kind", "html"], tmp_path) == 0


def test_what_is_left_around_a_cut_is_judged(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """떼고 남은 옛 템플릿이 달라졌으면 새 파일 자리에 괄호 글이 온다."""
    said = "[다름] templates/x.html → (둘레는 옮기지 않고 떼기만 함)"
    monkeypatch.setitem(moved_same.SHEETS, "html", lambda argv, root: print(said) or 0)
    judged = moved_same.judge_sheet(tmp_path / "S1.json", tmp_path, "html")
    assert [str(one) for one in judged] == [said]
    assert list(moved_same.lacking(judged, {}, ["board"], tmp_path)) == [f"{said}: 까닭이 없습니다"]


def test_a_broken_style_fails_whatever_is_written(tmp_path: Path, capsys: Said) -> None:
    table = moving_styles.moved(tmp_path)
    write(tmp_path / moved_same.MOVES / "board/S1.json", table.read_text(encoding="utf-8"))
    write(tmp_path / TEST, "def test_many(): ...\n")
    write(tmp_path / moved_same.MOVES / "board/S1.by_hand.json", {moving_styles.OLD: WHY, "frontend/board/css/gone.css": WHY})
    main = tmp_path / moving_styles.MAIN
    write(main, main.read_text(encoding="utf-8") + "@import './css/gone.css';\n")
    assert moved_same.main(["board", "--kind", "css"], tmp_path) == 1
    assert "새 파일을 읽지 못했습니다: [없어짐] frontend/board/css/gone.css" in capsys.readouterr().out


def test_a_lost_rule_fails(tmp_path: Path, capsys: Said) -> None:
    table = moving_styles.moved(tmp_path)
    write(tmp_path / moved_same.MOVES / "board/S1.json", table.read_text(encoding="utf-8"))
    new = tmp_path / moving_styles.NEW
    write(new, new.read_text(encoding="utf-8").replace(".bd-old { color: gray; }", ""))
    assert moved_same.main(["board", "--kind", "css"], tmp_path) == 1
    assert "[모자람] S1.json: [없어짐]" in capsys.readouterr().out


def test_a_wrong_sheet_table_fails(sheets: tuple[Path, str, str], capsys: Said) -> None:
    root, kind, new = sheets
    write(root / moved_same.MOVES / "board/S1.json", {"moves": {new: {"from": [f"static/nowhere.{kind}"]}}})
    assert moved_same.main(["board", "--kind", kind], root) == 1
    assert "[모자람] S1.json: " in capsys.readouterr().out


@pytest.mark.parametrize("kind", ["html", "css"])
def test_tables_without_sheets_are_not_compared(sample: Sample, capsys: Said, kind: str) -> None:
    assert sample.run(kind=kind) == 0
    assert f"[알림] 견줄 {kind} 표가 없습니다: sample" in capsys.readouterr().out


@needs_node
def test_a_script_inside_a_template_needs_a_reason(script: Sample, capsys: Said) -> None:
    """템플릿 안에 든 스크립트는 ``템플릿#몇 번째:이름`` 으로 적는다."""
    page = "templates/list.html"
    write(script.root / page, f"<p>목록</p>\n<script>\n{OLD_SCRIPT}</script>\n")
    write(script.moves / "S1.json", {"moves": {TYPED: {"from": [f"{page}#1:{name}" for name in ("LIMIT", "few", "titles")]}}})
    assert script.run(kind="ts") == 0
    write(script.root / TYPED, NEW_SCRIPT.replace("length < LIMIT", "length <= LIMIT").replace("function titles", "function names"))
    script.reasons({f"{page}#1:few": WHY})
    assert script.run(kind="ts") == 1
    said = capsys.readouterr().out
    assert f"[없어짐] {page}#1:titles → {TYPED}: 까닭이 없습니다" in said
    assert f"{page}#1:few → {TYPED}: 까닭이 없습니다" not in said
    script.reasons({f"{page}#1:few": WHY, "titles": WHY})
    assert script.run(kind="ts") == 0


@needs_node
def test_scripts_are_compared_in_a_table_with_sheets(script: Sample) -> None:
    table = json.loads((script.moves / "S1.json").read_text(encoding="utf-8"))
    table["moves"] |= {**moving_templates.MOVES, moving_styles.NEW: {"from": [moving_styles.OLD]}}
    write(script.moves / "S1.json", table)
    assert script.run(kind="ts") == 0
