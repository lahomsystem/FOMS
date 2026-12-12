"""커밋을 장부로 옮기기(order_commits.sync_commits) 시험 — 설계서 [A3] · U2d.

모두 임시 폴더의 작은 git 저장소에서 돈다.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "harness"))

import order_commits as oc  # noqa: E402
import order_ledger as ol  # noqa: E402
import session_commit_ledger as scl  # noqa: E402


def git(root: Path, *args: str) -> str:
    r = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=root,
                       capture_output=True, text=True, encoding="utf-8", check=True)
    return r.stdout.strip()


def commit(root: Path, files: dict[str, str], msg: str = "m") -> str:
    for rel, body in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body, encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", msg)
    return git(root, "rev-parse", "HEAD")


@pytest.fixture()
def repo(tmp_path, monkeypatch):
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "-q")
    # 커밋 원장 파일(docs/harness/runtime)이 시험 커밋에 섞이지 않게 한다.
    (root / ".git" / "info" / "exclude").write_text("docs/harness/runtime/\n", encoding="utf-8")
    commit(root, {"old.txt": "a"}, "첫")
    monkeypatch.setenv("FOMS_ORDER_TASKS_ROOT", str(tmp_path / "tasks"))
    return root


def rows(session: str) -> list[dict]:
    p = oc.edits_path(session)
    return ol.read(p) if p.is_file() else []


def test_own_commit_moved_and_other_window_not(repo):
    mine = commit(repo, {"static/a.css": "x"})
    other = commit(repo, {"static/b.css": "y"})
    scl.append_commit(str(repo), "S1", mine)
    scl.append_commit(str(repo), "S2", other)
    out = oc.sync_commits(repo, "S1")
    assert [r["path"] for r in out] == ["static/a.css"]
    assert out[0]["k"] == "shell-commit" and out[0]["commit"] == mine
    assert out[0]["root"] == str(repo)
    assert rows("S2") == []


def test_new_file_not_existed_modified_existed(repo):
    sha = commit(repo, {"templates/new.html": "n", "old.txt": "b"})
    scl.append_commit(str(repo), "S1", sha)
    got = {r["path"]: r for r in oc.sync_commits(repo, "S1")}
    assert got["templates/new.html"]["existed"] is False
    assert got["old.txt"]["existed"] is True
    assert got["old.txt"]["sha"] and got["old.txt"]["sha"] != got["templates/new.html"]["sha"]


def test_twice_does_not_duplicate(repo):
    scl.append_commit(str(repo), "S1", commit(repo, {"a.txt": "1"}))
    assert len(oc.sync_commits(repo, "S1")) == 1
    assert oc.sync_commits(repo, "S1") == []
    later = commit(repo, {"b.txt": "2"})
    scl.append_commit(str(repo), "S1", later)
    assert [r["commit"] for r in oc.sync_commits(repo, "S1")] == [later]
    assert len(rows("S1")) == 2


def test_short_sha_in_ledger_stores_full_sha(repo):
    sha = commit(repo, {"a.txt": "1"})
    scl.append_commit(str(repo), "S1", sha[:8])
    assert oc.sync_commits(repo, "S1")[0]["commit"] == sha
    assert oc.sync_commits(repo, "S1") == []


def test_imported_commit_not_moved(repo):
    sha = commit(repo, {"a.txt": "1"})
    scl.append_imported(str(repo), "S1", sha)
    assert oc.sync_commits(repo, "S1") == []
    assert rows("S1") == []


def test_one_git_show_per_commit(repo, monkeypatch):
    for i in range(3):
        scl.append_commit(str(repo), "S1", commit(repo, {f"f{i}.txt": "x", f"g{i}.txt": "y"}))
    calls: list[str] = []
    real = oc.git_show

    def spy(root, sha):
        calls.append(sha)
        return real(root, sha)

    monkeypatch.setattr(oc, "git_show", spy)
    assert len(oc.sync_commits(repo, "S1")) == 6
    assert len(calls) == 3
    oc.sync_commits(repo, "S1")
    assert len(calls) == 3


def test_git_failure_retried_next_time(repo, monkeypatch):
    sha = commit(repo, {"a.txt": "1"})
    scl.append_commit(str(repo), "S1", sha)
    monkeypatch.setattr(oc, "git_show", lambda root, s: None)
    assert oc.sync_commits(repo, "S1") == []
    monkeypatch.undo()
    monkeypatch.setenv("FOMS_ORDER_TASKS_ROOT", str(repo.parent / "tasks"))
    assert len(oc.sync_commits(repo, "S1")) == 1


def test_no_session_or_no_commits_does_nothing(repo):
    assert oc.sync_commits(repo, None) == []
    assert oc.sync_commits(repo, "S9") == []


def test_deleted_and_renamed_and_korean_path(repo):
    commit(repo, {"keep.txt": "same body here\nline2\nline3\n"})
    git(repo, "mv", "keep.txt", "새이름.txt")
    git(repo, "rm", "-q", "old.txt")
    git(repo, "commit", "-q", "-m", "r")
    sha = git(repo, "rev-parse", "HEAD")
    scl.append_commit(str(repo), "S1", sha)
    got = {r["path"]: r for r in oc.sync_commits(repo, "S1")}
    assert got["old.txt"]["existed"] is True and got["old.txt"]["sha"] is None
    assert got["새이름.txt"]["existed"] is True


def test_digest_is_of_commit_content_not_working_tree(repo):
    import hashlib

    sha = commit(repo, {"templates/a.html": "첫 내용"})
    (repo / "templates" / "a.html").write_text("나중에 바뀜", encoding="utf-8")
    scl.append_commit(str(repo), "S1", sha)
    row = oc.sync_commits(repo, "S1")[0]
    assert row["sha"] == hashlib.sha256("첫 내용".encode("utf-8")).hexdigest()


def test_other_worktree_commit_root_is_the_committing_repo(repo, tmp_path):
    wt = tmp_path / "wt"
    git(repo, "worktree", "add", "-q", "-b", "side", str(wt))
    sha = commit(wt, {"static/w.css": "w"})
    scl.append_commit(str(wt), "S1", sha)
    out = oc.sync_commits(wt, "S1")
    assert [r["root"] for r in out] == [str(wt)]
    assert [r["path"] for r in out] == ["static/w.css"]


def test_main_checkout_ledger_is_read_too_and_commit_moved_once(repo, tmp_path):
    wt = tmp_path / "wt2"
    git(repo, "worktree", "add", "-q", "-b", "side2", str(wt))
    only_main = commit(repo, {"static/m.css": "m"})
    both = commit(wt, {"static/b.css": "b"})
    scl.append_commit(str(repo), "S1", only_main)
    scl.append_commit(str(repo), "S1", both)
    scl.append_commit(str(wt), "S1", both)
    out = oc.sync_commits(wt, "S1")
    assert sorted(r["path"] for r in out) == ["static/b.css", "static/m.css"]
    assert oc.sync_commits(wt, "S1") == []


# ---------------------------------------------------------------- 창이 훅에 잡히기 전 커밋(2026-12-12)

def _commit_at(root: Path, files: dict[str, str], when: str) -> str:
    """커밋 시각을 `when`(ISO) 으로 박은 커밋."""
    for rel, body in files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(body, encoding="utf-8")
    git(root, "add", "-A")
    env = {**__import__("os").environ, "GIT_COMMITTER_DATE": when, "GIT_AUTHOR_DATE": when}
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "m"],
                   cwd=root, check=True, env=env, capture_output=True)
    return git(root, "rev-parse", "HEAD")


def _start_session(session: str) -> None:
    ol.append(oc.owner_path(session), "prompt", "test", prompt_id="p1", text="시작")


def test_commit_before_session_start_is_skipped_once(repo, monkeypatch):
    old = _commit_at(repo, {"static/old.css": "o"}, "2020-01-01T00:00:00+09:00")
    scl.append_commit(str(repo), "S1", old)
    _start_session("S1")
    new = commit(repo, {"static/new.css": "n"})
    scl.append_commit(str(repo), "S1", new)
    out = oc.sync_commits(repo, "S1")
    assert [r["commit"] for r in out] == [new]
    skips = [r for r in rows("S1") if r["k"] == "commit-skip"]
    assert [r["commit"] for r in skips] == [old] and skips[0]["why"] == "before-session"
    # 다음 번에는 건너뛴 커밋을 다시 따지지 않는다(git show 0번).
    calls: list[str] = []
    real = oc.git_show
    monkeypatch.setattr(oc, "git_show", lambda root, s: calls.append(s) or real(root, s))
    assert oc.sync_commits(repo, "S1") == []
    assert calls == []


def test_without_owner_ledger_old_commits_are_skipped(repo):
    """사장님 글 장부가 아직 없어도 옛 커밋은 건너뛴다(12-12 실제 사고: 장부보다 커밋 옮기기가 먼저 돎)."""
    old = _commit_at(repo, {"static/old.css": "o"}, "2020-01-01T00:00:00+09:00")
    scl.append_commit(str(repo), "S1", old)
    assert oc.sync_commits(repo, "S1") == []
    # 건너뛴 줄이 첫 줄이 되어, 그 뒤 새 커밋은 옮긴다.
    new = _commit_at(repo, {"static/new.css": "n"}, "2099-01-01T00:00:00+09:00")
    scl.append_commit(str(repo), "S1", new)
    assert [r["commit"] for r in oc.sync_commits(repo, "S1")] == [new]


def test_start_is_earliest_of_session_ledgers(repo):
    """고친 파일 장부가 사장님 글 장부보다 먼저면 그 첫 줄이 잡힌 시각이다."""
    import order_ledger as ol  # noqa: PLC0415
    ol.append(oc.edits_path("S1"), "commit-skip", "test", commit="abc", why="before-session")
    rows = ol.read(oc.edits_path("S1"))
    rows[0]["t"] = "2026-12-12T11:01:04+09:00"
    monkey = {oc.edits_path("S1"): rows,
              oc.owner_path("S1"): [{"t": "2026-12-12T11:02:08+09:00", "k": "prompt"}]}
    real = ol.read
    ol.read = lambda path: monkey.get(path) or real(path)
    oc.owner_path("S1").write_text("x", encoding="utf-8")
    try:
        assert oc.session_start("S1") == "2026-12-12T11:01:04+09:00"
    finally:
        ol.read = real


def test_skipped_commit_rows_are_not_counted_edits(repo):
    import task_card_state_load as tl  # noqa: PLC0415
    assert tl.rel_path({"k": "commit-skip", "commit": "abc", "why": "before-session"}) is None


def test_git_show_returns_commit_time(repo):
    sha = _commit_at(repo, {"a.txt": "z"}, "2021-05-06T07:08:09+09:00")
    full, files, when = oc.git_show(repo, sha)
    assert full == sha and ("M", "a.txt") not in files and when.startswith("2021-05-06T07:08:09")
