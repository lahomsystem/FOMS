"""기능 목록의 빈칸을 채우는 도구(feature_match.py)가 있는 것만 채우는지, 지어낸 작은 구역으로 본다."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from tools.qa import feature_match as fm

AREA = "shop"
TEMPLATE = '<button data-shop-save>저장</button><a href="{{ url_for(\'shop.csv\') }}">받기</a>'
SCRIPT = (
    "root.addEventListener('click', e => { if (e.target.closest('[data-shop-save]')) go(); }); await fetch(`/api/shop/${id}/save`); box.className = 's-new-box';"
    'show(`<a href="/shop/${id}?open=1">상세 보기</a>`);'
)
HEAD = "| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |\n|---|---|---|---|---|\n"


@pytest.fixture
def root(tmp_path: Path) -> Path:
    """새 코드는 화면 파일 둘뿐이라 앱을 불러오지 않는다."""
    (tmp_path / "foms/areas" / AREA).mkdir(parents=True)
    for name, text in ((f"templates/{AREA}/body.html", TEMPLATE), (f"frontend/{AREA}/main.ts", SCRIPT)):
        (tmp_path / name).parent.mkdir(parents=True)
        (tmp_path / name).write_text(text, encoding="utf-8")
    (tmp_path / "seen").mkdir()
    seen = {"label": "화면 shop_main", "elements": [["<button>", "data-shop-save", "글=저장"], ["<div>", "class=s-new-box"],
                                                     ["<a>", "href=/shop/7?open=1", "글=상세 보기"]],
            "listens": [["shop", "click"]], "calls": ["POST /api/shop/7/save"], "lines": {}}
    (tmp_path / "seen/screens-main.json").write_text(json.dumps(seen), encoding="utf-8")
    return tmp_path


def listed(root: Path, *rows: str, kind: str = "화면 요소") -> Path:
    """`이름 | 새 위치 | 확인` 으로 적은 줄들로 기능 목록을 만든다."""
    path = root / "docs/plans/areas" / f"{AREA}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    cells = [[cell.strip() for cell in row.split("|")] for row in rows]
    path.write_text(f"# 목록\n\n## {kind} ({len(rows)})\n\n{HEAD}"
                    + "".join(f"| {name} | old.js:1 |  | {new} | {checked} |\n" for name, new, checked in cells), encoding="utf-8")
    return path


def match(root: Path, *more: str) -> int:
    return fm.main([AREA, "--seen", str(root / "seen"), *more], root=root)


@pytest.mark.parametrize("kind, name, new", [
    ("화면 요소", "old.html <button> data-shop-save 저장", "templates/shop/body.html"),
    ("JS 누르는 자리", "old.js [data-shop-save]", "frontend/shop/main.ts"),
    ("JS 듣는 움직임", "old.js click", "frontend/shop/main.ts"),
    ("JS 부르는 주소", "old.js /api/shop/${id}/save", "frontend/shop/main.ts"),
    ("JS 부르는 주소", "old.js /shop/", "frontend/shop/main.ts"),
    ("화면 요소", "old.js <a> href= + esc(url) + 상세 보기", "frontend/shop/main.ts"),
])
def test_fills_what_is_in_new_code_and_was_seen(root: Path, kind: str, name: str, new: str) -> None:
    path = listed(root, f"{name} | | ", kind=kind)
    assert match(root, "--write") == 0
    [line] = fm.read(path)
    assert (line.new, line.checked) == (new, "화면 shop_main")


def test_missing_or_renamed_line_stays_empty_and_fails(root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = listed(root, "old.html <button> data-shop-save 저장 | | ", "old.js <div> data-shop-box | | ")
    assert match(root, "--write") == 1
    out = capsys.readouterr().out
    assert "새 위치 빈칸  화면 요소  old.js <div> data-shop-box" in out and "data-shop-save" not in out
    assert fm.read(path)[1].new == ""


@pytest.mark.parametrize("path, gone, kind, name", [
    ("templates/shop/body.html", "data-shop-save", "화면 요소", "old.html <button> data-shop-save 저장"),
    ("frontend/shop/main.ts", "[data-shop-save]", "JS 누르는 자리", "old.js [data-shop-save]"),
])
def test_button_or_its_listener_removed_later_is_caught(root: Path, path: str, gone: str, kind: str, name: str) -> None:
    """단추와 듣는 코드 가운데 하나만 남아 있어도 다른 하나가 없어진 것을 잡는다."""
    listed(root, f"{name} | | ", kind=kind)
    assert match(root, "--write") == 0
    file = root / path
    file.write_text(file.read_text(encoding="utf-8").replace(gone, "x"), encoding="utf-8")
    assert match(root) == 1


def test_new_name_written_by_hand_is_looked_for_on_the_screen(root: Path) -> None:
    path = listed(root, "old.js <div> data-shop-box | frontend/shop/main.ts (class s-new-box 로 바뀜) | ")
    assert match(root, "--write") == 0
    assert fm.read(path)[0].checked == "화면 shop_main"


def test_line_that_was_not_moved_gets_no_proof_from_the_screen(root: Path) -> None:
    """옮기지 않은 줄의 표지가 다른 요소에 우연히 있어도 근거가 되지 않는다."""
    path = listed(root, "old.html <button> data-shop-save 저장 | 뺌: 저장 단추 | ")
    assert match(root, "--write") == 1
    assert fm.read(path)[0].checked == ""


def test_cells_written_by_people_are_kept(root: Path) -> None:
    path = listed(root, "old.html <button> data-shop-save 저장 | templates/shop/body.html (data-shop-save) | 눈으로 봄",
                  "old.js <div> data-old-mark | 없앰: 이제 쓰지 않는 표지 | 눈으로 봄")
    before = path.read_text(encoding="utf-8")
    assert match(root, "--write") == 0
    assert path.read_text(encoding="utf-8") == before


@pytest.mark.parametrize("new", [
    "templates/shop/body.html (s-gone-box)", "templates/shop/gone.html", "templates/shop/body.html", "어딘가에 있음",
    "없앰: 이제 frontend/shop/gone.ts 가 한다",
])
def test_written_place_that_is_wrong_fails(root: Path, new: str, capsys: pytest.CaptureFixture[str]) -> None:
    listed(root, f"old.js <div> data-shop-box | {new} | 눈으로 봄")
    assert match(root) == 1
    assert "적힌 자리에 없음" in capsys.readouterr().out


def test_place_without_proof_fails_and_nothing_is_written(root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = listed(root, "old.html <button> data-shop-save 저장 | | ")
    before = path.read_text(encoding="utf-8")
    assert fm.main([AREA], root=root) == 1
    assert "확인 빈칸" in capsys.readouterr().out
    assert path.read_text(encoding="utf-8") == before


def test_list_with_another_name_and_unknown_area(root: Path) -> None:
    listed(root, "old.html <button> data-shop-save 저장 | | ").rename(root / "docs/plans/areas/records.md")
    assert match(root, "--list", "records") == 0
    assert match(root) == 2
    assert fm.main(["nowhere", "--list", "records"], root=root) == 2
