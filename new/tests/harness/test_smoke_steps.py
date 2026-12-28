"""푸시 전 시험 스크립트(scripts/ops/pre_push_smoke.ps1)를 임시 저장소에서 진짜로 돌려 순서와 멈추는 자리를 본다.

설계서 docs/specs/2026-12-22-push-faster_SPEC.md §2.1 · §2.3. 스크립트 글은 test_test_run_speed.py 가 붙든다.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = "scripts/ops/pre_push_smoke.ps1"
pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="윈도우에서만 쓰는 스크립트다")

RULE = "tests/test_rule.py"
# 지나간 단계를 하나에 한 파일씩 남긴다 — 두 일꾼이 한 파일에 함께 쓰면 줄이 사라진다.
LOG = """
import os, time

def log(what):
    name = os.path.join(os.environ["STEPS"], f"{time.perf_counter_ns():020d}-{os.getpid()}")
    with open(name, "w", encoding="utf-8") as fh:
        fh.write(what)
"""
PAGE = LOG + """
def test_page():
    log("시험 " + os.environ.get("PYTEST_XDIST_WORKER", "혼자") + " 푸시=" + os.environ.get("FOMS_PYTEST_PUSH_RUN", ""))
    assert %s
"""
PICKER = LOG + """
import sys
if "--rule-first" in sys.argv:
    print(%r)
else:
    log("고르기")
    print("# 설명")
    print(%r)
"""


def smoke(repo: Path, picked: list[str], rule_ok: bool = True, app: str = "", page_ok: bool = True,
          docs_only: bool = False, stop_at_first: bool = False, dev: str = "", stage: str = "", rules: str = RULE) -> tuple[int, list[str], str]:
    """picked 를 고르는 임시 저장소에서 스크립트를 돌린다 → (종료 코드, 지나간 단계, 화면 글)."""
    files = {
        "app.py": LOG + f"\nlog('앱')\n{app}",
        RULE: LOG + f"\ndef test_rule():\n    log('규칙')\n    assert {rule_ok}\n",
        "tools/ops/build_frontend.py": LOG + "\nlog('빌드')\n",
        "tools/harness/smoke_select.py": PICKER % (
            ("# docs-only 문서만\n" if docs_only else "") + rules, "\n".join(["# --maxfail=1 오래 돈다"] * stop_at_first + picked)),
        **{p: PAGE % page_ok for p in picked if p != RULE},
    }
    if dev:
        files["pyproject.toml"] = f'[dependency-groups]\ndev = [\n    "{dev}",  # 주석\n]\n'
    for rel, text in files.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(text, encoding="utf-8")
    for rel in (SCRIPT, "tools/harness/pytest_from_list.py", "ruff.toml"):
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / rel, repo / rel)
    temp, passed = repo / "temp", repo / "steps"
    temp.mkdir()
    passed.mkdir()
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PYTEST_", "FOMS_"))}
    env |= {"STEPS": str(passed), "FOMS_SMOKE_WORKERS": "2", "TEMP": str(temp), "TMP": str(temp)}
    ran = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(repo / SCRIPT),
                          *(["-Stage", stage] if stage else [])],
                         cwd=repo, env=env, capture_output=True, encoding="utf-8", errors="replace", timeout=300)
    return ran.returncode, [f.read_text(encoding="utf-8") for f in sorted(passed.iterdir())], ran.stdout + ran.stderr


def test_a_broken_rule_stops_the_push_before_anything_else(tmp_path):
    code, steps, out = smoke(tmp_path, [RULE, "tests/test_page.py"], rule_ok=False)
    assert (code, steps) == (1, ["규칙"]), out
    assert "PRE-PUSH SMOKE FAILED" in out and "규칙 검사 먼저" in out


def test_an_app_that_does_not_start_stops_before_the_tests(tmp_path):
    code, steps, out = smoke(tmp_path, ["tests/test_page.py"], app="raise SystemExit(3)\n")
    assert (code, steps) == (1, ["규칙", "앱", "빌드"]), out


def test_a_small_pick_runs_in_one_process_without_the_rule_tests(tmp_path):
    code, steps, out = smoke(tmp_path, [RULE, "tests/test_page.py"])
    assert (code, steps) == (0, ["규칙", "앱", "빌드", "고르기", "시험 혼자 푸시=1"]), out
    assert not list((tmp_path / "temp").glob("foms_smoke_tests_*"))  # 넘긴 목록 파일을 남기지 않는다


def test_a_failing_test_fails_the_push(tmp_path):
    code, steps, out = smoke(tmp_path, ["tests/test_page.py"], page_ok=False)
    assert (code, steps) == (1, ["규칙", "앱", "빌드", "고르기", "시험 혼자 푸시=1"]), out
    assert "PRE-PUSH SMOKE FAILED" in out and "PASSED" not in out


def test_a_bigger_pick_is_split_between_workers(tmp_path):
    code, steps, out = smoke(tmp_path, [f"tests/test_page{i}.py" for i in range(9)])
    assert code == 0 and steps[:4] == ["규칙", "앱", "빌드", "고르기"], out
    assert len(steps) == 13 and set(steps[4:]) <= {"시험 gw0 푸시=1", "시험 gw1 푸시=1"}, steps


def test_only_rule_tests_left_means_nothing_more_to_run(tmp_path):
    code, steps, out = smoke(tmp_path, [RULE])
    assert (code, steps) == (0, ["규칙", "앱", "빌드", "고르기"]), out
    assert "더 돌릴 시험이 없다" in out


def test_a_documents_only_push_skips_the_app_and_ruff(tmp_path):
    """문서만 바뀌었으면 앱을 켜지 않고 ruff 도 돌지 않는다 — 앱이 깨져 있어도, ruff 판이 달라도 여기서는 모른다."""
    code, steps, out = smoke(tmp_path, ["tests/test_page.py"], app="raise SystemExit(3)\n", docs_only=True, dev="ruff==0.0.1")
    assert (code, steps) == (0, ["규칙", "빌드", "고르기", "시험 혼자 푸시=1"]), out
    assert "앱 켜 보기와 ruff 는 건너뛴다" in out and "All checks passed" not in out


@pytest.mark.parametrize("stage, passed", [("rules", ["규칙", "앱", "빌드"]), ("tests", ["고르기", "시험 혼자 푸시=1"])])
def test_a_push_runs_the_rules_and_the_picked_tests_apart(tmp_path, stage, passed):
    """deploy_push.py 는 규칙 검사를 먼저 돌고, 큰 시험 차례가 온 뒤에 고른 시험을 돈다."""
    code, steps, out = smoke(tmp_path, [RULE, "tests/test_page.py"], stage=stage)
    assert (code, steps) == (0, passed), out


def test_a_missing_rule_list_fails_the_rules_stage(tmp_path):
    """시험 단계는 규칙 시험이 앞에서 통과했다고 보고 뺀다. 목록을 못 얻은 채 넘어가면 아무도 안 돈다."""
    code, steps, out = smoke(tmp_path, [RULE], stage="rules", rules="")
    assert (code, steps) == (1, []), out
    assert "규칙 검사 목록을 얻지 못해 멈춥니다" in out


def test_a_broken_rule_fails_the_rules_stage(tmp_path):
    code, steps, out = smoke(tmp_path, ["tests/test_page.py"], rule_ok=False, stage="rules")
    assert (code, steps) == (1, ["규칙"]), out


@pytest.mark.parametrize("stop, ran", [(True, 1), (False, 2)])
def test_a_long_run_stops_at_the_first_failure(tmp_path, stop, ran):
    code, steps, out = smoke(tmp_path, ["tests/test_page.py", "tests/test_page2.py"], page_ok=False, stop_at_first=stop)
    assert code == 1 and len([s for s in steps if s.startswith("시험")]) == ran, out


def test_a_different_ruff_stops_the_push(tmp_path):
    code, steps, out = smoke(tmp_path, ["tests/test_page.py"], dev="ruff==0.0.1")
    assert (code, steps) == (1, ["규칙", "앱", "빌드"]), out
    assert "pyproject.toml(ruff==0.0.1" in out


def test_the_pinned_ruff_passes(tmp_path):
    dev = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["dependency-groups"]["dev"]
    pin = next(name for name in dev if name.startswith("ruff=="))
    code, _, out = smoke(tmp_path, ["tests/test_page.py"], dev=pin)
    assert code == 0, out
