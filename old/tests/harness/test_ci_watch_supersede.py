"""취소된 perf-gate 를 뒤 커밋의 perf-gate 로 갈아타는 규칙 + deploy 가지 CI 묶음 계약.

gh · git 은 실호출하지 않는다(run_gh · list_runs · is_ancestor 를 monkeypatch).
"""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
_SINK = lambda *_a, **_k: None  # noqa: E731
OLD = "aaaaaaaa11111111"
NEW = "bbbbbbbb22222222"


@pytest.fixture()
def mod():
    spec = importlib.util.spec_from_file_location("ci_watch_supersede", REPO_ROOT / "tools/harness/ci_watch.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _run(sha, workflow, status="completed", conclusion="success", rid=1, created="2026-12-09T01:00:00Z",
         event="push"):
    return {"headSha": sha, "workflowName": workflow, "status": status,
            "conclusion": conclusion, "databaseId": rid, "createdAt": created, "event": event}


def _setup(mod, monkeypatch, pool):
    monkeypatch.setattr(mod, "list_branch_runs", lambda _b: pool)
    monkeypatch.setattr(mod, "is_ancestor", lambda older, newer: newer.startswith("bbbbbbbb"))


def _cancelled(workflow="perf-gate"):
    return [_run(OLD, workflow, conclusion="cancelled", rid=7)]


def test_cancelled_perf_gate_adopts_later_success(mod, monkeypatch) -> None:
    _setup(mod, monkeypatch, [_run(NEW, "perf-gate", rid=9)])
    notes: list[str] = []
    out = mod.adopt_later_perf_gate(_cancelled(), "deploy", OLD[:8], notes.append)
    assert [r["databaseId"] for r in out] == [9]
    assert any("뒤 커밋 bbbbbbb 의 perf-gate 로 대신 봄" in n for n in notes)
    assert mod.failures(out) == []


def test_cancelled_perf_gate_waits_for_later_running(mod, monkeypatch) -> None:
    _setup(mod, monkeypatch, [_run(NEW, "perf-gate", status="in_progress", conclusion=None, rid=9)])
    out = mod.adopt_later_perf_gate(_cancelled(), "deploy", OLD[:8], _SINK)
    assert out[0]["databaseId"] == 9 and not mod.all_completed(out)


def test_cancelled_perf_gate_without_later_run_stays_failure(mod, monkeypatch) -> None:
    _setup(mod, monkeypatch, [_run(NEW, "FOMS CI", rid=9)])  # 뒤 커밋에 perf-gate 없음
    out = mod.adopt_later_perf_gate(_cancelled(), "deploy", OLD[:8], _SINK)
    assert out[0]["databaseId"] == 7 and mod.failures(out)


def test_later_failed_perf_gate_is_not_adopted(mod, monkeypatch) -> None:
    _setup(mod, monkeypatch, [_run(NEW, "perf-gate", conclusion="failure", rid=9)])
    out = mod.adopt_later_perf_gate(_cancelled(), "deploy", OLD[:8], _SINK)
    assert out[0]["databaseId"] == 7


def test_non_ancestor_perf_gate_is_not_adopted(mod, monkeypatch) -> None:
    monkeypatch.setattr(mod, "list_branch_runs", lambda _b: [_run(NEW, "perf-gate", rid=9)])
    monkeypatch.setattr(mod, "is_ancestor", lambda *_a: False)
    out = mod.adopt_later_perf_gate(_cancelled(), "deploy", OLD[:8], _SINK)
    assert out[0]["databaseId"] == 7


def test_manual_dispatch_perf_gate_is_not_adopted(mod, monkeypatch) -> None:
    """손으로 돌린(workflow_dispatch) seed 모드 perf-gate 가 success 여도 갈아타지 않는다."""
    _setup(mod, monkeypatch, [_run(NEW, "perf-gate", rid=9, event="workflow_dispatch")])
    out = mod.adopt_later_perf_gate(_cancelled(), "deploy", OLD[:8], _SINK)
    assert out[0]["databaseId"] == 7 and mod.failures(out)


def test_other_workflow_cancel_is_still_failure(mod, monkeypatch) -> None:
    _setup(mod, monkeypatch, [_run(NEW, "FOMS CI", rid=9), _run(NEW, "perf-gate", rid=10)])
    out = mod.adopt_later_perf_gate(_cancelled("FOMS CI"), "deploy", OLD[:8], _SINK)
    assert out[0]["databaseId"] == 7 and mod.failures(out)


def test_watch_quick_goes_green_through_adoption(mod, monkeypatch) -> None:
    _setup(mod, monkeypatch, [_run(NEW, "perf-gate", rid=9)])
    monkeypatch.setattr(mod, "list_runs", lambda _b, _s: _cancelled())
    assert mod.watch_quick(OLD, "deploy", "http://x", printer=_SINK, state_path="unused") == 0


def test_watch_once_waits_then_green(mod, monkeypatch) -> None:
    _setup(mod, monkeypatch, [_run(NEW, "perf-gate", rid=9)])
    monkeypatch.setattr(mod, "list_runs", lambda _b, _s: _cancelled())
    assert mod.watch_once(OLD, "deploy", "http://x", set(), sleep_fn=_SINK, printer=_SINK) == 0


@pytest.mark.parametrize("name", ["ci", "harness-ci", "postgres-lane"])
def test_deploy_push_ci_is_not_cancelled_by_next_push(name) -> None:
    """deploy 가지 push 는 sha 가 묶음에 들어가 서로 취소하지 않고, 그 밖은 ref 만으로 묶인다."""
    # harness CI 에는 PyYAML 이 없다 — 맨 윗단 concurrency 덩어리를 글자로 읽는다.
    src = (REPO_ROOT / ".github/workflows" / f"{name}.yml").read_text(encoding="utf-8")
    lines = src.splitlines()
    start = lines.index("concurrency:")
    body = []
    for line in lines[start + 1:]:
        if line and not line.startswith((" ", "#")):
            break
        body.append(line)
    block = chr(10).join(body)
    group = re.search(r"^\s+group:\s*(.+)$", block, re.M).group(1)
    cancel = re.search(r"^\s+cancel-in-progress:\s*(\S+)", block, re.M).group(1)
    assert "github.ref }}" in group
    assert "github.ref == 'refs/heads/deploy' && github.sha" in group
    assert cancel == "true"  # PR · 다른 가지는 새 것이 옛 것을 취소
