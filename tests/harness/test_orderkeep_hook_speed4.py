"""훅을 더 빠르게 고친 것(12-18 넷째)이 예전과 같은 답을 내는지 지킨다. 시간은 재지 않는다.

- `tasks/` 감시 사진(`tasks_walk.snapshot`)은 예전 `os.walk` 판과 열쇠 · 값 · 순서가 모두 같다.
- 판정 지문은 저장소들을 한꺼번에 재되, 결과 · 고장 줄은 넘겨받은 차례 그대로다.
- index 자리는 git 을 띄우지 않고 `.git` 을 읽어 찾고(`git_dirs.index_file`), git 이 내는 답과 같다.
"""
from __future__ import annotations

import os
import subprocess
import sys
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
for extra in (ROOT / "tools" / "harness", ROOT / ".claude" / "hooks"):
    if str(extra) not in sys.path:
        sys.path.insert(0, str(extra))

import git_dirs  # noqa: E402
import order_ledger as ol  # noqa: E402
from orderkeep import edits_bash, tasks_walk, tree_print  # noqa: E402


# ---------------------------------------------------------------- tasks 사진

def _walk_snapshot(root: Path) -> dict[str, list[int]]:
    """12-18 전 `tasks_snapshot` 본문 그대로(`os.walk`)."""
    snap: dict[str, list[int]] = {}
    top = os.path.normcase(os.path.abspath(root))
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in ("bash_pre", "bash_post")]
        in_compare = os.path.basename(dirpath) == "compare"
        here = os.path.normcase(os.path.abspath(dirpath))
        prefix = "" if here == top else Path(os.path.relpath(dirpath, root)).as_posix() + "/"
        for name in filenames:
            if in_compare and name.lower().endswith(edits_bash.IMAGE_EXT):
                continue
            if not edits_bash.watched_rel(prefix + name):
                continue
            try:
                st = os.stat(os.path.join(dirpath, name))
            except OSError:
                continue
            snap[prefix + name] = [st.st_size, st.st_mtime_ns]
    return snap


def _put(root: Path, rel: str, text: str = "x") -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


@pytest.fixture()
def tasks(tmp_path, monkeypatch) -> Path:
    """감시할 파일 · 뺄 파일이 섞인 `tasks/`."""
    root = tmp_path / "tasks"
    monkeypatch.setenv("FOMS_ORDER_TASKS_ROOT", str(root))
    for card in ("w-1218-bbbb", "w-1217-aaaa", "w-1218-cccc"):
        _put(root, f"{card}/events.jsonl", "{}\n")
        _put(root, f"{card}/ORDER.md")
        _put(root, f"{card}/events.jsonl.lock")
        _put(root, f"_heads/{card}/events.jsonl.head")
        for run in ("20261218-1", "20261217-2"):
            _put(root, f"{card}/compare/{run}/report.json", "{}")
            _put(root, f"{card}/compare/{run}/report.md")
            _put(root, f"{card}/compare/{run}/shot.png")  # 보고서 폴더 안 사진은 예전에도 사진에 들었다
        _put(root, f"{card}/compare/top.png")  # `compare` 바로 아래 사진은 뺀다
        _put(root, f"{card}/compare/top.json")
    sid = "s-1"
    _put(root, f"_sessions/{sid}/edits.jsonl")
    _put(root, f"_sessions/{sid}/{edits_bash.tcsl.PENDING_NAME}", "[]")
    _put(root, f"_sessions/{sid}/bash_pre/t1.json")  # 앞 · 뒤 기록 폴더는 내려가지 않는다
    _put(root, f"_sessions/{sid}/bash_post/x.jsonl")
    _put(root, "_log/gate_log.jsonl")
    _put(root, "_log/hook_ms.log")
    _put(root, "compare/a.png")  # 맨 위 `compare` 폴더도 같은 규칙
    _put(root, "compare/a.json")
    return root


def test_snapshot_same_keys_values_and_order_as_os_walk(tasks):
    old, new = _walk_snapshot(tasks), edits_bash.tasks_snapshot()
    assert new == old and list(new) == list(old)
    assert "w-1218-bbbb/compare/20261218-1/shot.png" in new and "w-1218-bbbb/compare/top.png" not in new
    assert not any("/bash_pre/" in k or "/bash_post/" in k for k in new)
    assert "_heads/w-1217-aaaa/events.jsonl.head" in new and "w-1217-aaaa/ORDER.md" not in new


def test_snapshot_follows_changes_like_os_walk(tasks):
    """지우고 · 줄이고 · 파일 자리에 폴더를 둬도 예전 사진과 같고, `_findings` 도 같은 것을 찾는다."""
    before_old, before_new = _walk_snapshot(tasks), edits_bash.tasks_snapshot()
    (tasks / "w-1217-aaaa" / "events.jsonl").unlink()
    (tasks / "w-1218-cccc" / "events.jsonl").write_text("", encoding="utf-8")
    report = tasks / "w-1218-bbbb" / "compare" / "20261218-1" / "report.json"
    report.unlink()
    report.mkdir()  # 같은 이름의 폴더 — 파일로 보지 않는다
    (report / "inner.jsonl").write_text("{}", encoding="utf-8")
    old, new = _walk_snapshot(tasks), edits_bash.tasks_snapshot()
    assert new == old and list(new) == list(old)
    found = edits_bash._findings(before_new, new)
    assert found and found == edits_bash._findings(before_old, old)


def test_snapshot_does_not_descend_into_linked_folder(tasks, tmp_path):
    outside = tmp_path / "outside"
    _put(outside, "x.jsonl")
    try:
        os.symlink(outside, tasks / "w-1218-link", target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("이 컴퓨터에서는 폴더 링크를 만들 수 없다")
    old, new = _walk_snapshot(tasks), edits_bash.tasks_snapshot()
    assert new == old and list(new) == list(old)
    assert not any(k.startswith("w-1218-link/") for k in new)


def test_snapshot_missing_root_is_empty(tmp_path, monkeypatch):
    monkeypatch.setenv("FOMS_ORDER_TASKS_ROOT", str(tmp_path / "none"))
    assert edits_bash.tasks_snapshot() == {} == _walk_snapshot(tmp_path / "none")


def test_tasks_walk_skips_same_folders():
    assert tasks_walk.SKIP_DIRS == ("bash_pre", "bash_post")


# ---------------------------------------------------------------- 판정 지문을 한꺼번에

def test_measure_runs_repos_together_and_keeps_order(tmp_path, monkeypatch):
    """저장소 셋이 동시에 돌아야만 넘는 문(Barrier)을 두고, 결과 · 고장 줄은 넘겨받은 차례인지 본다."""
    monkeypatch.delenv(tree_print.SWITCH_ENV, raising=False)
    roots = []
    for name in ("c", "a", "b"):
        (tmp_path / name).mkdir()
        roots.append(str(tmp_path / name))
    together = threading.Barrier(len(roots), timeout=10)

    def fake(root, deadline=None):
        together.wait()  # 하나씩 재면 여기서 10초 뒤 BrokenBarrierError
        if root.endswith("a"):
            raise tree_print.TreePrintError("git add: 시간 넘김")
        return "tree-" + os.path.basename(root)

    monkeypatch.setattr(tree_print, "fingerprint", fake)
    out = tree_print.measure([*roots, str(tmp_path / "none")], "brief", "s-1")
    assert list(out.items()) == [(roots[0], "tree-c"), (roots[2], "tree-b")]
    errors = [r["err"] for r in ol.read(ol.tasks_root() / "_log" / "hook_errors.jsonl")]
    assert errors == [f"지문을 뜨지 못함({roots[1]}): git add: 시간 넘김"]


def test_measure_budget_spent_logs_every_repo(tmp_path, monkeypatch):
    monkeypatch.delenv(tree_print.SWITCH_ENV, raising=False)
    roots = [str(tmp_path)]
    called: list[str] = []
    monkeypatch.setattr(tree_print, "fingerprint", lambda root, deadline=None: called.append(root) or "t")
    import time
    assert tree_print.measure(roots, "brief", "s-1", time.monotonic() - 1) == {} and not called
    errors = [r["err"] for r in ol.read(ol.tasks_root() / "_log" / "hook_errors.jsonl")]
    assert len(errors) == 1 and "시간 상한" in errors[0]


# ---------------------------------------------------------------- index 자리

def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def test_index_file_matches_git(tmp_path, monkeypatch):
    for name in ("GIT_DIR", "GIT_COMMON_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
        monkeypatch.delenv(name, raising=False)
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "a")
    wt = tmp_path / "wt"
    _git(repo, "worktree", "add", "-q", "-b", "wt", str(wt))
    for top in (repo, wt):
        want = (top / _git(top, "rev-parse", "--git-path", "index")).resolve()
        assert git_dirs.index_file(top).resolve() == want
    assert git_dirs.index_file(wt).parent.name == "wt"  # worktree 는 자기 index
    monkeypatch.setenv("GIT_INDEX_FILE", str(tmp_path / "other.idx"))
    assert git_dirs.index_file(repo) is None  # 그때는 git 에 묻는다
    monkeypatch.delenv("GIT_INDEX_FILE")
    assert git_dirs.index_file(tmp_path) is None  # git 폴더가 아니면 None


def test_fingerprint_same_with_and_without_git_lookup(tmp_path, monkeypatch):
    """`.git` 을 읽어 찾은 index 로 뜬 지문과 git 에 물어 찾은 index 로 뜬 지문이 같다(고친 파일 · 새 파일 포함)."""
    for name in ("GIT_DIR", "GIT_COMMON_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
        monkeypatch.delenv(name, raising=False)
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    (repo / "a.txt").write_text("1\n", encoding="utf-8")
    _git(repo, "add", "a.txt")
    _git(repo, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "a")
    (repo / "a.txt").write_text("2\n", encoding="utf-8")
    (repo / "b.txt").write_text("new\n", encoding="utf-8")
    fast = tree_print.fingerprint(str(repo))
    monkeypatch.setattr(git_dirs, "index_file", lambda wt: None)
    assert tree_print.fingerprint(str(repo)) == fast
    assert _git(repo, "diff", "--cached", "--name-only") == ""  # 진짜 index 는 그대로
