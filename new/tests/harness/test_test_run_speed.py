"""큰 시험 줄 서기 · 문서만 바뀐 푸시의 빠른 길 · 푸시 전 시험 스크립트의 약속.

설계서: docs/specs/2026-11-07-test-run-speed_SPEC.md, docs/specs/2026-12-22-push-faster_SPEC.md.
스크립트를 진짜로 돌려 순서를 보는 시험은 test_smoke_steps.py(윈도우에서만), 푸시가 먼저 가는 순서는 test_push_first_queue.py.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

from tests import _big_run_lock as lock

ROOT = Path(__file__).resolve().parents[2]


def _docs_only_module():
    spec = importlib.util.spec_from_file_location("smoke_docs_only", ROOT / "tools/harness/smoke_docs_only.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# --- §2.1 줄 서기 판정 -------------------------------------------------------------
def test_big_run_locks_only_windows_master_with_two_or_more_workers() -> None:
    assert lock.should_lock("win32", False, 4, {}) is True
    assert lock.should_lock("win32", False, "auto", {}) is True
    assert lock.should_lock("win32", False, 1, {}) is False  # 한 프로세스로 몇 파일 — 기다리지 않는다
    assert lock.should_lock("win32", False, None, {}) is False  # xdist 없이
    assert lock.should_lock("win32", True, 4, {}) is False  # xdist 일꾼은 줄을 서지 않는다(주인이 선다)
    assert lock.should_lock("linux", False, 4, {}) is False  # CI 무변화
    assert lock.should_lock("win32", False, 4, {"FOMS_PYTEST_NO_LOCK": "1"}) is False


def test_conftest_wires_the_lock_into_configure_and_unconfigure() -> None:
    src = (ROOT / "tests/conftest.py").read_text(encoding="utf-8")
    assert "_big_run_lock.configure(config)" in src
    assert "_big_run_lock.unconfigure(config)" in src


def test_lock_survives_a_dead_holder_and_has_an_upper_bound() -> None:
    src = (ROOT / "tests/_big_run_lock.py").read_text(encoding="utf-8")
    assert "_WAIT_ABANDONED" in src  # 죽은 시험이 줄을 막지 못한다
    assert lock.MAX_WAIT_S == 60 * 60  # 걸린 시험이 모두를 영영 막지 못한다


# --- §2.2 문서만 바뀐 푸시 -----------------------------------------------------------
def test_docs_only_classification() -> None:
    m = _docs_only_module()
    assert m.is_docs_only(["docs/AI_STATUS.md"]) is True
    assert m.is_docs_only(["docs/specs/a_SPEC.md", "docs/guides/b.md"]) is True
    assert m.is_docs_only(["docs/AI_STATUS.md", "app.py"]) is False
    assert m.is_docs_only(["docs/harness/foms_state_writer_allowlist.json"]) is False  # 시험이 읽는 정책 파일
    assert m.is_docs_only(["CLAUDE.md", "docs/mockups/a.html", "tools/harness/README.md"]) is True  # CI 의 문서 판정과 같다
    assert m.is_docs_only([]) is False


def test_docs_reading_tests_are_found_not_listed_by_hand() -> None:
    """2026-12-20: 바뀐 문서 이름이 시험의 코드 문자열에 나올 때만 고른다(설명 글은 뺀다) — 손으로 적은 목록이 아니다."""
    m = _docs_only_module()
    texts = {p.relative_to(ROOT).as_posix(): p.read_text(encoding="utf-8")
             for p in (ROOT / "tests").rglob("test_*.py") if "__pycache__" not in p.parts}
    found = m.doc_name_matches(["docs/AI_STATUS.md"], texts, texts)
    assert "tests/harness/test_hook_log_hygiene.py" in found  # AI_STATUS 상단 4,000자 예산
    assert 0 < len(found) < len(texts) // 20  # 전체가 아니라 몇 개만


def test_doc_needles_are_name_path_and_parent_folders_without_the_top_folder() -> None:
    m = _docs_only_module()
    assert m.doc_needles("docs/AI_STATUS.md") == ["AI_STATUS.md", "docs/AI_STATUS.md"]
    assert m.doc_needles("docs/harness/policy/DECISIONS.md") == [
        "DECISIONS.md", "docs/harness/policy/DECISIONS.md", "docs/harness/policy", "docs/harness"]
    assert m.doc_needles("README.md") == ["README.md"]
    assert m.is_doc_path("README.md") and m.is_doc_path("docs/design/a.html") and not m.is_doc_path("foms/a.py")


def _smoke_src() -> str:
    return (ROOT / "scripts/ops/pre_push_smoke.ps1").read_text(encoding="utf-8-sig")


def _full_path(src: str) -> str:
    return src.split('Invoke-SmokeStep -Name "Pytest 전체 스위트', 1)[1].split("if ($Visual) {", 1)[0]


def test_smoke_default_asks_smoke_select_and_falls_back_to_the_old_full_commands() -> None:
    """기본 길은 smoke_select 가 고른 시험만(2026-12-09). -Full · FOMS_SMOKE_FULL=1 · -Visual 이거나 고르지 못했을 때(FULL 신호 —
    git · 도구 고장)만 옛 전체 명령을 글자 그대로 돈다. 고른 목록은 파일로 넘긴다(2026-12-22 — 2천 개면 명령 줄에 안 들어간다)."""
    src = _smoke_src()
    assert "tools/harness/smoke_select.py --since-ref origin/deploy" in src
    assert "smoke_docs_only.py" not in src  # 빠른 길은 smoke_select 안으로 들어갔다(문서만 판정은 거기서 재사용)
    assert "$forceFull = ($Full -or $env:FOMS_SMOKE_FULL -eq '1')" in src
    assert "if ($forceFull) {" in src and "} elseif ($Visual) {" in src
    assert 'StartsWith("FULL:")' in src  # FULL 신호를 읽는다
    assert "if (-not $fullReason) {" in src  # 고른 길과 전체 길의 갈림
    assert 'tools/harness/pytest_from_list.py `"$pickedList`" -q -p no:playwright' in src
    # 전체 길은 옛 명령 그대로
    assert "-m pytest -q --ignore=tests/visual --ignore=tests/harness -p no:playwright -n auto --dist loadfile" in src
    assert "-m pytest -q tests/visual -p no:playwright -n auto --dist loadfile" in src
    assert "-m pytest -q tests/harness -p no:playwright -n auto --dist loadfile" in src
    # 무엇을 왜 골랐는지(되돌아간 이유 포함) 한 줄
    assert "[시험 고르기] 전체로 돈다 — $fullReason" in src
    assert "[시험 고르기] 고른 시험 $($pickedTests.Count)개 파일만 돈다" in src


def test_smoke_runs_the_rule_tests_before_everything_and_stops_there() -> None:
    """2026-12-22: 규칙 시험이 맨 먼저다. --noconftest 라 앱을 켜지 않고 줄도 서지 않는다. 걸리면 뒤 단계를 기다리지 않는다."""
    src = _smoke_src()
    steps = [src.index(mark) for mark in (
        "smoke_select.py --rule-first", "-m pytest -q -p no:playwright --noconftest -n 2 --dist loadfile", "    Exit-IfStepsFailed\n",
        "--list-visual-affecting-changes", "APP import (APP_OK)", "-m ruff check .", "\nExit-IfStepsFailed\n",
        "smoke_select.py --since-ref", "pytest_from_list.py")]
    assert steps == sorted(steps)
    assert "$ruleTests -notcontains $_" in src  # 통과한 규칙 시험을 뒤에서 다시 돌리지 않는다


def test_smoke_tells_the_queue_it_is_a_push_and_small_runs_do_not_queue() -> None:
    src = _smoke_src()
    assert f"$env:{lock.PUSH_RUN_ENV} = \"1\"" in src  # 푸시 시험이 창에서 따로 돌린 시험보다 먼저 간다(tests/_big_run_lock.py)
    assert "$splitWork = ($fullReason -or $pickedTests.Count -gt 8)" in src  # 8개 이하면 한 프로세스 — 줄을 서지 않는다
    assert "$(if ($splitWork) { ' -n auto --dist loadfile' })" in src


def test_the_push_command_and_the_script_agree_on_what_is_small() -> None:
    """차례를 받을지는 deploy_push.py 가, 일꾼을 나눌지는 스크립트가 정한다 — 수가 다르면 차례 없이 큰 시험이 돈다."""
    for rel in ("tools/harness/deploy_push.py", "tools/harness/smoke_select.py"):
        assert "\nONE_PROCESS_FILES = 8" in (ROOT / rel).read_text(encoding="utf-8"), rel
    assert "$pickedTests.Count -gt 8)" in _smoke_src()


def test_smoke_checks_the_win32_pictures_only_with_visual() -> None:
    """그림 기준이 낡았는지 보는 데 18초가 든다 — 그림을 견주는 -Visual 에서만 본다(2026-12-22)."""
    before = _smoke_src().split("--check-win32-vs-sources", 1)[0]
    assert before.rstrip().endswith("if ($Visual) {\n        & python scripts/ops/visual_baseline_stale.py")


def test_smoke_select_stderr_stays_out_of_the_picked_list() -> None:
    """2026-12-09 검토: `2>&1` 로 stderr 를 목록에 섞으면 경고 글이 시험 경로가 된다 — stdout 만 받고, 시험 경로 꼴 줄만 쓴다."""
    src = _smoke_src()
    call = src.split("$selectOut = @(", 1)[1].splitlines()[0]
    assert "smoke_select.py" in call and "2>&1" not in call
    assert "$_ -match '^tests/.+\\.py$'" in src  # 시험 경로 꼴 줄만
    assert 'StartsWith("FULL:")' in src and '$_.StartsWith("#")' in src
    assert 'where-object { -not $_.StartsWith("#") }' not in src.lower()


def test_smoke_runs_ruff_like_ci_before_pytest() -> None:
    src = _smoke_src()
    ci = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    assert "python -m ruff check ." in ci  # CI 의 명령
    assert 'Invoke-PythonCommand "-m ruff check ."' in src  # smoke 가 같은 명령 · 같은 범위
    assert src.index("APP import (APP_OK)") < src.index('Invoke-PythonCommand "-m ruff check ."')
    assert src.index('Invoke-PythonCommand "-m ruff check ."') < src.index("smoke_select.py --since-ref")


def test_smoke_runs_harness_by_default_with_eight_workers() -> None:
    """2026-11-29(설계서 docs/specs/2026-11-29-push-speed_SPEC.md): 하네스가 -Full 에만 있어 AI_STATUS 예산 ·
    500줄 래칫이 CI 에서야 깨졌다 — 전체 길에서도, 고른 길에서도 돈다. 일꾼은 8(262 → 203초),
    FOMS_SMOKE_WORKERS 로 낮춘다. 2026-12-20(docs/specs/2026-12-20-push-smoke-harness-on-demand_SPEC.md): 고른 길에서는
    하네스를 건드린 푸시만 하네스 전부, 그 밖에는 저장소 지킴 표시를 단 파일(래칫 · AI_STATUS 예산 포함)만 돈다."""
    src = _smoke_src()
    full_path = _full_path(src)
    assert "-m pytest -q tests/harness -p no:playwright -n auto --dist loadfile" in full_path
    assert "if ($Full) {" not in full_path  # 예전: 하네스는 -Full 에만
    assert '$smokeWorkers = if ($env:FOMS_SMOKE_WORKERS) { $env:FOMS_SMOKE_WORKERS } else { "8" }' in src
    assert src.index("$env:PYTEST_XDIST_AUTO_NUM_WORKERS = $smokeWorkers") < src.index("Pytest 전체 스위트")
    select_src = (ROOT / "tools/harness/smoke_select.py").read_text(encoding="utf-8")
    assert 'ALWAYS_DIRS = ("tests/performance/",)' in select_src
    assert 'HARNESS_TESTS_DIR = "tests/harness/"' in select_src
    for guard in ("test_file_size_ratchet.py", "test_hook_log_hygiene.py"):
        assert (ROOT / "tests/harness" / guard).read_text(encoding="utf-8").startswith("# smoke-select: repo-guard\n"), guard
