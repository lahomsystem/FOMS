"""tools/harness/code_health.py 의 세는 계산(긴 함수 · 겹친 준비 함수)을 가짜 파일로 확인한다."""
from __future__ import annotations

import importlib.util
from pathlib import Path

_SPEC = importlib.util.spec_from_file_location(
    "code_health", Path(__file__).resolve().parents[2] / "tools" / "harness" / "code_health.py")
ch = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(ch)


def _func(name: str, body_lines: int) -> str:
    return f"def {name}():\n" + "".join(f"    x{i} = {i}\n" for i in range(body_lines))


def _write(root: Path, rel: str, text: str) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def test_long_functions_count_by_area(tmp_path):
    _write(tmp_path, "foms/a.py", _func("big", 119) + _func("small", 10))  # 120줄
    _write(tmp_path, "tools/t.py", _func("huge", 409))  # 410줄
    _write(tmp_path, "docs/skip.py", _func("ignored", 500))
    trees, bad = ch.parse_all(tmp_path)
    res = ch.long_functions(trees)
    assert bad == []
    assert res["over100"]["제품"] == {"count": 1, "lines": 120}
    assert res["over100"]["tools"] == {"count": 1, "lines": 410}
    assert [r["name"] for r in res["over400"]] == ["huge"]


def test_unreadable_file_is_reported(tmp_path):
    _write(tmp_path, "foms/broken.py", "def (:\n")
    _, bad = ch.parse_all(tmp_path)
    assert bad == ["foms/broken.py"]


def test_dup_helpers_needs_two_files(tmp_path):
    helper = "def make():\n" + "    a = 1\n    b = 2\n    c = 3\n    d = 4\n    return a + b + c + d\n"
    _write(tmp_path, "tests/test_a.py", helper + "\ndef test_a():\n    assert True\n")
    _write(tmp_path, "tests/test_b.py", helper)
    _write(tmp_path, "tests/test_c.py", helper.replace("make", "other") + helper.replace("make", "again"))
    _write(tmp_path, "tests/test_d.py", helper.replace("a + b", "a - b"))
    trees, _ = ch.parse_all(tmp_path)
    res = ch.dup_helpers(trees)
    assert res["groups"] == 1
    assert res["copies"] == 4  # a, b, c 에서 두 벌, 모두 이름이 달라도 본문이 같다
    assert res["lines"] == 4 * 5


def test_dup_helpers_same_file_only_is_not_counted(tmp_path):
    helper = "def make():\n" + "    a = 1\n    b = 2\n    c = 3\n    d = 4\n    return a\n"
    _write(tmp_path, "tests/test_a.py", helper + helper.replace("make", "make2"))
    trees, _ = ch.parse_all(tmp_path)
    assert ch.dup_helpers(trees)["groups"] == 0


def test_format_report_without_tools(tmp_path):
    _write(tmp_path, "foms/a.py", _func("f", 3))
    rep = ch.collect(tmp_path, skip_vulture=True)
    rep["ruff"] = {"error": ch.NO_TOOL}
    text = ch.format_report(rep)
    assert "도구가 없습니다" in text and "건너뜀" in text and "못 읽은 파일 0개" in text
