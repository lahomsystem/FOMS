# smoke-select: repo-guard
"""가벼운 푸시 전 시험 — tools/harness/smoke_select.py 의 고르기 · 되돌아가기 규칙.

설계서: docs/specs/2026-12-09-push-queue-lean-smoke_SPEC.md §2. 임시 저장소(파일 몇 개)에 주입해서 규칙마다 하나씩 본다.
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
    # 고른 몫이 60% 를 넘지 않도록 시험 파일을 넉넉히 깔아 둔다.
    **{f"tests/domains/test_filler{i}.py": "def test_f(): pass\n" for i in range(60)},
}


def pick(tmp_path: Path, changed: list[str], extra: dict[str, str] | None = None, durations=None) -> dict:
    root = make_tree(tmp_path, {**BASE_TREE, **(extra or {})})
    return sel.select(changed, root, durations if durations is not None else {})


# --- 되돌아가기 조건: 하나씩 ---------------------------------------------------------------
def test_full_when_nothing_changed(tmp_path):
    res = pick(tmp_path, [])
    assert res["full"] and "바뀐 파일이 없다" in res["reason"]


@pytest.mark.parametrize(
    "path",
    [
        "models.py", "app.py", "run.py", "tests/conftest.py", "tests/domains/conftest.py",
        "foms/platform/blueprints.py", "migrations/versions/abc.py", "requirements.txt", "requirements-dev.txt",
        "pyproject.toml", "pytest.ini", "setup.cfg", "Dockerfile", ".github/workflows/ci.yml",
        "scripts/ops/pre_push_smoke.ps1", "tools/harness/smoke_select.py",
    ],
)
def test_full_when_a_broad_file_changes(tmp_path, path):
    res = pick(tmp_path, ["foms/services/orders/order_calc.py", path])
    assert res["full"] and path in res["reason"]


def test_broad_patterns_do_not_catch_look_alikes(tmp_path):
    # foms/models.py · 다른 폴더의 app.py 는 "넓은 파일" 이 아니다(루트 models.py · app.py 만).
    extra = {"foms/services/models.py": "", "tests/domains/test_m.py": "from foms.services import models\n"}
    res = pick(tmp_path, ["foms/services/models.py"], extra)
    assert not res["full"], res["reason"]
    assert "tests/domains/test_m.py" in res["tests"]


def test_full_when_more_than_sixty_files_changed(tmp_path):
    changed = [f"foms/services/orders/order_calc{i}.py" for i in range(61)]
    res = pick(tmp_path, changed)
    assert res["full"] and "61개" in res["reason"]
    assert not pick(tmp_path, ["foms/services/orders/order_calc.py"] * 1)["full"]


def test_sixty_files_exactly_is_allowed(tmp_path):
    names = [f"mod{i}" for i in range(60)]
    extra = {f"foms/x/{n}.py": "" for n in names}
    extra["tests/domains/test_many.py"] = "\n".join(f"import {n}" for n in names)
    res = pick(tmp_path, [f"foms/x/{n}.py" for n in names], extra)
    assert not res["full"], res["reason"]


def test_full_when_picked_share_is_over_sixty_percent(tmp_path):
    secs = {"tests/domains/test_orders.py": 1000.0, "tests/domains/test_other.py": 10.0}
    res = pick(tmp_path, ["foms/services/orders/order_calc.py"], durations=secs)
    assert res["full"] and "전체의" in res["reason"]
    small = {"tests/domains/test_orders.py": 1.0, "tests/domains/test_other.py": 100.0}
    assert not pick(tmp_path, ["foms/services/orders/order_calc.py"], durations=small)["full"]


def test_full_when_a_python_source_is_named_by_no_test(tmp_path):
    res = pick(tmp_path, ["foms/services/orders/order_calc.py", "foms/services/nobody_knows_me.py"])
    assert res["full"] and "nobody_knows_me.py" in res["reason"] and "이름이 안 나오는" in res["reason"]


def test_full_when_command_line_is_too_long(tmp_path, monkeypatch):
    monkeypatch.setattr(sel, "MAX_COMMAND_CHARS", 40)
    res = pick(tmp_path, ["foms/services/orders/order_calc.py"])
    assert res["full"] and "명령 줄" in res["reason"]


def test_full_when_git_fails(tmp_path, capsys):
    assert sel.changed_paths("no/such/ref", tmp_path) is None  # git 저장소가 아닌 폴더
    rc = sel.main(["--since-ref", "no/such/ref-anywhere"])
    out = capsys.readouterr().out
    assert rc == 1 and out.startswith("FULL: ")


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


@pytest.mark.parametrize("path", [
    ".claude/hooks/order_hook.py", "tools/harness/deploy_push.py", "tests/harness/test_h.py",
    "scripts/ops/pre_push_smoke.ps1", "docs/harness/policy/DECISIONS.md", "CLAUDE.md", "AGENTS.md", ".mcp.json",
])
def test_harness_paths_trigger_every_harness_test(path):
    assert sel.touches_harness(["foms/services/orders/order_calc.py", path])


@pytest.mark.parametrize("path", ["foms/services/orders/order_calc.py", "docs/AI_STATUS.md", "static/js/a.js",
                                  "tests/domains/test_orders.py", "docs/specs/x_SPEC.md", "tools/ops/check.py"])
def test_app_paths_do_not_trigger_harness_tests(path):
    assert not sel.touches_harness([path])


def test_harness_push_runs_every_harness_test(tmp_path):
    res = pick(tmp_path, ["foms/services/orders/order_calc.py", "tests/harness/test_h.py"], HARNESS_TREE)
    assert not res["full"], res["reason"]
    for t in ("tests/harness/test_h.py", "tests/harness/test_guard.py", "tests/harness/test_tool_scan.py"):
        assert t in res["tests"]


def test_real_repo_app_push_keeps_the_ratchet_and_status_budget_guards():
    """11-29 에 CI 에서야 깨졌던 두 가지(500줄 래칫 · AI_STATUS 4,000자)는 앱만 바꾼 푸시에서도 돈다."""
    res = sel.select(["foms/services/channel_measure_message.py"], ROOT)
    assert not res["full"], res["reason"]
    for t in ("tests/harness/test_file_size_ratchet.py", "tests/harness/test_hook_log_hygiene.py"):
        assert t in res["tests"], t
    assert "tests/harness/test_session_worktree.py" not in res["tests"]  # 임시 폴더에서 도구만 시험한다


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


# --- 출력 규약 ------------------------------------------------------------------------------
def test_cli_protocol_full_line_and_exit_code(capsys):
    assert sel.main(["--paths"]) == 1
    assert capsys.readouterr().out.strip() == "FULL: 바뀐 파일이 없다"
    assert sel.main(["--paths", "models.py", "--json"]) == 1
    data = json.loads(capsys.readouterr().out)
    assert data["full"] is True and "models.py" in data["reason"]


def test_cli_protocol_selected_paths_are_plain_lines(capsys):
    rc = sel.main(["--paths", "tools/harness/smoke_docs_only.py"])
    lines = [x for x in capsys.readouterr().out.splitlines() if x and not x.startswith("#")]
    assert rc == 0, lines
    assert lines and all(x.startswith("tests/") and x.endswith(".py") for x in lines)
    assert "tests/harness/test_test_run_speed.py" in lines


def test_the_real_repo_harness_push_picks_harness_and_performance_dirs():
    res = sel.select(["tools/harness/smoke_docs_only.py"], ROOT)
    assert not res["full"], res["reason"]
    for d in ("tests/harness/", "tests/performance/"):
        every = {p.relative_to(ROOT).as_posix() for p in (ROOT / d.rstrip("/")).rglob("test_*.py")}
        assert every <= set(res["tests"]), d


# --- 검토 보완(2026-12-09): 비 .py 도 이름 0건이면 전체 · 넓게 닿는 설정 · 한글 경로 ------------------
def test_full_when_a_js_file_is_named_by_no_test(tmp_path):
    res = pick(tmp_path, ["static/js/nobody_uses_me.js"])
    assert res["full"] and "nobody_uses_me.js" in res["reason"] and "이름이 안 나오는" in res["reason"]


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


def test_full_when_a_template_has_no_test_and_no_rendering_source(tmp_path):
    res = pick(tmp_path, ["templates/orders/orphan.html"], {"templates/orders/orphan.html": "<p/>"})
    assert res["full"] and "orphan.html" in res["reason"]


def test_partial_template_is_found_through_the_parent_template(tmp_path):
    extra = {
        "templates/orders/_row.html": "<tr/>",
        "templates/orders/list.html": "{% include 'orders/_row.html' %}",
        "tests/domains/test_list_page.py": "p = 'list.html'\n",
    }
    res = pick(tmp_path, ["templates/orders/_row.html"], extra)
    assert not res["full"] and "tests/domains/test_list_page.py" in res["tests"]


def test_partial_template_with_a_parent_but_no_test_anywhere_is_full(tmp_path):
    extra = {"templates/orders/_row.html": "<tr/>", "templates/orders/list.html": "{% include 'orders/_row.html' %}"}
    assert pick(tmp_path, ["templates/orders/_row.html"], extra)["full"]


@pytest.mark.parametrize(
    "path",
    ["tools/foo.toml", "config/x.ini", "config/y.cfg", ".env.example", "perf_budgets.json",
     "tests/fixtures/sample.json", "tests/_helpers.py", "tests/domains/_util.py", "tests/domains/data/a.csv"],
)
def test_full_when_a_widely_touching_config_or_test_support_file_changes(tmp_path, path):
    res = pick(tmp_path, ["foms/services/orders/order_calc.py", path])
    assert res["full"] and "넓게 닿는" in res["reason"]


def test_test_files_themselves_are_not_broad(tmp_path):
    assert not pick(tmp_path, ["tests/domains/test_orders.py"])["full"]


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
