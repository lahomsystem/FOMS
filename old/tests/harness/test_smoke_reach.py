"""smoke_select 가 바뀐 파일의 이름을 시험에서 바로 못 찾을 때 찾아가는 길.

쓰는 소스 따라 올라가기 · 화면 주소 · tests/ 도우미 · 다른 시험에서 빌려 쓰는 이름 · 폴더 경로를 하나씩 본다.
설계서: docs/specs/2026-12-22-push-faster_SPEC.md §2.2. 전부 도는 때와 기본 규칙은 test_smoke_select.py.
"""
from __future__ import annotations

import ast
import importlib.util
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
ALWAYS = "tests/performance/test_p.py"


def _load():
    spec = importlib.util.spec_from_file_location("smoke_select_reach_under_test", ROOT / "tools/harness/smoke_select.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


sel = _load()


def reach(tmp_path: Path, changed: str, files: dict[str, str]) -> tuple[set[str], str]:
    """files 로 임시 저장소를 만들고 changed 하나만 바뀐 푸시를 고른다 → (늘 도는 것을 뺀 시험, 알림 글)."""
    for rel, text in {ALWAYS: "def test_p(): pass\n", **files}.items():
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    res = sel.select([changed], tmp_path, {})
    assert not res["full"], res["reason"]
    return set(res["tests"]) - {ALWAYS}, "\n".join(res["notes"])


# --- 쓰는 소스를 따라 올라가기 ----------------------------------------------------------------
LADDER = {
    "foms/services/leaf_calc.py": "",
    "foms/services/step_one.py": "from foms.services import leaf_calc\n",
    "foms/services/step_two.py": "from foms.services import step_one\n",
    "foms/web/step_three.py": "from foms.services import step_two\n",
    "foms/web/step_four.py": "from foms.web import step_three\n",
}


@pytest.mark.parametrize("tested, found", [("step_one", True), ("step_two", True), ("step_three", True), ("step_four", False)])
def test_climbs_three_levels_to_a_source_that_has_a_test(tmp_path, tested, found):
    tests, notes = reach(tmp_path, "foms/services/leaf_calc.py", {**LADDER, "tests/domains/test_page.py": f"import {tested}\n"})
    assert tests == ({"tests/domains/test_page.py"} if found else set())
    assert ("닿는 시험을 못 찾은 파일 1개" in notes) is not found


def test_each_branch_stops_at_the_first_source_that_has_a_test(tmp_path):
    files = {
        "foms/services/leaf_calc.py": "",
        "foms/services/near_flow.py": "import leaf_calc\n",
        "foms/web/near_page.py": "import near_flow\n",
        "foms/services/far_flow.py": "import leaf_calc\n",
        "foms/web/far_page.py": "import far_flow\n",
        "tests/domains/test_near.py": "import near_flow\n",
        "tests/domains/test_near_page.py": "import near_page\n",
        "tests/domains/test_far_page.py": "import far_page\n",
    }
    tests, _ = reach(tmp_path, "foms/services/leaf_calc.py", files)
    assert tests == {"tests/domains/test_near.py", "tests/domains/test_far_page.py"}


def test_a_source_with_its_own_test_does_not_climb(tmp_path):
    files = {**LADDER, "tests/domains/test_leaf.py": "import leaf_calc\n", "tests/domains/test_one.py": "import step_one\n"}
    assert reach(tmp_path, "foms/services/leaf_calc.py", files)[0] == {"tests/domains/test_leaf.py"}


def test_a_style_sheet_climbs_through_the_bundle_to_the_page(tmp_path):
    files = {
        "static/css/part_box.css": "",
        "static/css/bundle_all.css": "@import url('part_box.css');\n",
        "templates/desk_page.html": "<link href='/static/css/bundle_all.css'>",
        "tests/domains/test_desk.py": "p = 'desk_page.html'\n",
    }
    assert reach(tmp_path, "static/css/part_box.css", files)[0] == {"tests/domains/test_desk.py"}


def test_a_common_name_is_followed_through_a_relative_import(tmp_path):
    """helpers.py 처럼 흔한 이름은 폴더까지 맞아야 쓰는 것으로 친다. 같은 폴더의 `from .helpers` 도 센다."""
    files = {
        "foms/services/price/helpers.py": "",
        "foms/services/price/price_flow.py": "from .helpers import total\n",
        "foms/services/stock/stock_flow.py": "from .helpers import total\n",
        "tests/domains/test_price.py": "import price_flow\n",
        "tests/domains/test_stock.py": "import stock_flow\n",
    }
    assert reach(tmp_path, "foms/services/price/helpers.py", files)[0] == {"tests/domains/test_price.py"}


def test_an_everyday_word_needs_the_folder_path_too(tmp_path):
    """표에 없는 이름도 마흔 개가 넘는 시험에 나오면 흔한 낱말이다."""
    files = {"foms/services/shipping/parcel.py": "", "tests/domains/test_parcel.py": "from foms.services.shipping import parcel\n"}
    words = {f"tests/domains/test_word{i}.py": "parcel = 1\n" for i in range(40)}
    assert reach(tmp_path, "foms/services/shipping/parcel.py", {**files, **words})[0] == {"tests/domains/test_parcel.py"}
    fewer = dict(list(words.items())[:5])
    named = {"tests/domains/test_file_name.py": "p = 'parcel.py'\n", "tests/domains/test_tail.py": "p = 'sub-parcel.py'\n"}
    tests, _ = reach(tmp_path / "fewer", "foms/services/shipping/parcel.py", {**files, **fewer, **named})
    assert tests == {"tests/domains/test_parcel.py", "tests/domains/test_file_name.py"}  # 한 낱말 이름은 적게 나와도 같다


def test_a_file_name_is_matched_from_the_start_of_a_word(tmp_path):
    files = {"static/js/undo.js": "", "tests/domains/test_undo.py": "p = 'js/undo.js'\n", "tests/domains/test_sheet.py": "p = 'sheet-undo.js'\n"}
    assert reach(tmp_path, "static/js/undo.js", files)[0] == {"tests/domains/test_undo.py"}


def test_finding_only_an_always_run_test_keeps_looking(tmp_path):
    """늘 도는 시험에 이름이 나왔다고 멈추면, 그 파일을 쓰는 화면의 시험을 놓친다."""
    scan = {"tests/domains/test_sweep.py": "ROOT.rglob('*.py')\nKNOWN = ['leaf_calc']\n"}
    tests, notes = reach(tmp_path, "foms/services/leaf_calc.py", {**LADDER, **scan, "tests/domains/test_page.py": "import step_one\n"})
    assert "tests/domains/test_page.py" in tests
    alone, notes = reach(tmp_path / "alone", "foms/services/leaf_calc.py", {"foms/services/leaf_calc.py": "", **scan})
    assert alone == set(scan) and "못 찾은" not in notes


# --- 저장소를 훑는 도구를 거친 시험 ----------------------------------------------------------------
@pytest.mark.parametrize("line, found", [
    ("from tools.harness import sweep_all", True),
    ("from tools.harness import (\n    other,\n    sweep_all,\n)", True),
    ("import tools.harness.sweep_all as s", True),
    ("p = 'tools/harness/sweep_all.py'", True),
    ("p = ROOT / 'tools' / 'harness' / 'sweep_all.py'", True),
    ("from tests.support.sweep_kit import *", True),
    ("sweep_all = 1", False),
    ("from tools.harness import quiet_tool", False),
])
def test_a_test_that_sweeps_through_a_tool_always_runs(tmp_path, line, found):
    files = {
        "tools/harness/sweep_all.py": "def go(r):\n    return r.rglob('*.py')\n",
        "tools/harness/quiet_tool.py": "",
        "tests/support/sweep_kit.py": "import os\nos.walk('foms')\n",
        "tests/domains/test_through.py": line + "\n",
    }
    assert reach(tmp_path, "foms/services/lonely.py", files)[0] == ({"tests/domains/test_through.py"} if found else set())


def test_the_ci_time_table_is_an_ordinary_file(tmp_path):
    """tests/conftest.py 가 읽지만 CI 에서만 쓴다 — 시간표를 고쳤다고 전체를 돌리지 않는다."""
    files = {
        "tests/ci_shard_durations.json": "{}", "tests/conftest.py": "p = 'ci_shard_durations.json'\n",
        "tests/domains/test_shard_rule.py": "p = 'tests/ci_shard_durations.json'\n", "tests/domains/test_other.py": "",
    }
    assert reach(tmp_path, "tests/ci_shard_durations.json", files)[0] == {"tests/domains/test_shard_rule.py"}


@pytest.mark.parametrize("path", ["foms/platform/request_limits.py", "foms/platform/brand_new_hook.py"])
def test_a_listed_or_new_platform_file_is_ordinary(tmp_path, path):
    files = {path: "", "tests/domains/test_named.py": f"p = '{path}'\n", "tests/domains/test_other.py": ""}
    assert reach(tmp_path, path, files)[0] == {"tests/domains/test_named.py"}


# --- 화면 주소 -------------------------------------------------------------------------------
DESK = {
    "foms/web/desk_bp.py": 'desk_bp = Blueprint("desk", __name__, url_prefix="/parcel")\n',
    "foms/web/desk_routes.py": (
        'BASE = "/labels"\n'
        '@desk_bp.route("/box/<int:box_id>/open")\ndef a(): ...\n'
        '@desk_bp.post("/by/<code>")\ndef b(): ...\n'
        '@desk_bp.route(f"{BASE}/print")\ndef c(): ...\n'
    ),
}


@pytest.mark.parametrize("call, found", [
    ('client.get("/parcel/box/7/open")', True),
    ('client.get(f"/parcel/box/{box.id}/open?tab=1")', True),
    ('page.goto(f"{base}/parcel/box/3/open")', True),
    ("fetch(`/parcel/by/${code}`)", True),
    ('client.post("/parcel/by/AB-1")', True),
    ('client.get("/parcel/labels/print")', True),
    ('client.get("/box/7/open")', False),  # 블루프린트 앞머리가 빠진 다른 주소
    ('client.get("/admin/parcel/box/7/open")', False),  # 더 긴 주소의 꼬리
    ('client.get("/parcel/box/7/opened")', False),
    ('client.get("/parcel/box/latest/open")', False),  # 번호 자리에 글자
])
def test_a_route_file_is_found_by_the_address_a_test_calls(tmp_path, call, found):
    tests, notes = reach(tmp_path, "foms/web/desk_routes.py", {**DESK, "tests/domains/test_calls.py": f"{call}\n"})
    assert tests == ({"tests/domains/test_calls.py"} if found else set())
    assert ("닿는 시험을 못 찾은 파일" in notes) is not found


def test_climbing_reaches_a_page_by_its_address(tmp_path):
    files = {**DESK, "foms/services/box_calc.py": "", "tests/domains/test_calls.py": 'client.get("/parcel/box/7/open")\n'}
    files["foms/web/desk_routes.py"] += "from foms.services import box_calc\n"
    assert reach(tmp_path, "foms/services/box_calc.py", files)[0] == {"tests/domains/test_calls.py"}


@pytest.mark.parametrize("path, found", [
    ("foms/web/desk_routes.py", True), ("foms/platform/blueprints.py", True), ("foms/services/box_calc.py", False),
])
def test_changed_addresses_run_the_tests_that_sweep_every_address(tmp_path, path, found):
    files = {**DESK, "foms/platform/blueprints.py": "", "foms/services/box_calc.py": "",
             "tests/security/test_every_route.py": "for rule in app.url_map.iter_rules(): ...\n"}
    assert (reach(tmp_path, path, files)[0] == {"tests/security/test_every_route.py"}) is found


# --- tests/ 도우미와 빌려 쓰는 이름 -------------------------------------------------------------
def test_a_source_named_only_in_a_helper_runs_the_tests_that_use_the_helper(tmp_path):
    files = {
        "foms/web/desk_page.py": "",
        "tests/support/draw_desk.py": "from foms.web import desk_page\n",
        "tests/support/draw_all.py": "from tests.support import draw_desk\n",
        "tests/domains/test_near.py": "from tests.support.draw_desk import draw\n",
        "tests/domains/test_far.py": "from tests.support.draw_all import draw\n",
        "tests/domains/test_other.py": "x = 1\n",
    }
    expected = {"tests/domains/test_near.py", "tests/domains/test_far.py"}
    assert reach(tmp_path, "foms/web/desk_page.py", files)[0] == expected
    assert reach(tmp_path, "tests/support/draw_desk.py", files)[0] == expected  # 도우미 자신이 바뀌어도 같다


BORROWED = {
    "foms/web/desk_page.py": "",
    "tests/domains/test_desk.py": "import desk_page\nHOME = '/parcel/home'\n",
    "tests/domains/test_borrows.py": "from tests.domains.test_desk import HOME\n",
    "tests/domains/test_borrows_module.py": "from tests.domains import test_desk\n",
    "tests/domains/test_second_hand.py": "from tests.domains.test_borrows import HOME\n",
    "tests/support/seed_desk.py": "from tests.domains.test_desk import HOME\n",
    "tests/services/test_seeded.py": "from tests.support.seed_desk import HOME\n",
    "tests/visual/test_draws.py": "from tests.domains.test_desk import HOME\n",
}


@pytest.mark.parametrize("path", ["foms/web/desk_page.py", "tests/domains/test_desk.py"])
def test_tests_that_borrow_from_a_picked_test_run_too(tmp_path, path):
    """한 단계만 따라간다. tests/visual 은 화면 파일이 바뀔 때만 도니 빌려 써도 안 붙는다."""
    assert reach(tmp_path, path, BORROWED)[0] == {
        "tests/domains/test_desk.py", "tests/domains/test_borrows.py", "tests/domains/test_borrows_module.py",
        "tests/services/test_seeded.py",
    }


CONFTESTS = {
    "tests/support/seed_rows.py": "",
    "tests/domains/conftest.py": "from tests.support import seed_rows\n",
    "tests/domains/test_a.py": "x = 1\n",
    "tests/services/test_b.py": "x = 1\n",
    "tests/harness/test_h.py": "x = 1\n",
    "tests/visual/test_tool.py": "from tools.qa import mockup_diff\n",
}


@pytest.mark.parametrize("path", ["tests/support/seed_rows.py", "tests/domains/conftest.py"])
def test_a_folder_conftest_reaches_every_test_of_that_folder(tmp_path, path):
    assert reach(tmp_path, path, CONFTESTS)[0] == {"tests/domains/test_a.py"}


def test_a_helper_of_the_top_conftest_reaches_every_test(tmp_path):
    files = {**CONFTESTS, "tests/_line_up.py": "", "tests/conftest.py": "from tests import _line_up\n"}
    tests, notes = reach(tmp_path, "tests/_line_up.py", files)
    assert tests == {"tests/domains/test_a.py", "tests/services/test_b.py", "tests/harness/test_h.py"}
    assert "모든 화면에 닿는 파일이 바뀌어" in notes and "tests/_line_up.py — tests/conftest.py 가 쓴다" in notes


# --- 앱이 읽는 목록 · 폴더 경로 -----------------------------------------------------------------
def test_an_app_list_under_docs_harness_is_a_source_not_a_harness_change(tmp_path):
    files = {
        "docs/harness/foms_write_doors.json": "[]",
        "foms/services/door_guard.py": "LIST = 'docs/harness/foms_write_doors.json'\n",
        "tests/domains/test_door_guard.py": "import door_guard\n",
        "tests/domains/test_reads_docs.py": "p = 'docs/harness'\n",
        "tests/harness/test_h.py": "x = 1\n",
    }
    tests, _ = reach(tmp_path, "docs/harness/foms_write_doors.json", files)
    assert tests == {"tests/domains/test_door_guard.py"}


@pytest.mark.parametrize("path, tests", [
    ("config/price/table.csv", {"tests/domains/test_price_folder.py"}),  # 가까운 폴더가 먼저
    ("config/price/2026/table.csv", {"tests/domains/test_price_folder.py"}),
    ("migrations/versions/abc_add.py", {"tests/domains/test_migrations.py"}),
    ("foms/services/lonely.py", set()),  # 마이그레이션이 아닌 파이썬은 폴더만으로 안 고른다
    ("config/loose.csv", set()),  # 맨 위 폴더 하나만 겹치는 것은 안 센다
])
def test_the_folder_path_is_the_last_clue(tmp_path, path, tests):
    files = {
        "tests/domains/test_price_folder.py": "p = 'config/price'\n",
        "tests/domains/test_migrations.py": "p = 'migrations/versions'\n",
        "tests/domains/test_services_folder.py": "p = 'foms/services'\n",
        "tests/domains/test_config.py": "p = 'config'\n",
    }
    found, notes = reach(tmp_path, path, files)
    assert found == tests and ("닿는 시험을 못 찾은 파일" in notes) is not bool(tests)


# --- 맨 먼저 도는 규칙 시험 ---------------------------------------------------------------------
RULE_FILES = {
    "tests/harness/test_file_size_ratchet.py", "tests/harness/test_function_length_ratchet.py",
    "tests/harness/test_hook_log_hygiene.py", "tests/contracts/runtime/test_layer_dependency_ratchet.py",
}


def test_the_rule_tests_are_listed_and_need_no_conftest(capsys):
    """푸시 전 시험은 이 파일들을 `--noconftest` 로 돌린다. conftest 의 준비물을 받는 시험에 표지를 달면 여기서 걸린다.

    바뀐 파일은 직접 준다. 안 주면 지금 가지를 읽어서, 문서만 고친 푸시에서는 규칙 시험이 빠진 목록이 나온다.
    """
    assert sel.main(["--rule-first", "--paths", "app.py"]) == 0
    listed = capsys.readouterr().out.split()
    assert RULE_FILES <= set(listed)
    for rel in listed:
        text = (ROOT / rel).read_text(encoding="utf-8")
        # 훅이나 도구를 부르는 시험은 conftest 가 로그 · 장부를 임시 폴더로 돌려 주지 않으면 진짜 기록에 쓴다.
        assert rel in RULE_FILES or not re.search(r"\b(subprocess|importlib|runpy)\b", text), f"{rel}: 다른 코드를 부르는 시험은 맨 먼저 못 돌린다"
        tree = ast.parse(text)
        functions = [f for f in ast.walk(tree) if isinstance(f, ast.FunctionDef)]
        own = {f.name for f in functions}  # 이 파일이 스스로 만든 준비물
        given = {"tmp_path", "monkeypatch"} | own  # 앞의 둘은 pytest 가 준다
        for call in ast.walk(tree):
            if isinstance(call, ast.Call) and getattr(call.func, "attr", "") == "parametrize" and isinstance(call.args[0], ast.Constant):
                given |= set(re.split(r"\s*,\s*", call.args[0].value))
        wanted = {a.arg for f in functions if f.name.startswith("test_") for a in f.args.args}
        assert wanted <= given, f"{rel}: conftest 없이 못 받는 준비물 {sorted(wanted - given)}"


def test_the_rule_tag_counts_only_at_the_top_of_a_test_file(tmp_path):
    files = {
        "tests/domains/test_tagged.py": '# smoke-select: rule-first\n"""설명"""\n',
        "tests/harness/test_second.py": "# smoke-select: repo-guard\n# smoke-select: rule-first\n",
        "tests/domains/test_quotes.py": '"""설명"""\n# smoke-select: rule-first\n',
    }
    reach(tmp_path, "foms/x.py", files)
    assert sel.rule_first_tests(tmp_path) == ["tests/domains/test_tagged.py", "tests/harness/test_second.py"]


# --- 독립 검토에서 나온 구멍(2026-12-22) ---------------------------------------------------------
def test_a_migration_always_picks_the_tests_of_its_folder(tmp_path):
    """이름을 적은 시험이 따로 있어도, 갈래가 둘이 됐는지 보는 시험은 빠지지 않는다."""
    files = {
        "tests/domains/test_named.py": "m = 'abc_add'\n",
        "tests/domains/test_alembic_single_head.py": "p = 'migrations/versions'\n",
    }
    tests, _ = reach(tmp_path, "migrations/versions/abc_add.py", files)
    assert tests == {"tests/domains/test_named.py", "tests/domains/test_alembic_single_head.py"}


@pytest.mark.parametrize("route", ["_PREFIX, methods=['GET']", "_PREFIX", "_PREFIX + '/list'", "f'{_PREFIX}/list'"])
def test_an_address_written_with_a_constant_is_read(tmp_path, route):
    files = {
        "foms/api/lonely_page.py": f'bp = Blueprint("x", __name__)\n_PREFIX = "/api/lonely"\n@bp.route({route})\ndef f(): ...\n',
        "tests/domains/test_call.py": f"client.get('/api/lonely{'/list' if 'list' in route else ''}')\n",
        "tests/domains/test_other.py": "client.get('/api/other')\n",
    }
    tests, _ = reach(tmp_path, "foms/api/lonely_page.py", files)
    assert tests == {"tests/domains/test_call.py"}


@pytest.mark.parametrize("now", [None, 'bp = Blueprint("x", __name__, url_prefix="/api/old")\n@bp.get("/new")\ndef f(): ...\n'])
def test_the_tests_of_a_removed_address_are_picked(tmp_path, now):
    """라우트 파일을 지우거나 주소를 바꾸면, 옛 주소를 부르는 시험이 걸릴 시험이다."""
    before = 'bp = Blueprint("x", __name__, url_prefix="/api/old")\n@bp.get("/gone")\ndef f(): ...\n'
    files = {
        ALWAYS: "def test_p(): pass\n",
        "tests/domains/test_call.py": "client.get('/api/old/gone')\n",
        "tests/domains/test_sweep.py": "app.url_map.iter_rules()\n",
        "tests/domains/test_other.py": "client.get('/api/other')\n",
        **({"foms/api/moved_page.py": now} if now else {}),
    }
    for rel, text in files.items():
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    res = sel.select(["foms/api/moved_page.py"], tmp_path, {}, sources=sel.SourceIndex(tmp_path, lambda rel: before))
    assert set(res["tests"]) - {ALWAYS} == {"tests/domains/test_call.py", "tests/domains/test_sweep.py"}


def test_the_text_before_a_change_comes_from_git():
    assert "def select" in sel.text_before("tools/harness/smoke_select.py", "HEAD")
    assert sel.text_before("tools/harness/no_such_file.py", "HEAD") == ""


def test_a_file_that_did_not_exist_before_is_not_asked_from_git(monkeypatch):
    """새 파일이 수백 개인 푸시에서 git 을 수백 번 부르지 않는다."""
    asked: list[str] = []
    before = sel.texts_before("HEAD")
    monkeypatch.setattr(sel, "text_before", lambda rel, *_: asked.append(rel) or "옛 글")
    assert before("tools/harness/no_such_file.py") == ""
    assert before("tools/harness/smoke_select.py") == "옛 글"
    assert asked == ["tools/harness/smoke_select.py"]


def test_sources_shared_by_many_changed_files_are_searched_once(tmp_path, monkeypatch):
    """같은 소스를 거쳐 올라가는 파일이 여럿이어도, 그 소스를 쓰는 곳과 그 시험은 한 번씩만 찾는다."""
    files = {
        **{f"foms/deep/part_{n}.py": "X = 1\n" for n in range(4)},
        "foms/deep/gather_parts.py": "".join(f"from foms.deep import part_{n}\n" for n in range(4)),
        "foms/deep/screen_of_parts.py": "from foms.deep import gather_parts\n",
        "tests/domains/test_screen.py": "import foms.deep.screen_of_parts\n",
    }
    for rel, text in files.items():
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    searched: list[str] = []
    real = sel.SourceIndex._find_users
    monkeypatch.setattr(sel.SourceIndex, "_find_users", lambda self, rel: searched.append(rel) or real(self, rel))
    res = sel.select([f"foms/deep/part_{n}.py" for n in range(4)], tmp_path, {})
    assert "tests/domains/test_screen.py" in res["tests"]
    assert searched.count("foms/deep/gather_parts.py") == 1


def test_tests_that_scan_through_a_helper_always_run():
    assert sel.REPO_SCAN.search("from tests.support.source_scan_helpers import repo_pin_scan_sources")


# --- 폴더 이름 없이 부르는 도구 · 조각으로 적은 준비물 폴더 ---------------------------------------------
@pytest.mark.parametrize("changed, line", [
    ("tools/harness/paths.py", "from paths import root"),
    (".claude/hooks/keep/edits.py", "import edits"),
])
def test_a_tool_called_without_its_folder_name_finds_its_test(tmp_path, changed, line):
    files = {changed: "", "tests/domains/test_tool.py": f"def test_x():\n    {line}\n", "tests/domains/test_other.py": "paths = edits = 1\n"}
    assert reach(tmp_path, changed, files)[0] == {"tests/domains/test_tool.py"}


def test_a_note_that_only_tests_read_is_not_a_document(tmp_path):
    changed = "tests/harness/fixtures/replay/report_one.md"
    files = {
        changed: "글",
        "tests/harness/replay_support.py": 'FIX = HERE / "fixtures" / "replay"\n',
        "tests/harness/test_replay_b.py": "import replay_support\n",
        "tests/domains/test_other.py": "x = 1\n",
    }
    assert reach(tmp_path, changed, files)[0] == {"tests/harness/test_replay_b.py"}
