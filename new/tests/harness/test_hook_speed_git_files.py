"""훅 빠르게(2026-12-17) — git 을 띄우지 않고 읽는 길이 git 과 같은 답을 내는지 본다.

- `git_dirs`: `.git` 을 읽어 git 폴더 · 공유 git 폴더 · HEAD reflog 를 찾는다(`git rev-parse` · `git log -g` 와 같은 답).
- `post_rewrite_hook.ensure`: 창 열 때 훅이 git 을 띄우지 않는다.
- `record_git_commit_ledger._head_reflog`: reflog 파일을 먼저 읽는다.
- `order_commits.tree_digest`: 작업 폴더 파일이 커밋 안 내용과 같다고 blob 번호로 증명될 때만 그 지문을 쓴다.
- `guard_shell` 의 커밋류 동작 낱말은 커밋 원장과 같고, 커밋류가 없는 길과 있는 길은 같은 저장소를 찾는다.
- `sha_builtin`: hashlib 과 같은 값. `CardData`: dataclass 를 뺀 뒤에도 기본값 · 같음 · 보여 주기가 같다.
"""
from __future__ import annotations

import hashlib
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
HARNESS = ROOT / "tools" / "harness"
sys.path.insert(0, str(HARNESS))
sys.path.insert(0, str(ROOT / ".claude" / "hooks"))

import git_dirs  # noqa: E402
import guard_shell  # noqa: E402
import order_commits as oc  # noqa: E402
import post_rewrite_hook  # noqa: E402
import pre_command_head as pch  # noqa: E402
import record_git_commit_ledger as rgcl  # noqa: E402
import sha_builtin  # noqa: E402
from task_card_state_load import CardData  # noqa: E402


def _git(cwd: Path, *args: str, **kw) -> str:
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", check=True, **kw)
    return r.stdout.strip()


def _same(a: Path | None, b: str | Path) -> bool:
    return a is not None and os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))


@pytest.fixture()
def repos(tmp_path, monkeypatch):
    """메인 저장소(커밋 · amend · 브랜치 바꾸기가 든 reflog)와 그 worktree 하나."""
    for name in git_dirs.GIT_ENV:
        monkeypatch.delenv(name, raising=False)
    main = tmp_path / "main"
    _git(tmp_path, "init", "-q", "-b", "main", str(main))
    _git(main, "config", "user.email", "t@example.invalid")
    _git(main, "config", "user.name", "t")
    _git(main, "config", "core.autocrlf", "false")
    (main / "a.txt").write_text("a\n", encoding="utf-8")
    _git(main, "add", "-A")
    _git(main, "commit", "-q", "-m", "첫 커밋")
    (main / "a.txt").write_text("b\n", encoding="utf-8")
    _git(main, "commit", "-q", "-am", "둘째")
    _git(main, "commit", "-q", "--amend", "-m", "둘째 고침")
    _git(main, "checkout", "-q", "-b", "side")
    _git(main, "checkout", "-q", "main")
    wt = tmp_path / "wt"
    _git(main, "worktree", "add", "-q", "-b", "wt", str(wt))
    (wt / "w.txt").write_text("w\n", encoding="utf-8")
    _git(wt, "add", "-A")
    _git(wt, "commit", "-q", "-m", "작업 폴더 커밋")
    return main, wt


def _git_reflog(wt: Path) -> list[tuple[str, str, str]]:
    out = _git(wt, "log", "-g", "-n", "500", "--date=unix", "--format=%H%x09%gd%x09%gs", "HEAD")
    return [tuple([*line.split("\t", 2), "", ""][:3]) for line in out.splitlines()]


# ---------------------------------------------------------------- git 폴더 찾기

def test_git_dirs_match_rev_parse(repos):
    for wt in repos:
        assert _same(git_dirs.git_dir(wt), _git(wt, "rev-parse", "--absolute-git-dir"))
        common = _git(wt, "rev-parse", "--git-common-dir")
        assert _same(git_dirs.common_dir(wt), common if Path(common).is_absolute() else wt / common)
    assert _same(git_dirs.common_dir(repos[1]), repos[0] / ".git")  # worktree 는 메인의 공유 폴더를 가리킨다


def test_git_dirs_give_up_when_git_env_is_set_or_not_top(repos, monkeypatch):
    main, _ = repos
    assert git_dirs.git_dir(main / "sub") is None  # 맨 위가 아니면 모른다(부르는 쪽이 git 에 묻는다)
    monkeypatch.setenv("GIT_DIR", str(main / ".git"))
    assert git_dirs.git_dir(main) is None and git_dirs.common_dir(main) is None
    assert git_dirs.head_reflog(main, 500) is None


def test_post_rewrite_hook_falls_back_to_git_when_dotgit_unreadable(repos, monkeypatch):
    main, _ = repos
    monkeypatch.setattr(post_rewrite_hook.git_dirs, "common_dir", lambda wt: None)
    asked: list[Path] = []
    monkeypatch.setattr(post_rewrite_hook, "_common_dir_from_git", lambda wt: asked.append(wt) or main / ".git")
    assert post_rewrite_hook.hook_path(main) == main / ".git" / "hooks" / "post-rewrite"
    assert asked == [main]


def test_post_rewrite_hook_ensure_spawns_no_process(repos, monkeypatch):
    """창 열 때 훅이 부르는 `ensure` 는 `.git` 을 읽어 찾는다 — git 을 띄우지 않는다(예전 50~70ms)."""
    _, wt = repos

    def boom(*a, **kw):
        raise AssertionError("git 을 띄우면 안 된다")

    monkeypatch.setattr(subprocess, "run", boom)
    monkeypatch.setattr(subprocess, "Popen", boom)
    post_rewrite_hook.ensure(wt)
    hook = git_dirs.common_dir(wt) / "hooks" / "post-rewrite"
    assert post_rewrite_hook.SENTINEL in hook.read_text(encoding="utf-8")


# ---------------------------------------------------------------- HEAD reflog

def test_head_reflog_file_matches_git_log(repos):
    for wt in repos:
        want = _git_reflog(wt)
        assert len(want) >= 2
        assert git_dirs.head_reflog(wt, 500) == want
        assert git_dirs.head_reflog(wt, 2) == want[:2]


def test_common_dir_gives_up_when_commondir_unreadable(repos):
    """worktree 의 `commondir` 가 있는데 못 읽으면 worktree 자기 폴더로 답하지 않는다(훅이 엉뚱한 곳에 깔림)."""
    _, wt = repos
    marker = git_dirs.git_dir(wt) / "commondir"
    marker.write_bytes(b"\xff\xfe broken")
    assert git_dirs.common_dir(wt) is None


def test_head_reflog_keeps_formfeed_subject_on_one_line(repos):
    """제목에 \\x0c · U+2028 이 들어도 줄을 나누지 않는다 — git 길과 같은 답을 파일로 낸다."""
    main, _ = repos
    (main / "a.txt").write_text("c\n", encoding="utf-8")
    _git(main, "commit", "-q", "-am", "앞\x0c뒤\u2028끝")
    out = _git(main, "log", "-g", "-n", "500", "--date=unix", "--format=%H%x09%gd%x09%gs", "HEAD")
    want = [tuple(line.split("\t", 2)) for line in out.split("\n")]  # 도움 함수의 splitlines 는 \x0c 에서 나눈다
    assert git_dirs.head_reflog(main, 500) == want
    assert "\x0c" in want[0][2]


def test_head_reflog_odd_lines_fall_back_to_git(repos):
    main, _ = repos
    log = main / ".git" / "logs" / "HEAD"
    text = log.read_text(encoding="utf-8")
    first = text.splitlines()[-1]
    log.write_text(text + first.split("\t")[0] + "\n", encoding="utf-8")  # 동작 글이 없는 줄 — git 도 빈 글
    assert git_dirs.head_reflog(main, 500) == _git_reflog(main)
    log.write_text(text + "0" * 40 + " " + "0" * 40 + " t <t> 1 +0900\tx\n", encoding="utf-8")  # 새 번호가 0
    assert git_dirs.head_reflog(main, 500) is None
    log.write_text(text + "낯선 줄\n", encoding="utf-8")
    assert git_dirs.head_reflog(main, 500) is None
    log.write_text("", encoding="utf-8")
    assert git_dirs.head_reflog(main, 500) is None  # 빈 reflog — git 길도 None 이다
    log.unlink()
    assert git_dirs.head_reflog(main, 500) is None


def test_commit_ledger_reads_reflog_file_without_git(repos, monkeypatch):
    main, wt = repos
    want = {str(p): _git_reflog(p) for p in (main, wt)}
    monkeypatch.setattr(rgcl, "_git", lambda *a: (_ for _ in ()).throw(AssertionError("git 을 띄우면 안 된다")))
    for p in (main, wt):
        assert rgcl._head_reflog(str(p)) == want[str(p)]


def test_commit_ledger_falls_back_to_git_when_file_unreadable(repos, monkeypatch):
    main, _ = repos
    want = _git_reflog(main)
    monkeypatch.setattr(rgcl.git_dirs, "head_reflog", lambda wt, limit: None)
    assert rgcl._head_reflog(str(main)) == want


# ---------------------------------------------------------------- 커밋 안 내용 지문

def _commit(repo: Path, rel: str, data: bytes, msg: str) -> tuple[str, str]:
    (repo / rel).write_bytes(data)
    _git(repo, "add", rel)
    _git(repo, "commit", "-q", "-m", msg)
    full, files, _when, blobs = oc.git_show(repo, "HEAD")
    return full, dict(zip([r for _, r in files], blobs))[rel]


@pytest.mark.parametrize("crlf", [False, True])
def test_tree_digest_equals_cat_file_digest(repos, crlf):
    main, _ = repos
    _git(main, "config", "core.autocrlf", "true" if crlf else "false")
    data = "가\r\n나\r\n".encode() if crlf else "가\n나\n".encode()
    _full, blob = _commit(main, "k.txt", data, "지문")
    if crlf:  # autocrlf 면 작업 폴더는 CRLF 그대로, 커밋 안은 LF 다
        assert b"\r\n" in (main / "k.txt").read_bytes()
    want = oc.blob_digests(main, [blob])[blob]
    assert oc.tree_digest(main, "k.txt", blob) == want
    assert want == hashlib.sha256("가\n나\n".encode()).hexdigest()


def test_tree_digest_refuses_when_file_differs(repos):
    main, _ = repos
    _full, blob = _commit(main, "k.txt", b"one\n", "a")
    (main / "k.txt").write_bytes(b"two\n")  # 커밋 뒤 바뀜
    assert oc.tree_digest(main, "k.txt", blob) is None
    (main / "k.txt").unlink()
    assert oc.tree_digest(main, "k.txt", blob) is None
    assert oc.tree_digest(main, "k.txt", "ab" * 32) is None  # SHA-256 저장소 꼴


def test_sync_commits_rows_same_with_and_without_tree_digest(repos, monkeypatch):
    """작업 폴더로 잰 줄과 `git cat-file` 로 잰 줄이 같다. 다 증명되면 `cat-file` 은 띄우지 않는다."""
    main, _ = repos
    full, blob = _commit(main, "k.txt", b"same\n", "sync")
    (main / "m.txt").write_bytes(b"m1\n")
    _git(main, "add", "m.txt")
    _git(main, "commit", "-q", "-m", "m")
    full2 = _git(main, "rev-parse", "HEAD")
    (main / "m.txt").write_bytes(b"m2\n")  # 둘째 커밋 파일은 작업 폴더가 달라져 git 으로 잰다
    monkeypatch.setattr(oc, "edits_path", lambda s: main.parent / "tasks" / f"{s}.jsonl")
    monkeypatch.setattr(oc, "session_start", lambda s, e: None)
    monkeypatch.setattr(oc, "ledger_roots", lambda r: [str(main)])
    asked: list[list[str]] = []
    real = oc.blob_digests
    monkeypatch.setattr(oc, "blob_digests", lambda root, blobs: asked.append(list(blobs)) or real(root, blobs))
    monkeypatch.setattr(oc.ol, "append_planned", lambda path, by, plan: [{"k": k, **f} for k, f in plan([])])
    monkeypatch.setattr(oc.scl, "session_shas", lambda root, s: [full, full2])
    got = {r["path"]: r["sha"] for r in oc.sync_commits(main, "s1")}
    assert got["k.txt"] == hashlib.sha256(b"same\n").hexdigest()
    assert got["m.txt"] == hashlib.sha256(b"m1\n").hexdigest()
    assert len(asked) == 1 and len(asked[0]) == 1  # m.txt 하나만 git 으로
    (main / "m.txt").write_bytes(b"m1\n")
    asked.clear()
    assert {r["path"]: r["sha"] for r in oc.sync_commits(main, "s1")} == got
    assert asked == []  # 다 증명되면 cat-file 을 띄우지 않는다


# ---------------------------------------------------------------- 커밋류 명령 가리기 · 저장소 찾기

_ACTION_SAMPLES = ("git commit -m x", "git cherry-pick abc", "git revert abc", "git merge side", "git -C d commit")


def test_recorded_action_words_match_ledger_actions():
    words = guard_shell._RECORDED_ACTION_WORDS
    assert set(words) == {"commit", "cherry-pick", "revert", "merge"}
    for cmd in _ACTION_SAMPLES:
        assert rgcl.recorded_git_actions(cmd), cmd
        assert any(w in cmd for w in words), cmd


def test_plain_and_commit_roads_find_same_repo(repos):
    from effective_repo import plain_shell_repo
    from pre_command_head import shell_repo

    _git(repos[0], "remote", "add", "origin", "https://example.invalid/foms.git")
    repo, wt = (p.as_posix() for p in repos)
    for cmd, cwd in (("git status", wt), ("git status", repo), (f"cd {wt} && git status", repo)):
        got = plain_shell_repo(cmd, cwd, repo)
        assert got is not None and got == shell_repo(cmd, cwd, repo), (cmd, cwd)


# ---------------------------------------------------------------- sha · CardData

def test_sha_builtin_equals_hashlib():
    for data in (b"", b"abc", "가나다".encode() * 1000):
        assert sha_builtin.sha256(data).hexdigest() == hashlib.sha256(data).hexdigest()
        assert sha_builtin.sha1(data).hexdigest() == hashlib.sha1(data).hexdigest()
    h = sha_builtin.sha256()
    h.update(b"a")
    h.update(b"b")
    assert h.hexdigest() == hashlib.sha256(b"ab").hexdigest()


def test_card_data_defaults_equality_and_repr(tmp_path):
    a = CardData(name="w-1", repo_root=tmp_path, window=0)
    b = CardData(name="w-1", repo_root=tmp_path, window=0)
    assert a == b and a is not b and a.status == "open"
    assert a.events == [] and a.sessions == [] and a.edits == [] and a.problems == {} and a.gate_tampers == []
    a.events.append({"k": "x"})
    assert b.events == [] and a != b  # 목록 칸은 객체마다 따로다
    assert repr(b) == (f"CardData(name='w-1', repo_root={tmp_path!r}, window=0, status='open', events=[], sessions=[], "
                       "owner=[], edits=[], state=[], problems={}, gate_tampers=[])")
    assert a != "w-1"
    with pytest.raises(TypeError):
        hash(a)


def test_card_data_replace_matches_dataclasses_replace(tmp_path):
    """`dataclasses.replace` 를 쓰던 곳(`task_card_items._then`)이 `CardData.replace` 로 같은 값을 얻는다."""
    a = CardData(name="w-1", repo_root=tmp_path, window=3, events=[{"t": "1"}], owner=[{"t": "2"}])
    b = a.replace(events=[], owner=[{"t": "0"}])
    assert b is not a and a.events == [{"t": "1"}]  # 옛 값은 그대로
    assert (b.name, b.repo_root, b.window, b.events, b.owner) == ("w-1", tmp_path, 3, [], [{"t": "0"}])
    assert b.edits is a.edits  # 안 바꾼 칸은 같은 객체(dataclasses.replace 와 같다)
    with pytest.raises(TypeError):
        a.replace(nope=1)


# ---------------------------------------------------------------- 커밋 명령 앞 HEAD 적기

def _g(cwd: Path, *args: str) -> None:
    _git(cwd, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false", *args)


def _repo(path: Path, origin: str | None, commit: bool = True) -> Path:
    path.mkdir(parents=True)
    _g(path, "init", "-q", "-b", "main")
    if origin:
        _g(path, "remote", "add", "origin", origin)
    if commit:
        (path / "a.txt").write_text("a", encoding="utf-8")
        _g(path, "add", "-A")
        _g(path, "commit", "-q", "-m", "init")
    return path


def test_parallel_repo_and_head_matches_old_sequential_path(tmp_path):
    main = _repo(tmp_path / "main", "https://example.invalid/foms.git")
    (main / "sub").mkdir()
    _g(main, "worktree", "add", "-q", "-b", "wt", str(tmp_path / "wt"))
    _g(main, "worktree", "add", "-q", "-b", "inner", str(main / "inner"))  # 메인 안 워크트리
    other = _repo(tmp_path / "other", "https://example.invalid/other.git")
    unborn = _repo(tmp_path / "unborn", "https://example.invalid/foms.git", commit=False)
    noorigin = _repo(tmp_path / "noorigin", None)
    plain = tmp_path / "plain"
    plain.mkdir()
    cases = [
        ("git commit -F f", str(main)), ("git commit -F f", str(main / "sub")),
        (f"cd {(tmp_path / 'wt').as_posix()} && git commit -m x", str(main)),
        (f"cd {(main / 'inner').as_posix()} && git commit -m x", str(main)),
        (f"git -C {other.as_posix()} commit -m x", str(main)),
        ("git commit -m x", str(unborn)), ("git commit -m x", str(noorigin)), ("git commit -m x", str(plain)),
        ("cd $HOME && git commit -m x", str(main)), ("git cherry-pick abc", str(tmp_path / "wt")),
    ]
    seen = set()
    for command, cwd in cases:
        actions = rgcl.recorded_git_actions(command)
        assert actions, command
        old_repo = pch.command_repo(command, actions, cwd, str(main))
        old = (old_repo, pch.head_of(old_repo) if old_repo else None)
        new = pch._repo_and_head(command, actions, cwd, str(main))
        assert (new if new[0] else (None, None)) == (old if old[0] else (None, None)), command
        seen.add((old[0] is not None, old[1] == ""))
    assert seen == {(True, False), (True, True), (False, False)}  # 찾음 · 커밋 없는 저장소 · 못 찾음 모두 거쳤다


def test_git_many_matches_single_git_shape(tmp_path):
    repo = _repo(tmp_path / "r", None)
    got = pch._git_many([(str(repo), ("rev-parse", "--show-toplevel")), (str(repo), ("config", "--get", "nope.x")),
                         (str(tmp_path / "missing"), ("status",))])
    assert got == [pch._git(str(repo), "rev-parse", "--show-toplevel"), None, None]
