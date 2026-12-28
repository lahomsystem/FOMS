# smoke-select: repo-guard
"""docs 를 통째로 훑는 시험은 첫머리에 `# smoke-select: doc-guard` 를 달아야 한다 — 저장소의 시험 전부를 본다.

문서를 고친 푸시는 그 문서 이름이 나오는 시험만 돈다(tools/harness/smoke_select.py). docs 를 통째로 훑는 시험은 문서 이름을
적지 않으므로 표지가 없으면 빠진다. 새 시험이 어느 푸시로 들어와도 걸리게, 하네스를 안 고친 푸시에서도 돈다(repo-guard).
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _load(name: str):
    spec = importlib.util.spec_from_file_location(f"{name}_for_doc_guard", ROOT / f"tools/harness/{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_every_test_that_sweeps_docs_has_the_doc_guard_tag():
    """나중에 docs 를 통째로 훑는 시험이 생겨도 표지 없이 빠지지 않게 한다(tests/visual 은 문서 길 대상이 아니다)."""
    docs_only, sel = _load("smoke_docs_only"), _load("smoke_select")
    missing = []
    for path in sorted((ROOT / "tests").rglob("test_*.py")):
        rel = path.relative_to(ROOT).as_posix()
        if "__pycache__" in path.parts or rel.startswith("tests/visual/"):
            continue
        text = path.read_text(encoding="utf-8")
        if docs_only.scans_docs(text) and not sel.DOC_GUARD_LINE.search(text):
            missing.append(rel)
    assert not missing, f"docs 를 훑는 시험에 첫머리 `{sel.DOC_GUARD_TAG}` 표지가 없다: {missing}"
