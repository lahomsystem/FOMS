# smoke-select: repo-guard
"""문서를 고친 푸시의 시험 좁히기 — tools/harness/smoke_select.py · smoke_docs_only.py 의 문서 규칙.

설계서: docs/specs/2026-12-20-push-smoke-doc-tests-narrow_SPEC.md §2 · §4. 임시 저장소에 주입해 규칙마다 하나씩 보고,
실제 저장소로는 설계서의 문서 5개와 doc-guard 표지 빠뜨림을 본다.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def _load(name: str):
    spec = importlib.util.spec_from_file_location(f"{name}_docs_under_test", ROOT / f"tools/harness/{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


sel = _load("smoke_select")
docs_only = _load("smoke_docs_only")

TREE = {
    "tests/harness/test_h.py": "def test_h(): pass\n",
    "tests/performance/test_p.py": "def test_p(): pass\n",
    "tests/domains/test_other.py": "def test_x(): assert 1\n",
    "foms/services/orders/order_calc.py": "X = 1\n",
    "tests/domains/test_order_calc.py": "from foms.services.orders import order_calc\n",
    **{f"tests/domains/test_filler{i}.py": "def test_f(): pass\n" for i in range(60)},
}


def pick(tmp_path: Path, changed: list[str], extra: dict[str, str] | None = None) -> dict:
    for rel, text in {**TREE, **(extra or {})}.items():
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return sel.select(changed, tmp_path, {})


# --- 이름이 코드 문자열에 나올 때만 -------------------------------------------------------------
def test_doc_is_picked_when_its_name_or_path_is_in_a_code_string(tmp_path):
    extra = {
        "tests/domains/test_by_name.py": "p = 'AI_NOTES.md'\n",
        "tests/domains/test_by_path.py": "p = ROOT / 'docs/guides/AI_NOTES.md'\n",
        "tests/domains/test_by_pieces.py": "p = ROOT / 'docs' / 'guides' / 'AI_NOTES.md'\n",  # 조각 이어 붙이기는 파일 이름으로 잡힌다
        "tests/domains/test_unrelated.py": "p = 'docs/plans/OTHER_ONE.md'\n",
    }
    res = pick(tmp_path, ["docs/guides/AI_NOTES.md"], extra)
    assert not res["full"], res["reason"]
    for name in ("test_by_name", "test_by_path", "test_by_pieces"):
        assert f"tests/domains/{name}.py" in res["tests"], name
    assert "tests/domains/test_unrelated.py" not in res["tests"]


def test_doc_name_only_in_docstring_or_comment_is_not_picked(tmp_path):
    """음성 대조군: 설명 글 · 주석에만 경로가 적힌 시험은 문서를 읽지 않는다."""
    extra = {
        "tests/domains/test_docstring_only.py": '"""설계서 docs/specs/lonely_SPEC.md 참고."""\ndef test_a():\n    """lonely_SPEC.md"""\n',
        "tests/domains/test_comment_only.py": "# docs/specs/lonely_SPEC.md 참고\ndef test_b(): pass\n",
        "tests/domains/test_real_read.py": "p = 'docs/specs/lonely_SPEC.md'\n",
    }
    res = pick(tmp_path, ["docs/specs/lonely_SPEC.md"], extra)
    assert "tests/domains/test_real_read.py" in res["tests"]
    assert "tests/domains/test_docstring_only.py" not in res["tests"]
    assert "tests/domains/test_comment_only.py" not in res["tests"]


def test_parent_folder_path_picks_but_the_top_docs_folder_does_not(tmp_path):
    extra = {
        "tests/domains/test_specs_dir.py": "d = ROOT / 'docs/specs'\n",
        "tests/domains/test_docs_word.py": "d = 'docs'\n",
        "tests/domains/test_docs_root_slash.py": "d = 'docs/guides/Z.md'\n",
    }
    res = pick(tmp_path, ["docs/specs/new_SPEC.md"], extra)
    assert "tests/domains/test_specs_dir.py" in res["tests"]
    assert "tests/domains/test_docs_word.py" not in res["tests"]  # docs 자체는 뺀다
    assert "tests/domains/test_docs_root_slash.py" not in res["tests"]


def test_markdown_outside_docs_follows_the_same_rule(tmp_path):
    extra = {"tests/domains/test_reads_readme.py": "p = 'README.md'\n", "tests/domains/test_reads_docs.py": "p = 'docs/guides/X.md'\n"}
    res = pick(tmp_path, ["foms/services/orders/order_calc.py", "foms/README.md"], extra)
    assert not res["full"], res["reason"]
    assert "tests/domains/test_reads_readme.py" in res["tests"]
    assert "tests/domains/test_reads_docs.py" not in res["tests"]


# --- tests/harness 는 표지 단 것만 이름 맞추기 대상 ------------------------------------------------
def test_untagged_harness_test_with_a_fake_doc_path_is_not_picked(tmp_path):
    extra = {
        "tests/harness/test_fake_path.py": "p = 'docs/guides/X.md'\n",  # 임시 폴더의 가짜 경로
        "tests/harness/test_repo_tagged.py": "# smoke-select: repo-guard\np = 'docs/guides/X.md'\n",
    }
    res = pick(tmp_path, ["docs/guides/X.md"], extra)
    assert "tests/harness/test_repo_tagged.py" in res["tests"]
    assert "tests/harness/test_fake_path.py" not in res["tests"]


# --- doc-guard 표지: 문서가 바뀌면 늘 ---------------------------------------------------------------
def test_doc_guard_test_always_runs_when_a_doc_changes(tmp_path):
    extra = {"tests/harness/test_sweeps_docs.py": "# smoke-select: doc-guard\ndef test_s(): pass\n"}
    for changed in (["docs/guides/anything.md"], ["foms/services/orders/order_calc.py", "docs/guides/anything.md"],
                    ["foms/README.md", "foms/services/orders/order_calc.py"]):
        assert "tests/harness/test_sweeps_docs.py" in pick(tmp_path, changed, extra)["tests"], changed
    res = pick(tmp_path, ["foms/services/orders/order_calc.py"], extra)  # 문서가 안 바뀌면 이 표지로는 안 붙는다
    assert "tests/harness/test_sweeps_docs.py" not in res["tests"]


def test_doc_guard_only_counts_in_the_top_comment_lines(tmp_path):
    extra = {
        "tests/harness/test_stacked.py": "# smoke-select: repo-guard\n# smoke-select: doc-guard\ndef test_a(): pass\n",
        "tests/harness/test_stacked_comment.py": "# 설명 한 줄\n\n# smoke-select: doc-guard\ndef test_a(): pass\n",
        "tests/harness/test_in_docstring.py": '"""\n# smoke-select: doc-guard\n"""\ndef test_a(): pass\n',
        "tests/harness/test_quoted.py": 'TEXT = "# smoke-select: doc-guard"\ndef test_a(): pass\n',
        "tests/harness/test_late.py": "def test_a(): pass\n# smoke-select: doc-guard\n",
    }
    res = pick(tmp_path, ["docs/guides/anything.md"], extra)
    assert "tests/harness/test_stacked.py" in res["tests"]  # 표지 둘을 차례로 달아도 된다
    assert "tests/harness/test_stacked_comment.py" in res["tests"]
    for name in ("test_in_docstring", "test_quoted", "test_late"):
        assert f"tests/harness/{name}.py" not in res["tests"], name
    assert sel.REPO_GUARD_LINE.search(extra["tests/harness/test_stacked.py"])  # repo-guard 표지도 그대로 읽힌다


def test_docs_only_push_with_no_match_and_no_doc_guard_falls_back(tmp_path):
    res = pick(tmp_path, ["docs/guides/nobody_reads_me.md"])
    assert res["full"] and "못 찾았다" in res["reason"]
    extra = {"tests/harness/test_sweeps_docs.py": "# smoke-select: doc-guard\ndef test_s(): pass\n"}
    res = pick(tmp_path, ["docs/guides/nobody_reads_me.md"], extra)
    assert not res["full"] and res["tests"] == ["tests/harness/test_sweeps_docs.py"]  # 문서 지킴만으로 돈다


# --- docs/harness 의 .md 는 하네스를 건드린 푸시 -----------------------------------------------------
def test_harness_markdown_only_push_runs_every_harness_test(tmp_path):
    extra = {"tests/harness/test_other_guard.py": "# smoke-select: repo-guard\ndef test_g(): pass\n"}
    res = pick(tmp_path, ["docs/harness/policy/X.md"], extra)
    assert not res["full"], res["reason"]
    for t in ("tests/harness/test_h.py", "tests/harness/test_other_guard.py"):
        assert t in res["tests"]
    assert "tests/performance/test_p.py" not in res["tests"]  # 문서만 바뀐 길은 성능 시험을 붙이지 않는다
    plain = pick(tmp_path, ["docs/guides/X.md"], {**extra, "tests/domains/test_reads.py": "p = 'docs/guides/X.md'\n"})
    assert "tests/harness/test_h.py" not in plain["tests"]


# --- 실제 저장소: 설계서 §4 의 문서 5개 -------------------------------------------------------------
REAL_DOC_READERS = [
    ("docs/AI_STATUS.md", "tests/harness/test_hook_log_hygiene.py"),
    ("docs/guides/PERFORMANCE_GUARDRAILS.md", "tests/performance/test_perf_regression_guard.py"),
    ("docs/harness/policy/order-detail-2phase-contract.md", "tests/domains/test_order_detail_two_phase_contract.py"),
    ("docs/research/drawing-agent/AGENT.md", "tests/domains/test_drawing_agent_fetch_tool.py"),
    ("docs/context/wdcalculator-static-js-chunk-map.md", "tests/contracts/runtime/test_ptc_physical_exactness.py"),
]


@pytest.mark.parametrize(("doc", "test"), REAL_DOC_READERS)
def test_real_repo_each_doc_picks_the_test_that_reads_it(doc, test):
    res = sel.select([doc], ROOT)
    assert not res["full"], res["reason"]
    assert test in res["tests"], (doc, test)
    assert "tests/harness/test_canonical_doc_paths.py" in res["tests"]  # 문서 지킴은 늘


def test_real_repo_a_doc_named_only_in_a_docstring_does_not_pick_that_test():
    """음성 대조군: ptc 시험은 이 계획서를 설명 글에만 적었다."""
    doc = "docs/plans/2026-04-16-strict-final-canonical-tree-physical-tree-code-convergence-plan.md"
    res = sel.select([doc], ROOT)
    assert not res["full"], res["reason"]
    assert "tests/contracts/runtime/test_ptc_physical_exactness.py" not in res["tests"]


@pytest.mark.parametrize("doc", ["docs/AI_STATUS.md", "docs/specs/2026-12-31-never-written_SPEC.md"])
def test_real_repo_a_doc_push_is_a_handful_of_tests(doc):
    res = sel.select([doc], ROOT)
    assert not res["full"], res["reason"]
    assert "tests/harness/test_canonical_doc_paths.py" in res["tests"]
    assert len(res["tests"]) <= 10, res["tests"]  # 예전에는 379개


def test_real_repo_harness_doc_push_runs_every_harness_test():
    res = sel.select(["docs/harness/policy/DECISIONS.md"], ROOT)
    assert not res["full"], res["reason"]
    every = {p.relative_to(ROOT).as_posix() for p in (ROOT / "tests/harness").rglob("test_*.py")}
    assert every <= set(res["tests"])


# --- 표지 빠뜨림 지킴이 ------------------------------------------------------------------------------
SCANNING = {
    "root": 'from pathlib import Path\nROOT = Path(".")\ndef test_a():\n    list((ROOT / "docs").rglob("*.md"))\n',
    "named": 'DOCS = ROOT / "docs"\nDOCS_GUIDES = DOCS / "guides"\ndef test_a():\n    DOCS_GUIDES.glob("*.md")\n',
    "walk": 'import os\ndef test_a():\n    list(os.walk("docs/specs"))\n',
    "string": 'def test_a():\n    ROOT.glob("docs/**/*.md")\n',
    "iterdir": 'def test_a():\n    (REPO / "docs" / "guides").iterdir()\n',
}


@pytest.mark.parametrize("name", sorted(SCANNING))
def test_scans_docs_sees_a_test_that_sweeps_docs(name):
    assert docs_only.scans_docs(SCANNING[name]), name


@pytest.mark.parametrize(
    "text",
    [
        'def test_a():\n    (ROOT / "docs" / "guides" / "A.md").read_text()\n',  # 한 파일을 읽을 뿐, 훑지 않는다
        'def test_a():\n    list(ROOT.glob("templates/*.html"))\n',  # docs 가 아니다
        '"""docs/ 를 rglob 로 훑는다는 설명 글."""\ndef test_a(): pass\n',  # 설명 글
        'def test_a(tmp_path):\n    (tmp_path / "docs").mkdir()\n    list((tmp_path / "docs").glob("*.md"))\n',  # 임시 폴더의 가짜 docs
    ],
)
def test_scans_docs_ignores_what_does_not_sweep_real_docs(text):
    assert not docs_only.scans_docs(text)


def test_every_test_that_sweeps_docs_has_the_doc_guard_tag():
    """나중에 docs 를 통째로 훑는 시험이 생겨도 표지 없이 빠지지 않게 한다(tests/visual 은 문서 길 대상이 아니다)."""
    missing = []
    for path in sorted((ROOT / "tests").rglob("test_*.py")):
        rel = path.relative_to(ROOT).as_posix()
        if "__pycache__" in path.parts or rel.startswith("tests/visual/"):
            continue
        text = path.read_text(encoding="utf-8")
        if docs_only.scans_docs(text) and not sel.DOC_GUARD_LINE.search(text):
            missing.append(rel)
    assert not missing, f"docs 를 훑는 시험에 첫머리 `{sel.DOC_GUARD_TAG}` 표지가 없다: {missing}"


def test_the_canonical_doc_paths_test_carries_both_tags():
    text = (ROOT / "tests/harness/test_canonical_doc_paths.py").read_text(encoding="utf-8")
    assert sel.REPO_GUARD_LINE.search(text) and sel.DOC_GUARD_LINE.search(text)
