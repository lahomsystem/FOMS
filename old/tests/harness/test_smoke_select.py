"""가벼운 푸시 전 시험 — tools/harness/smoke_select.py 의 고르기 규칙.

설계서: docs/specs/2026-12-23-push-faster-2_SPEC.md §3.1(앞선 것은 2026-12-22-push-faster_SPEC.md §2.2).
임시 저장소(파일 몇 개)에 주입해서 규칙마다 하나씩 본다. 이름이 바로 안 나올 때 찾아가는 규칙은 test_smoke_reach.py.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def _load():
    spec = importlib.util.spec_from_file_location("smoke_select_under_test", ROOT / "tools/harness/smoke_select.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


sel = _load()


def make_tree(tmp_path: Path, files: dict[str, str]) -> Path:
    for rel, text in files.items():
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return tmp_path


BASE_TREE = {
    "tests/harness/test_h.py": "def test_h(): pass\n",
    "tests/performance/test_p.py": "def test_p(): pass\n",
    "tests/domains/test_orders.py": "from foms.services.orders import order_calc\n",
    "tests/domains/test_other.py": "def test_x(): assert 1\n",
    "tests/domains/test_scan.py": "from pathlib import Path\nlist(Path('foms').rglob('*.py'))\n",
    "tests/visual/test_v.py": "def test_v(): pass\n",
    "foms/services/orders/order_calc.py": "X = 1\n",
    # 바뀐 파일과 상관없는 시험 — 이것이 골라지면 전부 돈 것이다.
    **{f"tests/domains/test_filler{i}.py": "def test_f(): pass\n" for i in range(60)},
}


def pick(tmp_path: Path, changed: list[str], extra: dict[str, str] | None = None, durations=None) -> dict:
    root = make_tree(tmp_path, {**BASE_TREE, **(extra or {})})
    return sel.select(changed, root, durations if durations is not None else {})


# --- 전부 도는 때와 못 고르는 때 --------------------------------------------------------------
ALWAYS = {"tests/performance/test_p.py", "tests/domains/test_scan.py"}  # BASE_TREE 에서 늘 도는 것


def test_nothing_changed_runs_only_the_always_set(tmp_path):
    res = pick(tmp_path, [])
    assert not res["full"] and set(res["tests"]) == ALWAYS


@pytest.mark.parametrize("path", [
    "models.py", "app.py", "run.py", "db.py", "pyproject.toml", "uv.lock", "pytest.ini",
    "setup.cfg", "tests/conftest.py", "foms/platform/__init__.py", "foms/platform/app_factory.py", "foms/platform/http.py",
])
def test_a_file_every_screen_touches_runs_every_app_test(tmp_path, path):
    """시험 전부 — 다만 하네스 시험은 시험을 돌리는 바탕이, 시안 비교 도구 시험은 그 도구가 바뀌었을 때만."""
    res = pick(tmp_path, ["foms/services/orders/order_calc.py", path], TOOL_TREE)
    app_tests = {p for p in {**BASE_TREE, **TOOL_TREE} if "/test_" in p and not p.startswith("tests/harness/")}
    assert not res["full"] and app_tests - {"tests/visual/test_tool.py"} <= set(res["tests"])
    assert "tests/visual/test_tool.py" not in res["tests"]
    whole = {"pyproject.toml", "uv.lock", "pytest.ini", "setup.cfg", "tests/conftest.py"}
    assert ("tests/harness/test_h.py" in res["tests"]) == (path in whole)
    assert any(line.startswith("모든 화면에 닿는 파일이 바뀌어") and path in line for line in res["notes"])


@pytest.mark.parametrize("path", [
    "foms/platform/blueprints.py", "foms/platform/base_url.py", "foms/models.py", "foms/web/app.py", "tools/db.py",
    "migrations/versions/abc.py", "Dockerfile", "Procfile", "perf_budgets.json", ".github/workflows/ci.yml",
    "scripts/ops/pre_push_smoke.ps1", "tools/harness/smoke_select.py",
])
def test_other_files_do_not_run_every_app_test(tmp_path, path):
    """루트의 models.py · app.py · db.py 만 넓은 파일이다. 예전에 전체로 돌던 나머지는 닿는 시험만 돈다."""
    res = pick(tmp_path, [path])
    assert not res["full"] and "tests/domains/test_filler0.py" not in res["tests"]


def test_many_changed_files_are_looked_up_one_by_one(tmp_path):
    """예전에는 바뀐 파일이 60개를 넘거나 고른 양이 60% 를 넘으면 전체로 돌았다."""
    names = [f"mod_{i}" for i in range(80)]
    extra = {f"foms/x/{n}.py": "" for n in names}
    test = {"tests/domains/test_many.py": "\n".join(f"import {n}" for n in names)}
    res = pick(tmp_path, list(extra), {**extra, **test}, durations={"tests/domains/test_many.py": 1000.0})
    assert not res["full"] and set(res["tests"]) == ALWAYS | set(test)
    assert res["ratio"] > 0.6 and res["changed"] == 80


@pytest.mark.parametrize("path", [
    "foms/services/nobody_knows_me.py", "static/js/nobody_uses_me.js", "templates/orders/orphan.html", "tools/foo.toml",
    "config/x.ini", ".env.example", "perf_budgets.json", "tests/fixtures/sample.json", "tests/_helpers.py",
    "tests/domains/data/a.csv",
])
def test_a_file_no_test_reaches_is_told_instead_of_running_everything(tmp_path, path):
    res = pick(tmp_path, [path])
    screens = {"tests/visual/test_v.py"} if path.startswith(("templates/", "static/")) else set()
    assert not res["full"] and set(res["tests"]) == ALWAYS | screens
    assert any(line.startswith("닿는 시험을 못 찾은 파일 1개") and path in line for line in res["notes"])


def test_a_reached_file_is_not_reported_as_missing(tmp_path):
    changed = ["foms/services/orders/order_calc.py", "foms/services/nobody.py", "config/x.ini"]
    note = next(line for line in pick(tmp_path, changed)["notes"] if line.startswith("닿는 시험을 못 찾은 파일"))
    assert "2개" in note and "order_calc.py" not in note


def test_full_when_git_fails(tmp_path, capsys):
    assert sel.changed_paths("no/such/ref", tmp_path) is None  # git 저장소가 아닌 폴더
    rc = sel.main(["--since-ref", "no/such/ref-anywhere"])
    out = capsys.readouterr().out
    assert rc == 1 and out.startswith("FULL: ")


def test_full_when_the_tool_itself_fails(monkeypatch, capsys):
    monkeypatch.setattr(sel, "select", lambda *a, **k: 1 / 0)
    assert sel.main(["--paths", "models.py"]) == 1
    assert capsys.readouterr().out.startswith("FULL: smoke_select 오류: ZeroDivisionError")
    assert sel.main(["--paths", "models.py", "--json"]) == 1
    data = json.loads(capsys.readouterr().out)
    assert data["full"] is True and "ZeroDivisionError" in data["reason"]


# --- 고르기 규칙: 하나씩 -------------------------------------------------------------------
def test_always_includes_performance_and_repo_scanning_tests(tmp_path):
    res = pick(tmp_path, ["foms/services/orders/order_calc.py"])
    assert not res["full"], res["reason"]
    assert "tests/performance/test_p.py" in res["tests"]
    assert "tests/domains/test_scan.py" in res["tests"]  # rglob 로 저장소를 훑는다


# --- 하네스 시험은 하네스를 건드릴 때만(2026-12-20, docs/specs/2026-12-20-push-smoke-harness-on-demand_SPEC.md) ---
HARNESS_TREE = {
    "tests/harness/test_guard.py": "# smoke-select: repo-guard\ndef test_g(): pass\n",
    "tests/harness/test_tool_scan.py": "def test_t(tmp_path): list(tmp_path.iterdir())\n",  # 임시 폴더를 훑는 하네스 시험
}


def test_app_only_push_runs_only_repo_guard_harness_tests(tmp_path):
    res = pick(tmp_path, ["foms/services/orders/order_calc.py"], HARNESS_TREE)
    assert not res["full"], res["reason"]
    assert "tests/harness/test_guard.py" in res["tests"]
    assert "tests/harness/test_h.py" not in res["tests"]
    assert "tests/harness/test_tool_scan.py" not in res["tests"]  # iterdir 가 있어도 '저장소를 훑는' 규칙에 안 걸린다


def test_repo_guard_tag_counts_only_as_its_own_comment_line(tmp_path):
    quoted = {"tests/harness/test_quotes_tag.py": 'TEXT = "# smoke-select: repo-guard"\ndef test_q(): pass\n'}
    res = pick(tmp_path, ["foms/services/orders/order_calc.py"], {**HARNESS_TREE, **quoted})
    assert "tests/harness/test_quotes_tag.py" not in res["tests"]


RELATED_TREE = {
    **HARNESS_TREE,
    "tools/harness/tidy_up.py": "X = 1\n",
    "tests/harness/test_tidy_up_folders.py": "import other_name\n",
    "tests/harness/test_calls_tidy.py": "import tidy_up\n",
    ".claude/hooks/order-hook.py": "",
    "tests/harness/test_order_hook.py": "def test_o(): pass\n",
    "scripts/ops/ship_it.ps1": "python tools/harness/only_here.py\n",
    "tools/harness/only_here.py": "",
    "tests/harness/test_ship.py": "p = 'scripts/ops/ship_it.ps1'\n",
    "tests/harness/test_reads_rules.py": "p = 'AGENTS.md'\n",
    "tests/domains/test_calls_tidy.py": "p = 'tools/harness/tidy_up.py'\n",
}


@pytest.mark.parametrize("path, related", [
    ("tools/harness/tidy_up.py", {"tests/harness/test_tidy_up_folders.py", "tests/harness/test_calls_tidy.py", "tests/domains/test_calls_tidy.py"}),
    (".claude/hooks/order-hook.py", {"tests/harness/test_order_hook.py"}),
    ("tests/harness/test_h.py", {"tests/harness/test_h.py"}),
    ("scripts/ops/ship_it.ps1", {"tests/harness/test_ship.py"}),
    ("tools/harness/only_here.py", {"tests/harness/test_ship.py"}),  # 부르는 자리가 ps1 하나뿐인 도구
])
def test_a_harness_file_runs_only_its_related_harness_tests(tmp_path, path, related):
    """이름이 나오는 시험 · 이름이 짝인 시험 · 그것을 부르는 파일의 시험. 나머지 하네스 시험은 CI 몫이다."""
    tests = set(pick(tmp_path, [path], RELATED_TREE)["tests"])
    assert tests == ALWAYS | {"tests/harness/test_guard.py"} | related


def test_a_harness_doc_runs_the_harness_tests_that_name_it(tmp_path):
    assert set(pick(tmp_path, ["AGENTS.md"], RELATED_TREE)["tests"]) == {"tests/harness/test_reads_rules.py"}


def test_the_harness_conftest_runs_every_harness_test(tmp_path):
    tree = {**RELATED_TREE, "tests/harness/conftest.py": "import harness_kit\n", "tests/harness/harness_kit.py": ""}
    every = {p for p in {**BASE_TREE, **tree} if p.startswith("tests/harness/test_")}
    for path in ("tests/harness/conftest.py", "tests/harness/harness_kit.py"):
        tests = set(pick(tmp_path, [path], tree)["tests"])
        assert every <= tests and "tests/domains/test_other.py" not in tests, path


@pytest.mark.parametrize("line, found", [
    ("from foms.services.orders import order_calc", True),
    ("p = 'foms/services/orders/order_calc.py'", True),
    ("order_calc = 1", False),
])
def test_an_app_source_picks_a_harness_test_only_by_its_full_name(tmp_path, line, found):
    dotted = {"tests/harness/test_names_app.py": f"{line}\nimport foms.services.orders.order_calc\n" if line.startswith("from") else f"{line}\n"}
    res = pick(tmp_path, ["foms/services/orders/order_calc.py"], dotted)
    assert ("tests/harness/test_names_app.py" in res["tests"]) is found


def test_real_repo_app_push_keeps_the_ratchet_and_status_budget_guards():
    """11-29 에 CI 에서야 깨졌던 두 가지(500줄 래칫 · AI_STATUS 4,000자)는 앱만 바꾼 푸시에서도 돈다."""
    res = sel.select(["foms/services/channel_measure_message.py"], ROOT)
    assert not res["full"], res["reason"]
    for t in ("tests/harness/test_file_size_ratchet.py", "tests/harness/test_hook_log_hygiene.py"):
        assert t in res["tests"], t
    assert "tests/harness/test_session_worktree.py" not in res["tests"]  # 임시 폴더에서 도구만 시험한다


@pytest.mark.parametrize("path", ["foms/services/settlement_rows.py", "foms/areas/settlement/schemas.py", "static/js/admin/notices-form.js",
                                  "frontend/settlement/main.ts", "templates/orders/layout.html", "tools/qa/moves/settlement/seen.json"])
def test_real_repo_code_change_checks_that_new_code_is_in_step(path):
    """옛 코드든 새 코드든 고치면, 두 벌이 맞는지 보는 시험을 푸시 전에 돌린다. 도구를 시험하는 파일은 도구를 고쳤을 때만 돌린다."""
    res = sel.select([path], ROOT)
    assert "tests/contracts/runtime/test_new_code_in_step.py" in res["tests"]
    assert "tests/harness/test_in_step.py" not in res["tests"]


def test_picks_tests_that_name_the_changed_module_and_not_others(tmp_path):
    res = pick(tmp_path, ["foms/services/orders/order_calc.py"])
    assert "tests/domains/test_orders.py" in res["tests"]
    assert "tests/domains/test_other.py" not in res["tests"]


def test_picks_the_changed_test_file_itself(tmp_path):
    res = pick(tmp_path, ["tests/domains/test_other.py"])
    assert "tests/domains/test_other.py" in res["tests"]
    assert "tests/domains/test_orders.py" not in res["tests"]


def test_common_stem_needs_the_dotted_path(tmp_path):
    extra = {
        "foms/services/orders/utils.py": "",
        "foms/services/billing/utils.py": "",
        "tests/domains/test_orders_utils.py": "from foms.services.orders import utils\n",
        "tests/domains/test_billing_utils.py": "from foms.services.billing import utils\n",
        "tests/domains/test_unrelated_utils.py": "import utils\n",
    }
    res = pick(tmp_path, ["foms/services/orders/utils.py"], extra)
    assert "tests/domains/test_orders_utils.py" in res["tests"]
    assert "tests/domains/test_billing_utils.py" not in res["tests"]
    assert "tests/domains/test_unrelated_utils.py" not in res["tests"]


def test_package_init_is_matched_by_the_package_path(tmp_path):
    extra = {
        "foms/services/orders/__init__.py": "",
        "tests/domains/test_pkg.py": "import foms.services.orders\n",
    }
    res = pick(tmp_path, ["foms/services/orders/__init__.py"], extra)
    assert "tests/domains/test_pkg.py" in res["tests"]


def test_template_is_matched_by_file_name_and_by_the_route_that_renders_it(tmp_path):
    extra = {
        "templates/orders/detail_card.html": "<p>x</p>",
        "foms/web/order_pages.py": "def f(): return render_template('orders/detail_card.html')\n",
        "tests/domains/test_order_pages.py": "from foms.web import order_pages\n",
        "tests/domains/test_reads_template.py": "p = 'templates/orders/detail_card.html'\n",
    }
    res = pick(tmp_path, ["templates/orders/detail_card.html"], extra)
    assert "tests/domains/test_reads_template.py" in res["tests"]  # 파일 이름이 나옴
    assert "tests/domains/test_order_pages.py" in res["tests"]  # 그 템플릿을 부르는 소스의 시험
    assert "tests/domains/test_other.py" not in res["tests"]


def test_markdown_picks_the_tests_that_read_docs(tmp_path):
    extra = {"tests/domains/test_reads_docs.py": "p = ROOT / 'docs/guides/X.md'\n"}
    res = pick(tmp_path, ["foms/services/orders/order_calc.py", "docs/guides/X.md"], extra)
    assert "tests/domains/test_reads_docs.py" in res["tests"]
    res2 = pick(tmp_path, ["foms/services/orders/order_calc.py"], extra)
    assert "tests/domains/test_reads_docs.py" not in res2["tests"]


def test_docs_only_push_runs_only_the_doc_reading_tests(tmp_path):
    extra = {"tests/domains/test_reads_docs.py": "p = ROOT / 'docs/guides/X.md'\n"}
    res = pick(tmp_path, ["docs/guides/X.md"], extra)
    assert res["tests"] == ["tests/domains/test_reads_docs.py"]  # harness · performance 를 붙이지 않는다(옛 빠른 길)


def test_docs_html_mockup_is_a_doc_not_an_unmatched_file(tmp_path):
    """docs/ 아래 시안 html 은 앱이 읽지 않는 문서다 — 이름이 안 나와도 전체로 돌지 않고 문서 길을 탄다(2026-12-09).
    문서 길은 이름 맞추기라 다른 문서를 읽는 시험은 붙지 않고, 그 시안 이름이 코드에 나오는 시험만 붙는다(2026-12-20)."""
    extra = {"tests/domains/test_reads_docs.py": "p = ROOT / 'docs/guides/X.md'\n",
             "tests/domains/test_reads_mockup.py": "p = 'docs/design/mockups/new_screen.html'\n"}
    res = pick(tmp_path, ["foms/services/orders/order_calc.py", "docs/design/mockups/new_screen.html"], extra)
    assert res.get("full") is not True
    assert "tests/domains/test_reads_mockup.py" in res["tests"]
    assert "tests/domains/test_reads_docs.py" not in res["tests"]


def test_visual_tests_only_when_templates_or_static_change(tmp_path):
    plain = pick(tmp_path, ["foms/services/orders/order_calc.py"])
    assert "tests/visual/test_v.py" not in plain["tests"]
    extra = {"static/js/app_widget.js": "", "tests/domains/test_widget.py": "p = 'app_widget.js'\n"}
    res = pick(tmp_path, ["static/js/app_widget.js"], extra)
    assert "tests/visual/test_v.py" in res["tests"]
    assert "tests/domains/test_widget.py" in res["tests"]


TOOL_TREE = {
    "static/js/app_widget.js": "",
    "tests/domains/test_widget.py": "p = 'app_widget.js'\n",
    "tests/visual/test_tool.py": "from tools.qa import mockup_diff\n",
    "tests/visual/test_names_tool.py": "# tools.qa 는 글에만 나온다\nX = 'from tools.qa'\n",
    "tools/qa/mockup_diff.py": "X = 1\n",
    "tests/harness/test_diff.py": "from tools.qa import mockup_diff\n",
}


def test_screen_change_skips_the_tests_of_the_mockup_tool(tmp_path):
    res = pick(tmp_path, ["static/js/app_widget.js"], TOOL_TREE)
    assert "tests/visual/test_tool.py" not in res["tests"]
    assert {"tests/visual/test_v.py", "tests/visual/test_names_tool.py"} <= set(res["tests"])


def test_mockup_tool_change_or_its_own_test_change_runs_the_tool_tests(tmp_path):
    by_tool = pick(tmp_path, ["tools/qa/mockup_diff.py"], TOOL_TREE)
    assert "tests/visual/test_tool.py" in by_tool["tests"]
    assert "tests/visual/test_v.py" not in by_tool["tests"]
    by_test = pick(tmp_path, ["tests/visual/test_tool.py"], TOOL_TREE)
    assert "tests/visual/test_tool.py" in by_test["tests"]


# --- 바뀐 파일 모으기(임시 git 저장소) ------------------------------------------------------
def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", *args], cwd=cwd, check=True, capture_output=True)


def test_changed_paths_merges_commits_dirty_and_untracked(tmp_path):
    _git(tmp_path, "init", "-q", "-b", "deploy")
    (tmp_path / "a.py").write_text("1\n", encoding="utf-8")
    (tmp_path / "b.py").write_text("1\n", encoding="utf-8")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-q", "-m", "base")
    _git(tmp_path, "update-ref", "refs/remotes/origin/deploy", "HEAD")
    (tmp_path / "c.py").write_text("1\n", encoding="utf-8")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-q", "-m", "committed")
    (tmp_path / "a.py").write_text("2\n", encoding="utf-8")  # 커밋 안 한 변경
    (tmp_path / "d.py").write_text("1\n", encoding="utf-8")  # 새 파일
    (tmp_path / "b.py").unlink()  # 지운 파일도 바뀐 파일이다
    assert sel.changed_paths("origin/deploy", tmp_path) == ["a.py", "b.py", "c.py", "d.py"]
    assert sel.changed_paths("origin/deploy", tmp_path, committed_only=True) == ["c.py"]


# --- 출력 규약 ------------------------------------------------------------------------------
def test_cli_protocol_selected_paths_are_plain_lines(capsys):
    rc = sel.main(["--paths", "tools/harness/smoke_docs_only.py"])
    lines = [x for x in capsys.readouterr().out.splitlines() if x and not x.startswith("#")]
    assert rc == 0, lines
    assert lines and all(x.startswith("tests/") and x.endswith(".py") for x in lines)
    assert "tests/harness/test_test_run_speed.py" in lines


def test_the_real_repo_harness_push_picks_only_what_is_related():
    res = sel.select(["tools/harness/smoke_docs_only.py"], ROOT)
    assert not res["full"], res["reason"]
    tests = set(res["tests"])
    assert set(sel.TestPool(ROOT).under("tests/performance/")) <= tests
    assert "tests/harness/test_test_run_speed.py" in tests and "tests/harness/test_session_worktree.py" not in tests


def test_a_long_run_asks_to_stop_at_the_first_failure(tmp_path):
    changed = ["foms/services/orders/order_calc.py"]
    short, long = (pick(tmp_path, changed, durations={"tests/domains/test_orders.py": s}) for s in (10.0, 500.0))
    assert not any("--maxfail=1" in line for line in sel.summary_lines(short))
    assert any(line.startswith("# --maxfail=1") for line in sel.summary_lines(long))


@pytest.mark.parametrize("changed, docs_only", [(["docs/a.md", "CLAUDE.md"], True), (["docs/a.md", "x.py"], False), (None, False)])
def test_rule_first_on_a_docs_only_push_keeps_only_the_doc_rules(monkeypatch, capsys, changed, docs_only):
    """git 이 실패하면(None) 문서만 바뀐 것으로 보지 않는다."""
    monkeypatch.setattr(sel, "changed_paths", lambda *a, **k: changed)
    assert sel.main(["--rule-first"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert any(line.startswith("# docs-only") for line in lines) is docs_only
    assert "tests/harness/test_hook_log_hygiene.py" in lines  # AI_STATUS 글자 수
    assert ("tests/harness/test_function_length_ratchet.py" in lines) is not docs_only


# --- 정적 파일 · 템플릿 · 한글 경로 -----------------------------------------------------------
def test_a_js_file_named_by_a_test_is_still_picked(tmp_path):
    extra = {"tests/domains/test_widget.py": "p = 'app_widget.js'\n"}
    res = pick(tmp_path, ["static/js/app_widget.js"], extra)
    assert not res["full"] and "tests/domains/test_widget.py" in res["tests"]


def test_template_counts_as_named_when_a_rendering_source_has_a_test(tmp_path):
    extra = {
        "templates/orders/lonely.html": "<p>x</p>",
        "foms/web/order_pages.py": "def f(): return render_template('orders/lonely.html')\n",
        "tests/domains/test_order_pages.py": "from foms.web import order_pages\n",
    }
    res = pick(tmp_path, ["templates/orders/lonely.html"], extra)
    assert not res["full"] and "tests/domains/test_order_pages.py" in res["tests"]


def test_partial_template_is_found_through_the_parent_template(tmp_path):
    extra = {
        "templates/orders/_row.html": "<tr/>",
        "templates/orders/list.html": "{% include 'orders/_row.html' %}",
        "tests/domains/test_list_page.py": "p = 'list.html'\n",
    }
    res = pick(tmp_path, ["templates/orders/_row.html"], extra)
    assert not res["full"] and "tests/domains/test_list_page.py" in res["tests"]


def test_git_paths_with_korean_names_come_out_plain(tmp_path):
    _git(tmp_path, "init", "-q", "-b", "deploy")
    (tmp_path / "기본.py").write_text("1\n", encoding="utf-8")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-q", "-m", "base")
    _git(tmp_path, "update-ref", "refs/remotes/origin/deploy", "HEAD")
    (tmp_path / "한글 파일.py").write_text("1\n", encoding="utf-8")
    (tmp_path / "기본.py").write_text("2\n", encoding="utf-8")
    _git(tmp_path, "add", "한글 파일.py")
    _git(tmp_path, "commit", "-q", "-m", "c")
    (tmp_path / "새것.py").write_text("1\n", encoding="utf-8")
    assert sorted(sel.changed_paths("origin/deploy", tmp_path)) == sorted(["기본.py", "새것.py", "한글 파일.py"])
