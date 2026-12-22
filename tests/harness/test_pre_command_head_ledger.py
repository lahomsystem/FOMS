# smoke-select: repo-guard
"""실패한 커밋 명령 뒤에 남의 커밋을 내 것으로 적지 않는지(설계서 2026-12-09 F3).

예전 기록 훅은 "5분 안에 HEAD 에 커밋이 생겼다"를 내 커밋으로 쳤다. 같은 폴더에서 다른 세션이 막
커밋했고 내 `git commit` 이 실패했으면 그 남의 커밋이 내 `shas` 에 적혔다. 이제 안전장치 훅이 명령이 돌기 전
HEAD 를 적고(`pre_command_head`), 기록 훅은 그 뒤에 생긴 reflog 줄만 적는다.

임시 git 저장소로 돈다. 훅은 메인 체크아웃 파일로 돌아 이 폴더의 수정이 실제 훅에 안 먹으므로,
훅 모듈을 파일 경로로 불러 함수를 직접 부른다(진짜 push 는 하지 않는다).
"""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
HARNESS = REPO_ROOT / "tools" / "harness"
HOOKS = REPO_ROOT / ".claude" / "hooks"
SID = "sess-pre-head-test"
OTHER = "sess-someone-else"


def _load(name: str, path: Path):
    """훅 모듈을 파일 경로로 불러온다(로드 동안만 .claude/hooks 를 sys.path 에 두고 shared_utils 캐시를 되돌린다)."""
    if str(HARNESS) not in sys.path:
        sys.path.insert(0, str(HARNESS))
    is_hook = path.parent == HOOKS
    saved = sys.modules.get("shared_utils")
    if is_hook:
        sys.path.insert(0, str(HOOKS))
    try:
        spec = importlib.util.spec_from_file_location(name, path)
        assert spec and spec.loader
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
    finally:
        if is_hook:
            sys.path.remove(str(HOOKS))
            if saved is None:
                sys.modules.pop("shared_utils", None)
            else:
                sys.modules["shared_utils"] = saved
    return mod


PRE = _load("pre_command_head_ut", HARNESS / "pre_command_head.py")
LEDGER = _load("session_commit_ledger_pre_head_ut", HARNESS / "session_commit_ledger.py")
RECORD = _load("record_git_commit_ledger_pre_head_ut", HARNESS / "record_git_commit_ledger.py")


def _git(cwd: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *args],
        cwd=cwd, capture_output=True, text=True, encoding="utf-8", check=check,
    )


def _commit(cwd: Path, name: str) -> str:
    (cwd / name).write_text(name, encoding="utf-8")
    _git(cwd, "add", name)
    _git(cwd, "commit", "-q", "-m", name)
    return _git(cwd, "rev-parse", "HEAD").stdout.strip()


@pytest.fixture()
def repo(tmp_path: Path) -> Path:
    """메인 저장소 하나(첫 커밋 + 추적 파일 둘). 메인 = 작업 폴더 = 원장 폴더."""
    _git(tmp_path, "init", "-q", "-b", "deploy")
    _commit(tmp_path, "base.txt")
    _commit(tmp_path, "f2.txt")
    return tmp_path


def _hooks(repo: Path, monkeypatch, tag: str):
    start = _load(f"guard_shell_pre_head_{tag}", HOOKS / "guard_shell.py")
    post = _load(f"record_commit_ledger_pre_head_{tag}", HOOKS / "record_commit_ledger.py")
    monkeypatch.setattr(post, "get_project_root", lambda: str(repo))
    monkeypatch.setattr(start, "get_project_root", lambda: str(repo))
    return start, post


def _before(start, repo: Path, command: str, session: str = SID) -> None:
    start._note_pre_head(str(repo), session, command, str(repo))


def _after(post, repo: Path, command: str, stdout: str = "", session: str = SID) -> None:
    post.process(
        {
            "session_id": session,
            "cwd": str(repo),
            "tool_input": {"command": command},
            "tool_response": {"stdout": stdout, "stderr": ""},
        }
    )


def _shas(repo: Path, session: str = SID) -> list[str]:
    if not Path(LEDGER.ledger_path(str(repo))).is_file():
        return []
    return LEDGER.session_shas(str(repo), session)


def _imported(repo: Path) -> list[str]:
    if not Path(LEDGER.ledger_path(str(repo))).is_file():
        return []
    return LEDGER.session_imported_shas(str(repo), SID)


def _pre_files(repo: Path) -> list[str]:
    folder = repo / "docs" / "harness" / "runtime"
    return sorted(p.name for p in folder.glob("pre_head_*")) if folder.is_dir() else []


FAILED_TEXT = {
    "plain": 'no changes added to commit (use "git add" and/or "git commit -a")',
    "untracked": "nothing added to commit but untracked files present (use \"git add\" to track)",
}


@pytest.mark.parametrize(
    ("command", "stdout"),
    [
        ("git commit -m mine", FAILED_TEXT["plain"]),
        ("git commit -q -m mine", FAILED_TEXT["plain"]),
        ("git commit -q -F msg.txt -- f2.txt; rm msg.txt", FAILED_TEXT["plain"]),
        ("git commit -q -m mine", FAILED_TEXT["untracked"]),
        ("git commit -q -m mine", ""),  # 출력이 아예 없는 꼴도 같다
    ],
    ids=["plain", "quiet", "F-msg-rm", "untracked-only", "no-output"],
)
def test_failed_commit_does_not_take_foreign_commit(repo, monkeypatch, command: str, stdout: str) -> None:
    """내 명령이 돌기 직전(5분 안)에 남이 커밋했어도, 적어 둔 HEAD 가 그 뒤라서 내 것으로 적히지 않는다."""
    start, post = _hooks(repo, monkeypatch, "fail")
    _commit(repo, "foreign.txt")  # 같은 폴더에서 방금 남이 커밋
    _before(start, repo, command)
    _after(post, repo, command, stdout)
    assert _shas(repo) == []
    assert _pre_files(repo) == []  # 읽고 지웠다


def test_failed_commit_real_git_output_plain_and_untracked(repo, monkeypatch) -> None:
    """진짜 git 이 찍는 실패 글로도 같다(`-q` 여도 `no changes added` 가 찍힌다)."""
    start, post = _hooks(repo, monkeypatch, "real")
    (repo / "base.txt").write_text("changed", encoding="utf-8")
    command = "git commit -q -m mine"
    _commit(repo, "foreign.txt")
    _before(start, repo, command)
    (repo / "base.txt").write_text("changed again", encoding="utf-8")
    proc = _git(repo, "commit", "-q", "-m", "mine", check=False)
    assert proc.returncode == 1 and "no changes added to commit" in proc.stdout
    _after(post, repo, command, proc.stdout)
    assert _shas(repo) == []


def test_successful_commit_is_recorded(repo, monkeypatch) -> None:
    start, post = _hooks(repo, monkeypatch, "ok")
    command = "git commit -m mine"
    _before(start, repo, command)
    sha = _commit(repo, "mine.txt")
    _after(post, repo, command, f"[deploy {sha[:7]}] mine\n 1 file changed")
    assert _shas(repo) == [sha]


def test_quiet_commit_without_output_is_recorded(repo, monkeypatch) -> None:
    start, post = _hooks(repo, monkeypatch, "quiet")
    command = "git commit -q -F msg.txt -- mine.txt; rm msg.txt"
    _before(start, repo, command)
    sha = _commit(repo, "mine.txt")
    _after(post, repo, command)
    assert _shas(repo) == [sha]


def test_amend_is_recorded_like_before(repo, monkeypatch) -> None:
    """내 커밋(원장에 내 것으로 적힌)을 고치면 새 번호도 내 것(2026-12-09 F2 — 고치기 전 커밋이 내 것일 때만)."""
    start, post = _hooks(repo, monkeypatch, "amend")
    command = "git commit -q --amend --no-edit"
    LEDGER.append_commit(str(repo), SID, _git(repo, "rev-parse", "HEAD").stdout.strip())
    _before(start, repo, command)
    _git(repo, "commit", "-q", "--amend", "-m", "amended")
    new = _git(repo, "rev-parse", "HEAD").stdout.strip()
    _after(post, repo, command)
    assert new in _shas(repo)


@pytest.mark.parametrize("owner", [None, OTHER], ids=["no-owner", "other-session"])
def test_amend_of_commit_not_mine_is_not_recorded(repo, monkeypatch, owner) -> None:
    """남의 커밋(또는 주인 없는 커밋)을 고친 amend 는 어느 쪽에도 안 적는다(2026-12-09 F2)."""
    start, post = _hooks(repo, monkeypatch, "amend-foreign")
    command = "git commit -q --amend --no-edit"
    if owner:
        LEDGER.append_commit(str(repo), owner, _git(repo, "rev-parse", "HEAD").stdout.strip())
    _before(start, repo, command)
    _git(repo, "commit", "-q", "--amend", "-m", "amended")
    new = _git(repo, "rev-parse", "HEAD").stdout.strip()
    _after(post, repo, command)
    assert new not in _shas(repo)


def test_two_commits_in_one_command_are_both_recorded(repo, monkeypatch) -> None:
    start, post = _hooks(repo, monkeypatch, "two")
    command = "git commit -q -m a && git commit -q -m b"
    _before(start, repo, command)
    first = _commit(repo, "a.txt")
    second = _commit(repo, "b.txt")
    _after(post, repo, command)
    assert _shas(repo) == [first, second]


def test_foreign_commit_before_start_is_not_recorded(repo, monkeypatch) -> None:
    start, post = _hooks(repo, monkeypatch, "before")
    _commit(repo, "foreign.txt")  # 내 명령이 돌기 전부터 있던 남의 커밋
    command = "git commit -q -m mine"
    _before(start, repo, command)
    sha = _commit(repo, "mine.txt")
    _after(post, repo, command)
    assert _shas(repo) == [sha]


def test_cherry_pick_goes_to_imported(repo, monkeypatch) -> None:
    _git(repo, "checkout", "-q", "-b", "side")
    picked = _commit(repo, "side.txt")
    _git(repo, "checkout", "-q", "deploy")
    start, post = _hooks(repo, monkeypatch, "pick")
    command = f"git cherry-pick {picked[:8]}"
    _before(start, repo, command)
    _git(repo, "cherry-pick", picked)
    new = _git(repo, "rev-parse", "HEAD").stdout.strip()
    _after(post, repo, command)
    assert _imported(repo) == [new]
    assert _shas(repo) == []


def test_commit_in_repo_without_commits_is_recorded(tmp_path: Path, monkeypatch) -> None:
    _git(tmp_path, "init", "-q", "-b", "deploy")
    start, post = _hooks(tmp_path, monkeypatch, "unborn")
    command = "git commit -q -m first"
    _before(start, tmp_path, command)
    sha = _commit(tmp_path, "first.txt")
    _after(post, tmp_path, command)
    assert _shas(tmp_path) == [sha]


def test_without_pre_head_legacy_path_rejects_new_failure_texts(repo, monkeypatch) -> None:
    """적어 둔 것이 없을 때(옛 세션 · 훅 실패)는 옛 어림이되, 새 실패 글 둘은 실패로 읽는다."""
    _, post = _hooks(repo, monkeypatch, "legacy")
    _commit(repo, "foreign.txt")  # 방금 생긴 남의 커밋
    for text in FAILED_TEXT.values():
        _after(post, repo, "git commit -q -m mine", text)
    assert _shas(repo) == []
    sha = _commit(repo, "mine.txt")
    _after(post, repo, "git commit -q -m mine")  # 출력 없음 → 옛 방식으로 reflog 맨 위
    assert _shas(repo) == [sha]


def test_other_session_pre_head_is_not_used(repo, monkeypatch) -> None:
    """적어 둔 HEAD 는 세션마다 따로다 — 다른 세션 것을 읽지 않는다(옛 방식으로 돌아간다)."""
    start, post = _hooks(repo, monkeypatch, "sessions")
    command = "git commit -q -m mine"
    _commit(repo, "foreign.txt")
    _before(start, repo, command, session=OTHER)
    _after(post, repo, command, FAILED_TEXT["plain"], session=SID)
    assert _shas(repo) == []
    assert len(_pre_files(repo)) == 1  # 다른 세션 것은 그대로 남는다


def test_note_failure_does_not_change_guard_decision(monkeypatch, capsys) -> None:
    """적기가 터져도 안전장치는 통과를 그대로 낸다(ask 로 닫지 않는다)."""
    guard = _load("guard_shell_pre_head_boom", HOOKS / "guard_shell.py")

    def boom(*_args, **_kwargs):
        raise RuntimeError("적기 실패")

    pre = sys.modules["pre_command_head"] if "pre_command_head" in sys.modules else _load(
        "pre_command_head", HARNESS / "pre_command_head.py"
    )
    monkeypatch.setattr(pre, "note_command_start", boom)
    monkeypatch.setattr(guard, "get_project_root", lambda: str(REPO_ROOT))
    logged: list[str] = []
    monkeypatch.setattr(guard, "hook_log", lambda msg, tag="hook": logged.append(msg))
    monkeypatch.setattr(
        guard,
        "read_stdin_json",
        lambda: {"session_id": SID, "cwd": str(REPO_ROOT), "tool_input": {"command": "git status"}},
    )
    guard._note_pre_head(str(REPO_ROOT), SID, "git commit -m x", str(REPO_ROOT))
    assert logged and "적기 실패" in logged[0]
    # main() 은 shared_utils 를 늦게 가져온다(5460e9a2d) — 실제 훅처럼 훅 폴더를 경로에 둔다(파일 하나만 돌려도 통과하게).
    monkeypatch.syspath_prepend(str(HOOKS))
    guard.main()
    assert capsys.readouterr().out == ""  # 통과는 무출력


def test_non_commit_command_writes_nothing(repo) -> None:
    assert PRE.note_command_start(str(repo), SID, "git status", str(repo)) is False
    assert PRE.note_command_start(str(repo), SID, "git push origin HEAD:deploy", str(repo)) is False
    assert _pre_files(repo) == []


def _taken(repo, command: str) -> str | None:
    """적어 둔 HEAD(없으면 None)."""
    state = PRE.take_pre_state(str(repo), SID, command)
    return None if state is None else state[0]


def test_take_reads_once_and_removes_file(repo) -> None:
    assert PRE.note_command_start(str(repo), SID, "git commit -m x", str(repo))
    head = _git(repo, "rev-parse", "HEAD").stdout.strip()
    assert _taken(repo, "git commit -m x") == head
    assert _taken(repo, "git commit -m x") is None
    assert _pre_files(repo) == []


def test_old_notes_are_pruned_when_next_one_is_written(repo) -> None:
    assert PRE.note_command_start(str(repo), SID, "git commit -m old", str(repo), now=1_000_000.0)
    (old,) = _pre_files(repo)
    os.utime(repo / "docs" / "harness" / "runtime" / old, (1_000_000.0, 1_000_000.0))
    later = 1_000_000.0 + PRE.PRE_HEAD_MAX_AGE_SECONDS + 10
    assert PRE.note_command_start(str(repo), SID, "git commit -m new", str(repo), now=later)
    assert old not in _pre_files(repo) and len(_pre_files(repo)) == 1


def test_note_file_is_ignored_by_git() -> None:
    probe = "docs/harness/runtime/pre_head_0123456789abcdef01234567.json"
    proc = subprocess.run(
        ["git", "check-ignore", "-q", probe], cwd=REPO_ROOT, capture_output=True, text=True
    )
    assert proc.returncode == 0


def test_note_file_content_has_head_and_repo(repo) -> None:
    assert PRE.note_command_start(str(repo), SID, "git commit -m x", str(repo))
    (name,) = _pre_files(repo)
    data = json.loads((repo / "docs" / "harness" / "runtime" / name).read_text(encoding="utf-8"))
    assert data["head"] == _git(repo, "rev-parse", "HEAD").stdout.strip()


def test_cherry_pick_reflog_line_is_not_a_commit_this_session_made(repo, monkeypatch) -> None:
    """충돌 난 cherry-pick 을 `git commit` 으로 마무리하면 reflog 에 `commit (cherry-pick)` 이 남는다 — 내가 만든 커밋이 아니다."""
    _git(repo, "checkout", "-q", "-b", "side")
    (repo / "f2.txt").write_text("side", encoding="utf-8")
    _git(repo, "commit", "-q", "-am", "side change")
    picked = _git(repo, "rev-parse", "HEAD").stdout.strip()
    _git(repo, "checkout", "-q", "deploy")
    (repo / "f2.txt").write_text("deploy", encoding="utf-8")
    _git(repo, "commit", "-q", "-am", "deploy change")
    assert _git(repo, "cherry-pick", picked, check=False).returncode != 0  # 충돌
    (repo / "f2.txt").write_text("merged", encoding="utf-8")
    _git(repo, "add", "f2.txt")
    start, post = _hooks(repo, monkeypatch, "pickline")
    command = "git commit -q --no-edit"
    _before(start, repo, command)
    _git(repo, "commit", "-q", "--no-edit")
    subject = _git(repo, "reflog", "-1", "--format=%gs").stdout.strip()
    assert subject.startswith("commit (cherry-pick)"), subject
    _after(post, repo, command)
    assert _shas(repo) == []
    assert _imported(repo) == []


def test_stale_pre_head_is_not_used_but_is_removed(repo) -> None:
    """막힌 명령이 남긴 15분 넘은 파일은 쓰지 않는다(None → 옛 어림 방식)."""
    assert PRE.note_command_start(str(repo), SID, "git commit -m x", str(repo))
    (name,) = _pre_files(repo)
    path = repo / "docs" / "harness" / "runtime" / name
    old = path.stat().st_mtime - PRE.PRE_HEAD_MAX_USE_SECONDS - 60
    os.utime(path, (old, old))
    assert _taken(repo, "git commit -m x") is None
    assert _pre_files(repo) == []


def test_fresh_pre_head_is_used(repo) -> None:
    assert PRE.note_command_start(str(repo), SID, "git commit -m x", str(repo))
    (name,) = _pre_files(repo)
    path = repo / "docs" / "harness" / "runtime" / name
    recent = path.stat().st_mtime - PRE.PRE_HEAD_MAX_USE_SECONDS + 60
    os.utime(path, (recent, recent))
    assert _taken(repo, "git commit -m x") == _git(repo, "rev-parse", "HEAD").stdout.strip()


def test_blocked_command_leftover_is_overwritten_by_next_run(repo) -> None:
    """막혀서 돈 뒤 훅이 안 불린 같은 명령이 다시 오면 새 HEAD 로 덮어쓴다."""
    command = "git commit -m x"
    assert PRE.note_command_start(str(repo), SID, command, str(repo))
    new = _commit(repo, "later.txt")
    assert PRE.note_command_start(str(repo), SID, command, str(repo))
    assert len(_pre_files(repo)) == 1
    assert _taken(repo, command) == new


def test_pre_head_outlives_the_longest_command() -> None:
    """명령은 10분까지 돈다. 거의 10분을 채운 명령의 커밋도 적히게 한도는 15분이다(설계서 2026-12-22 (가))."""
    assert PRE.PRE_HEAD_MAX_USE_SECONDS == 900


@pytest.mark.parametrize(
    "command",
    [
        'git commit -m "도움말 --help 를 고친다"',
        "git commit -m 'x -h 추가'",
        'git commit -m "--help"',
        'git commit -m "첫 줄\n\n --help 는 그대로 둔다"',
        "git commit -F - <<'EOF'\nfix: it's -h\n --help\nEOF",
        "git commit -m \"$(cat <<'EOF'\nfix: it's\n --help 를 고친다\nEOF\n)\"",
        "git commit -m x && python tools/deploy.py --help",
        "ls -h; git commit -m x",
    ],
)
def test_help_word_outside_git_commit_does_not_stop_recording(command) -> None:
    assert RECORD.recorded_git_actions(command) == ("commit",)


@pytest.mark.parametrize("command", ["git commit --help", "git commit -h | cat", "cd x && git -C y commit --help"])
def test_asking_git_commit_for_help_is_not_recorded(command) -> None:
    assert RECORD.recorded_git_actions(command) == ()


def test_help_drops_only_its_own_part_of_the_command() -> None:
    assert RECORD.recorded_git_actions("git commit --help && git merge side") == ("merge",)
    assert RECORD.recorded_git_actions("git commit -m x && git commit --help") == ("commit",)


def test_commit_whose_message_mentions_help_is_recorded(repo, monkeypatch) -> None:
    """메시지에 ` --help` 가 있어도 진짜 커밋이 원장에 적힌다."""
    start, post = _hooks(repo, monkeypatch, "helpmsg")
    command = 'git commit -q -m "fix: --help 글을 고친다"'
    (repo / "f2.txt").write_text("새 글", encoding="utf-8")
    _git(repo, "add", "f2.txt")
    _before(start, repo, command)
    _git(repo, "commit", "-q", "-m", "fix: --help 글을 고친다")
    _after(post, repo, command)
    assert _shas(repo) == [_git(repo, "rev-parse", "HEAD").stdout.strip()]
