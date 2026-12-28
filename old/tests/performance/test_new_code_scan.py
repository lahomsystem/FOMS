"""새로 쓴 코드의 느려지는 모양을 찾는 검사. 견본으로 규칙을 확인하고, 지금 화면 스크립트에 그런 것이 없는지 본다."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tools.perf import new_code_scan, perf_scan

ROOT = Path(__file__).resolve().parents[2]
SCREEN = "frontend/sample/list/main.ts"


def _write(root: Path, files: dict[str, str]) -> None:
    for name, text in files.items():
        file = root / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding="utf-8")


def _site(root: Path, script: str, *, frame: str = "<html>{% include 'partials/shared/layout_scripts.html' %}") -> None:
    _write(root, {
        "frontend/sample/entries.json": json.dumps({"shared": {"sample/count": "count.ts"},
                                                    "screens": {"sample/list": "list/main.ts"}}),
        "frontend/sample/count.ts": "document.addEventListener('click', count);",
        SCREEN: script,
        "templates/sample/layout.html": frame,
        "templates/sample/list.html": "{% extends 'sample/layout.html' %}{{ asset_url('dist/sample/list.js') }}",
    })


@pytest.mark.parametrize(("script", "rules"), [
    ("document.addEventListener('click', close);", ["fragment-replayed-global-listener"]),
    ("function start() {\n  window.addEventListener('resize', () => draw(1));\n}", ["fragment-replayed-global-listener"]),
    ("setInterval(load, 1000);", ["shell-polling"]),
    ("document.addEventListener('click', close);\ndocument.removeEventListener('click', close);", []),
    ("document.addEventListener('click', close);\ndocument.removeEventListener('keydown', close);",
     ["fragment-replayed-global-listener"]),
    ("document.addEventListener('click', close, { once: true });", []),
    ("document.addEventListener('click', close, { signal: leaving });", []),
    ("window.addEventListener('beforeunload', ask);", []),
    ("document.addEventListener('click', close); // perf-ok: 화면마다 문서가 새로 열린다", []),
    ("const timer = setInterval(load, 1000);\nclearInterval(timer);", []),
    ("button.addEventListener('click', close);", []),
])
def test_a_screen_script_must_take_off_what_it_puts_on_the_document(tmp_path: Path, script: str, rules: list[str]) -> None:
    _site(tmp_path, script)
    assert [each.rule for each in new_code_scan.script_troubles(tmp_path, SCREEN)] == rules


def test_files_the_screen_imports_are_read_too(tmp_path: Path) -> None:
    _site(tmp_path, "import { open } from './menu';")
    _write(tmp_path, {"frontend/sample/list/menu.ts": "\ndocument.addEventListener('click', close);"})
    assert [each.line for each in new_code_scan.script_troubles(tmp_path, "frontend/sample/list/menu.ts")] == [2]


def test_scripts_that_run_once_per_page_are_left_alone(tmp_path: Path) -> None:
    """shared 파일은 문서마다 한 번만 돌고, 셸이 없는 화면은 옮길 때마다 문서를 새로 읽는다."""
    _site(tmp_path, "document.addEventListener('click', close);", frame="<html><body>")
    assert new_code_scan.script_troubles(tmp_path, SCREEN) == []
    assert new_code_scan.script_troubles(tmp_path, "frontend/sample/count.ts") == []


def _loops(path: str, code: str) -> list[int]:
    findings: list[perf_scan.Finding] = []
    perf_scan._scan_loop_db_added_lines(path, list(enumerate(code.splitlines(), 1)), findings, guard_mode=True)
    assert all(each.severity == "high" for each in findings)
    return [each.line for each in findings]


@pytest.mark.parametrize("path", ["foms/areas/sample/queries/list.py", "foms/areas/sample/service/save.py",
                                  "foms/areas/sample/routes.py", "foms/core/company.py"])
def test_reading_one_by_one_in_new_code_stops_the_push(path: str) -> None:
    assert _loops(path, "for one in ids:\n    row = session.get(Order, one)") == [2]
    assert _loops(path, "for one in ids:\n    row = db.execute(select(Order))") == [2]
    assert _loops(path, "for at in range(0, len(ids), 500):\n    rows += session.scalars(pick(ids[at:at + 500]))") == []


def test_every_part_of_the_new_code_is_on_the_hot_path() -> None:
    assert perf_scan._is_hot_path("frontend/sample/list/main.ts")
    assert not perf_scan._is_hot_path("foms/areas/sample/words.py")


def test_no_screen_script_leaves_listeners_or_timers_behind() -> None:
    scripts = new_code_scan.replayed_scripts(ROOT)
    assert scripts, "셸 안에서 도는 화면 스크립트를 하나도 찾지 못했다. entries.json 이나 템플릿을 읽는 법이 어긋났다."
    left = [f"{path}:{each.line} {each.text.strip()}" for path in sorted(scripts)
            for each in new_code_scan.script_troubles(ROOT, path)]
    assert not left, ("화면을 열 때마다 쌓인다. 떠날 때 떼거나(removeEventListener · clearInterval), 한 번만 돌 일이면 "
                      "entries.json 의 shared 로 옮긴다.\n" + "\n".join(left))
