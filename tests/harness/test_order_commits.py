"""커밋을 장부로 옮기기(order_commits.sync_commits) 시험 — 설계서 [A3] · U2d.

모두 임시 폴더의 작은 git 저장소에서 돈다.
"""

from __future__ import annotations

import subprocess
import sys
from datetime import datetime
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


def test_main_ledger_only_still_gives_the_worktree_as_root(repo, tmp_path):
    """메인 원장만 있어도 `made_in` 이 있으면 줄의 뿌리는 커밋한 작업 폴더다(설계서 3-1)."""
    wt = tmp_path / "wt3"
    git(repo, "worktree", "add", "-q", "-b", "side3", str(wt))
    sha = commit(wt, {"static/w3.css": "w3"})
    scl.append_commit(str(repo), "S1", sha, made_in=str(wt))
    assert scl.made_in(str(repo), "S1") == {sha: str(wt)}
    out = oc.sync_commits(repo, "S1")
    assert [r["root"] for r in out] == [str(wt)]
    assert oc.sync_commits(repo, "S1") == []  # 뿌리가 바뀌어도 두 번 적히지 않는다


def test_made_in_main_or_missing_folder_falls_back_to_ledger_root(repo, tmp_path):
    """메인에서 커밋한 줄은 뿌리가 메인 그대로, `made_in` 폴더가 사라졌으면 원장 폴더다."""
    mine = commit(repo, {"static/m4.css": "m4"})
    scl.append_commit(str(repo), "S1", mine, made_in=str(repo))
    assert scl.made_in(str(repo), "S1") == {}  # 같은 폴더면 적지 않는다
    gone = commit(repo, {"static/g4.css": "g4"})
    scl.append_commit(str(repo), "S1", gone, made_in=str(tmp_path / "사라진폴더"))
    out = oc.sync_commits(repo, "S1")
    assert {r["root"] for r in out} == {str(repo)}


def test_old_ledger_without_made_in_behaves_as_before(repo):
    sha = commit(repo, {"static/o5.css": "o5"})
    scl.append_commit(str(repo), "S1", sha)
    assert scl.made_in(str(repo), "S1") == {}
    assert [r["root"] for r in oc.sync_commits(repo, "S1")] == [str(repo)]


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
        # 훅 잣대(커밋 옮기기)는 첫 줄이 커밋 옮기기 줄이어도 그 줄 시각 그대로다(6차 앞과 같다).
        assert oc.session_start("S1") == "2026-12-12T11:01:04+09:00"
        # 기간 보고만, 장부가 없던 창을 커밋 옮기기가 처음 잡으며 쓴 잣대(그 줄 − 5분)를 쓴다.
        assert oc.report_start("S1") == datetime.fromisoformat("2026-12-12T10:56:04+09:00")
        rows[0]["k"] = "edit"  # 고친 파일 줄이면 둘 다 그 첫 줄 시각 그대로
        assert oc.session_start("S1") == "2026-12-12T11:01:04+09:00"
        assert oc.report_start("S1") == datetime.fromisoformat("2026-12-12T11:01:04+09:00")
    finally:
        ol.read = real


def test_hook_start_keeps_pre_round6_rule(repo, monkeypatch):
    """훅 잣대는 6차 앞 그대로 — 둘째 부름은 첫 줄 시각(커밋 옮기기 줄이라도), 장부가 없으면 지금 − 5분."""
    import order_ledger as ol  # noqa: PLC0415
    fixed = datetime.fromisoformat("2026-12-14T09:00:00+09:00")

    class _Now(datetime):
        @classmethod
        def now(cls, tz=None):
            return fixed

    monkeypatch.setattr(oc, "datetime", _Now)
    # 장부가 없으면 지금 − 5분. 시각대는 돌리는 기계 것으로 바뀌므로(CI 는 UTC) 같은 순간인지로 본다.
    assert datetime.fromisoformat(oc.session_start("S9")) == datetime.fromisoformat("2026-12-14T08:55:00+09:00")
    ol.append(oc.edits_path("S9"), "shell-commit", "test", path="a.py", commit="abc")
    first = ol.read(oc.edits_path("S9"))[0]["t"]
    assert oc.session_start("S9") == first  # '첫 줄 − 5분'으로 느슨해지지 않는다
    real = ol.read
    try:
        ol.read = lambda path: [{"t": "깨진 시각", "k": "shell-commit"}] if path == oc.edits_path("S9") else real(path)
        # 시각을 못 읽는 첫 줄은 없는 셈
        assert datetime.fromisoformat(oc.session_start("S9")) == datetime.fromisoformat("2026-12-14T08:55:00+09:00")
    finally:
        ol.read = real


def test_skipped_commit_rows_are_not_counted_edits(repo):
    import task_card_state_load as tl  # noqa: PLC0415
    assert tl.rel_path({"k": "commit-skip", "commit": "abc", "why": "before-session"}) is None


def test_git_show_returns_commit_time(repo):
    sha = _commit_at(repo, {"a.txt": "z"}, "2021-05-06T07:08:09+09:00")
    full, files, when, _blobs = oc.git_show(repo, sha)
    assert full == sha and ("M", "a.txt") not in files and when.startswith("2021-05-06T07:08:09")


# ---------------------------------------------------------------- git 을 커밋당 한 번 · 장부를 한 번에 적기(12-13 검토)

def _old_rows(root: Path, session: str, shas: list[str], start: str) -> list[dict]:
    """고치기 전 방식(커밋마다 `--name-status`, 파일마다 `git show <커밋>:<경로>`)으로 낼 줄 — 비교 기준."""
    import hashlib

    out: list[dict] = []
    for sha in shas:
        r = subprocess.run(["git", "-c", "core.quotepath=false", "show", "--name-status", "--format=%H%x09%cI", sha],
                           cwd=root, capture_output=True, text=True, encoding="utf-8", check=True)
        lines = [x for x in r.stdout.splitlines() if x.strip()]
        full, when = lines[0].split("\t")[0], lines[0].split("\t")[1]
        if oc._before(when, start):
            out.append({"k": "commit-skip", "by": oc.BY, "commit": full, "why": "before-session"})
            continue
        for line in lines[1:]:
            parts = line.split("\t")
            status, rel = parts[0][:1], parts[-1]
            digest = None
            if status != "D":
                got = subprocess.run(["git", "-c", "core.quotepath=false", "show", f"{full}:{rel}"],
                                     cwd=root, capture_output=True)
                digest = hashlib.sha256(got.stdout).hexdigest() if got.returncode == 0 else None
            out.append({"k": "shell-commit", "by": oc.BY, "path": rel, "root": str(root), "sha": digest,
                        "commit": full, "existed": status != "A", "tool_use_id": None})
    return out


def _merge_with_conflict(root: Path) -> str:
    """두 쪽에서 같은 줄을 고쳐 손으로 푼 병합 커밋(`--name-status` 가 `MM` 으로 보이는 꼴)."""
    base = git(root, "rev-parse", "--abbrev-ref", "HEAD")
    commit(root, {"m.txt": "바탕\n"})
    git(root, "checkout", "-q", "-b", "side")
    commit(root, {"m.txt": "옆\n", "side.txt": "s"})
    git(root, "checkout", "-q", base)
    commit(root, {"m.txt": "본\n"})
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "merge", "-q", "side"],
                   cwd=root, capture_output=True)
    (root / "m.txt").write_text("푼 내용\n", encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-q", "--no-edit")
    return git(root, "rev-parse", "HEAD")


def test_rows_same_as_old_way_in_same_order(repo):
    """새 방식이 옛 방식과 같은 줄을 같은 차례로 낸다 — 추가 · 고침 · 지움 · 이름 바꿈 · 한글 · 병합 · 건너뜀."""
    old = _commit_at(repo, {"static/old.css": "o"}, "2020-01-01T00:00:00+09:00")
    _start_session("S1")
    start = oc.session_start("S1")
    a = commit(repo, {"templates/새화면.html": "새", "old.txt": "고침", "z.txt": "z", "b/a.txt": "a"})
    commit(repo, {"keep.txt": "same body here\nline2\nline3\nline4\n"})
    (repo / "옮긴곳").mkdir()
    git(repo, "mv", "keep.txt", "옮긴곳/새이름.txt")
    git(repo, "rm", "-q", "z.txt")
    git(repo, "commit", "-q", "-m", "r")
    r = git(repo, "rev-parse", "HEAD")
    m = _merge_with_conflict(repo)
    shas = [old, a, r, m]
    for sha in shas:
        scl.append_commit(str(repo), "S1", sha)
    expect = _old_rows(repo, "S1", shas, start)
    assert any(x.get("path") == "m.txt" for x in expect)  # 병합 줄이 실제로 견줘진다
    oc.sync_commits(repo, "S1")
    got = [{k: v for k, v in x.items() if k not in ("n", "p", "t")} for x in rows("S1")]
    assert got == expect


def _count_git(monkeypatch) -> list[list[str]]:
    calls: list[list[str]] = []
    real = subprocess.run

    def spy(cmd, *a, **kw):
        if cmd and cmd[0] == "git":
            calls.append(list(cmd))
        return real(cmd, *a, **kw)

    monkeypatch.setattr(oc.subprocess, "run", spy)
    return calls


@pytest.mark.parametrize("changed", [True, False])
def test_git_called_once_per_commit_not_per_file(repo, monkeypatch, changed):
    """커밋마다 `git show` 하나, 지문은 저장소마다 `cat-file` 하나(파일 수와 상관없다). 커밋 뒤 작업 폴더 파일이
    그대로면 지문을 그 파일로 재어 `cat-file` 도 띄우지 않는다(`oc.tree_digest`, 12-17)."""
    for i in range(3):
        scl.append_commit(str(repo), "S1", commit(repo, {f"d{i}/f{j}.txt": f"{i}-{j}" for j in range(10)}))
    if changed:  # 커밋 뒤 작업 폴더를 또 고침 — 파일로는 증명이 안 되니 git 에 묻는다
        for i in range(3):
            for j in range(10):
                (repo / f"d{i}" / f"f{j}.txt").write_text("뒤에 고침", encoding="utf-8")
    calls = _count_git(monkeypatch)
    assert len(oc.sync_commits(repo, "S1")) == 30
    shows = [c for c in calls if "show" in c]
    batches = [c for c in calls if "cat-file" in c]
    others = [c for c in calls if c not in shows and c not in batches]
    assert len(shows) == 3 and len(batches) == (1 if changed else 0)
    assert all("worktree" in c for c in others)  # 원장 자리 찾기(파일 수와 상관없음) 말고는 git 을 안 부른다


def test_ledger_checked_once_for_read_and_once_for_write(repo, monkeypatch):
    _start_session("S1")
    scl.append_commit(str(repo), "S1", commit(repo, {"first.txt": "0"}))
    assert len(oc.sync_commits(repo, "S1")) == 1  # 고친 파일 장부가 이미 있는 꼴로 잰다
    scl.append_commit(str(repo), "S1", commit(repo, {f"f{j}.txt": str(j) for j in range(25)}))
    seen: list[str] = []
    real = ol._raw_lines
    monkeypatch.setattr(ol, "_raw_lines", lambda path: seen.append(Path(path).name) or real(path))
    assert len(oc.sync_commits(repo, "S1")) == 25
    assert seen.count("edits.jsonl") == 2


def test_budget_stops_and_next_call_continues(repo, monkeypatch):
    _start_session("S1")
    shas = [commit(repo, {f"c{i}.txt": str(i)}) for i in range(4)]
    for sha in shas:
        scl.append_commit(str(repo), "S1", sha)
    clock = [0.0]
    real = oc.git_show

    def slow_show(root, sha):
        clock[0] += 1.0  # 커밋 하나 읽는 데 1초 걸린다고 친다
        return real(root, sha)

    monkeypatch.setattr(oc, "git_show", slow_show)
    monkeypatch.setattr(oc.time, "monotonic", lambda: clock[0])
    first = oc.sync_commits(repo, "S1", budget_sec=oc.HOOK_BUDGET_SEC)
    assert [r["commit"] for r in first] == shas[:2]
    second = oc.sync_commits(repo, "S1", budget_sec=oc.HOOK_BUDGET_SEC)
    assert [r["commit"] for r in second] == shas[2:]
    assert oc.sync_commits(repo, "S1", budget_sec=oc.HOOK_BUDGET_SEC) == []
    assert [r["commit"] for r in rows("S1") if r["k"] == "shell-commit"] == shas  # 겹치지 않고 차례대로


def test_budget_zero_still_moves_one_commit(repo):
    _start_session("S1")
    shas = [commit(repo, {f"c{i}.txt": str(i)}) for i in range(2)]
    for sha in shas:
        scl.append_commit(str(repo), "S1", sha)
    assert [r["commit"] for r in oc.sync_commits(repo, "S1", budget_sec=0)] == shas[:1]
    assert [r["commit"] for r in oc.sync_commits(repo, "S1", budget_sec=0)] == shas[1:]


def test_no_budget_moves_everything(repo, monkeypatch):
    _start_session("S1")
    shas = [commit(repo, {f"c{i}.txt": str(i)}) for i in range(3)]
    for sha in shas:
        scl.append_commit(str(repo), "S1", sha)
    clock = [0.0]
    real = oc.git_show
    monkeypatch.setattr(oc, "git_show", lambda root, s: clock.__setitem__(0, clock[0] + 9) or real(root, s))
    monkeypatch.setattr(oc.time, "monotonic", lambda: clock[0])
    assert [r["commit"] for r in oc.sync_commits(repo, "S1")] == shas


def test_commit_moved_by_other_hook_meanwhile_is_not_written_twice(repo, monkeypatch):
    """읽은 뒤 덧붙이기 전에 다른 훅이 같은 커밋을 옮겼으면, 잠금 안에서 다시 보고 그 커밋은 빼고 적는다."""
    sha = commit(repo, {"a.txt": "1", "b.txt": "2"})
    scl.append_commit(str(repo), "S1", sha)
    real = oc.git_show

    def racing(root, s):
        shown = real(root, s)
        ol.append(oc.edits_path("S1"), "shell-commit", "other", path="a.txt", root=str(root), sha=None,
                  commit=shown[0], existed=True, tool_use_id=None)
        return shown

    monkeypatch.setattr(oc, "git_show", racing)
    assert oc.sync_commits(repo, "S1") == []
    assert [r["by"] for r in rows("S1")] == ["other"]
