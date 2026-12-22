# smoke-select: repo-guard
"""Claude 의 명령 뒤 훅이 git 훅과 나눠 적는 몫 — `post-commit` 이 못 적은 커밋을 메운다(설계서 2026-12-22 2.2절).

git 이 `post-commit` 을 부르지 않는 일(부딪히지 않은 merge · `cherry-pick --ff`)과 훅이 적지 못한 커밋을 적고,
이미 적힌 것 · 남의 것 · rebase 도중에 생긴 것은 건드리지 않는다. 커밋하는 순간의 기록은
`test_post_commit_ledger.py`, 원장 파일의 잠금과 읽기는 `test_session_commit_ledger.py` 가 본다.
"""
from __future__ import annotations

from pathlib import Path

import pytest
from post_commit_support import (  # noqa: F401 — repo · empty · no_wait · _plain_env 는 pytest 장치
    _brought,
    _command_hook,
    empty,
    _everything,
    _git,
    _head,
    _made,
    no_wait,
    OTHER,
    _other_branch_commit,
    _plain_env,
    prh,
    repo,
    rgcl,
    scl,
    SID,
    _start_topic,
    _top_line,
    _write_commit,
)


@pytest.mark.parametrize("know_pre_head", [True, False])
def test_row6_clean_merge_is_recorded_by_the_command_hook(repo, know_pre_head) -> None:
    theirs = _other_branch_commit(repo, "a.txt", "남의 글")
    mine = _write_commit(repo, "mine.txt")
    before = _head(repo)
    _git(repo, "merge", "-q", "--no-edit", "side")
    assert "Merge made by" in _top_line(repo)
    merged = _head(repo)
    assert merged not in _everything(repo)  # git 이 post-commit 을 부르지 않는다
    assert _command_hook(repo, repo, "git merge --no-edit side", before if know_pre_head else None)
    assert (_made(repo), _brought(repo)) == ([mine, merged], [])
    assert _made(repo, OTHER) == [theirs]


# --------------------------------------------------------------------------- #
# 명령 뒤 훅과 나누기 — 두 번 적거나 칸을 바꿔 적지 않는다
# --------------------------------------------------------------------------- #
def test_fast_forward_cherry_pick_is_still_recorded_by_the_command_hook(repo) -> None:
    """`cherry-pick --ff` 도 git 이 post-commit 을 부르지 않는다(설계서 표에 없던 것)."""
    theirs = _other_branch_commit(repo, "a.txt", "남의 글")
    before = _head(repo)
    _git(repo, "cherry-pick", "--ff", theirs)
    assert _top_line(repo) == "cherry-pick: fast-forward"
    assert _brought(repo) == []
    assert _command_hook(repo, repo, f"git cherry-pick --ff {theirs}", before)
    assert (_made(repo), _brought(repo)) == ([], [theirs])


def test_command_hook_adds_nothing_after_post_commit(repo) -> None:
    """커밋 · 되돌리기 · 들여오기를 한 명령으로 묶어도 한 번씩, 제 칸에만 적힌다."""
    theirs = _other_branch_commit(repo, "a.txt", "남의 글")
    before = _head(repo)
    mine = _write_commit(repo, "mine.txt")
    _git(repo, "revert", "--no-edit", "HEAD")
    reverted = _head(repo)
    _git(repo, "cherry-pick", theirs)
    picked = _head(repo)
    ledger = scl.load_ledger(str(repo))
    command = f"git commit -m x && git revert --no-edit HEAD && git cherry-pick {theirs}"
    for pre_head in (before, None):
        assert not _command_hook(repo, repo, command, pre_head, output="1 file changed")
    assert scl.load_ledger(str(repo)) == ledger
    assert (_made(repo), _brought(repo)) == ([mine, reverted], [picked])


def test_commit_by_another_session_during_my_command_is_not_mine(repo) -> None:
    """내 명령이 도는 사이 같은 폴더에서 남이 한 커밋을 내 것으로 적지 않는다."""
    before = _head(repo)
    mine = _write_commit(repo, "mine.txt")
    theirs = _write_commit(repo, "theirs.txt", sid=OTHER)
    _command_hook(repo, repo, "git commit -m mine && sleep 60", before)
    assert _made(repo) == [mine]
    assert _made(repo, OTHER) == [theirs]


@pytest.mark.parametrize("broken", ["hook-missing", "script-missing", "someone-elses-hook"])
def test_command_hook_records_everything_when_post_commit_is_not_working(repo, broken) -> None:
    """훅이 없거나, 부를 스크립트가 없거나, 남의 훅이면 예전처럼 명령 뒤 훅이 모두 적는다."""
    hook = prh.hook_path(repo, "post-commit")
    if broken == "script-missing":
        (repo / "tools" / "harness" / "record_post_commit.py").unlink()
    else:
        hook.unlink()
        if broken == "someone-elses-hook":
            hook.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8", newline="\n")
            hook.chmod(0o755)
    before = _head(repo)
    sha = _write_commit(repo, "a.txt")
    assert _made(repo) == []
    assert _command_hook(repo, repo, "git commit -m a", before)
    assert _made(repo) == [sha]


# --------------------------------------------------------------------------- #
# `post-commit` 이 적지 못한 커밋은 명령 뒤 훅이 메운다
# --------------------------------------------------------------------------- #


def _forget(root: Path, sha: str) -> None:
    """원장 한 벌에서 번호 하나를 지운다(그쪽에만 적지 못한 상황)."""
    data = scl.load_ledger(str(root))
    for entry in data["sessions"].values():
        for field in ("shas", "imported"):
            entry[field] = [known for known in entry.get(field) or [] if known != sha]
    scl.save_ledger(str(root), data)


@pytest.mark.parametrize("broken", ["no-python", "script-fails", "hooks-path-elsewhere"])
def test_command_hook_fills_what_post_commit_could_not_write(repo, broken, no_wait) -> None:
    """훅은 깔려 있는데 적지 못했다. 파이썬이 없거나, 스크립트가 실패하거나, git 이 다른 폴더의 훅을 본다."""
    hook = prh.hook_path(repo, "post-commit")
    if broken == "no-python":
        text = hook.read_text(encoding="utf-8")
        assert text.count('\npython "') == 1
        hook.write_text(text.replace('\npython "', '\nno-such-python "'), encoding="utf-8", newline="\n")
    elif broken == "script-fails":
        (repo / "tools" / "harness" / "record_post_commit.py").write_text("raise SystemExit(3)\n", encoding="utf-8")
    else:
        _git(repo, "config", "core.hooksPath", str(repo.parent / "other-hooks"))
    assert prh.post_commit_installed(repo)
    before = _head(repo)
    first, second = _write_commit(repo, "a.txt"), _write_commit(repo, "b.txt")
    assert _everything(repo) == set()
    assert _command_hook(repo, repo, "git commit -m a && git commit -m b", before)
    assert (_made(repo), _brought(repo)) == ([first, second], [])
    assert 0 < sum(no_wait) <= 1


def test_command_hook_fills_a_worktree_commit_in_both_ledgers(repo, tmp_path, no_wait) -> None:
    wt = tmp_path / "wt"
    _git(repo, "worktree", "add", "-q", "-b", "wt", str(wt))
    before = _head(wt)
    sha = _write_commit(wt, "a.txt", sid=None)
    assert _command_hook(wt, repo, "git commit -m a", before)
    assert _made(wt) == [sha] and _made(repo) == [sha]
    assert scl._same_dir(scl.made_in(str(repo), SID)[sha], str(wt))


@pytest.mark.parametrize("field", ["shas", "imported"])
@pytest.mark.parametrize("missing", ["folder", "main"])
def test_command_hook_fills_the_ledger_that_lacks_my_commit(repo, tmp_path, no_wait, missing, field) -> None:
    """한쪽 원장에만 있는 내 커밋은 다른 쪽에도 같은 칸으로 적는다. 이미 내 것인 줄 아니 기다리지 않는다."""
    wt = tmp_path / "wt"
    _git(repo, "worktree", "add", "-q", "-b", "wt", str(wt))
    theirs = _other_branch_commit(repo, "side.txt", "남의 글")
    before = _head(wt)
    if field == "shas":
        sha, command, read = _write_commit(wt, "a.txt"), "git commit -m a", _made
    else:
        _git(wt, "cherry-pick", theirs)
        sha, command, read = _head(wt), "git cherry-pick side", _brought
    _forget(wt if missing == "folder" else repo, sha)
    assert _command_hook(wt, repo, command, before)
    assert read(wt) == [sha] and read(repo) == [sha]
    assert no_wait == []


@pytest.mark.parametrize("ledger", ["folder", "main"])
@pytest.mark.parametrize("field", ["shas", "imported"])
def test_command_hook_skips_a_commit_recorded_as_someone_elses(repo, tmp_path, no_wait, ledger, field) -> None:
    """내 명령이 도는 사이 남이 만들거나 들여온 커밋은, 원장 한쪽에만 남의 것으로 적혀 있어도 건너뛴다."""
    wt = tmp_path / "wt"
    _git(repo, "worktree", "add", "-q", "-b", "wt", str(wt))
    before = _head(wt)
    mine = _write_commit(wt, "mine.txt")
    theirs = _write_commit(wt, "theirs.txt", sid=None)
    append = scl.append_commit if field == "shas" else scl.append_imported
    append(str(wt if ledger == "folder" else repo), OTHER, theirs)
    assert not _command_hook(wt, repo, "git commit -m mine && sleep 60", before)
    assert _made(wt) == [mine] and _made(repo) == [mine]
    assert _brought(wt) == [] and _brought(repo) == []
    assert no_wait == []


def test_command_hook_waits_for_a_slow_hook_of_another_window(repo, monkeypatch) -> None:
    """남의 `post-commit` 이 아직 적는 중이면 잠깐 기다렸다가 남의 것으로 알아본다."""
    before = _head(repo)
    mine = _write_commit(repo, "mine.txt")
    theirs = _write_commit(repo, "theirs.txt", sid=None)
    waits: list[float] = []

    def sleep(seconds: float) -> None:
        waits.append(seconds)
        if len(waits) == 2:
            scl.append_commit(str(repo), OTHER, theirs)

    monkeypatch.setattr(rgcl.time, "sleep", sleep)
    assert not _command_hook(repo, repo, "git commit -m mine && sleep 60", before)
    assert (_made(repo), _made(repo, OTHER)) == ([mine], [theirs])
    assert len(waits) == 2


@pytest.mark.parametrize("command", ["git commit -m mine", "git cherry-pick side", "git revert HEAD", "git merge side"])
def test_command_hook_does_not_wait_when_nothing_is_missing(repo, no_wait, command) -> None:
    """평소에는 이미 적혀 있으니 기다리지 않는다. 부딪히지 않은 merge 는 원래 안 적히는 것이라 기다릴 까닭이 없다."""
    _other_branch_commit(repo, "side.txt", "남의 글")
    mine = _write_commit(repo, "a.txt")
    before = _head(repo)
    if "commit" in command:
        _write_commit(repo, "mine.txt")
    else:
        _git(repo, *command.split()[1:], "--no-edit") if "cherry" not in command else _git(repo, *command.split()[1:])
    _command_hook(repo, repo, command, before)
    assert no_wait == []
    assert {mine, _head(repo)} <= {*_made(repo), *_brought(repo)}


def test_command_hook_fills_an_amend_under_someone_elses_post_rewrite(repo, no_wait) -> None:
    """남의 `post-rewrite` 가 깔려 있으면 고친 커밋을 이어 줄 것이 없다. 명령 뒤 훅이 적는다."""
    prh.hook_path(repo).write_text("#!/bin/sh\nexit 0\n", encoding="utf-8", newline="\n")
    old = _write_commit(repo, "a.txt")
    _git(repo, "commit", "-q", "--amend", "-m", "고친 글")
    new = _head(repo)
    assert new not in _everything(repo)
    assert _command_hook(repo, repo, "git commit --amend -m 고친글", old)
    assert _made(repo) == [old, new]


def test_command_hook_leaves_amends_of_someone_elses_commit_alone(repo, no_wait) -> None:
    """남의 커밋을 한 명령에서 두 번 고쳐도 내 것이 되지 않는다."""
    old = _write_commit(repo, "a.txt", sid=OTHER)
    for text in ("한 번", "두 번"):
        _git(repo, "commit", "-q", "--amend", "-m", text)
    assert not _command_hook(repo, repo, "git commit --amend -m 1 && git commit --amend -m 2", old)
    assert _made(repo) == [] and _everything(repo) == {old}


@pytest.mark.parametrize("owner", [SID, OTHER])
@pytest.mark.parametrize("seen_from", ["before-rebase", "stopped"])
def test_command_hook_never_records_a_commit_made_during_a_rebase(repo, no_wait, owner, seen_from) -> None:
    """멈춘 rebase 를 `git commit` 으로 풀면 HEAD 기록에는 `commit:` 으로 남는다. rebase 가 앞 명령에서 시작했어도 뺀다."""
    _start_topic(repo, owner)
    _write_commit(repo, "a.txt", "본가지 글", sid=None)
    _git(repo, "checkout", "-q", "topic")
    before = _head(repo)
    assert _git(repo, "rebase", "deploy", check=False).returncode != 0
    if seen_from == "stopped":
        before = _head(repo)
    (repo / "a.txt").write_text("합친 글", encoding="utf-8")
    _git(repo, "add", "a.txt")
    _git(repo, "commit", "-q", "--no-edit")
    byhand = _head(repo)
    ledger = scl.load_ledger(str(repo))
    assert not _command_hook(repo, repo, "git commit --no-edit", before)
    assert scl.load_ledger(str(repo)) == ledger and byhand not in _everything(repo)
    _git(repo, "rebase", "--continue")
    after = _write_commit(repo, "after.txt", sid=None, age=0)  # rebase 가 끝난 뒤의 커밋은 다시 적는다
    ledger = scl.load_ledger(str(repo))
    assert _command_hook(repo, repo, "git commit --no-edit && git rebase --continue && git commit -m x", before)
    assert _made(repo) == [*(ledger["sessions"].get(SID) or {}).get("shas", []), after]


def test_command_hook_records_a_commit_after_a_forgotten_rebase(repo, no_wait) -> None:
    """멈춘 rebase 를 잊고 다른 가지로 옮겨 커밋하면 `post-commit` 은 rebase 중인 줄 안다. 명령 뒤 훅이 적는다."""
    _start_topic(repo, SID)
    _write_commit(repo, "a.txt", "본가지 글", sid=None)
    _git(repo, "checkout", "-q", "topic")
    assert _git(repo, "rebase", "deploy", check=False).returncode != 0
    _git(repo, "checkout", "-q", "-f", "deploy")
    before = _head(repo)
    sha = _write_commit(repo, "b.txt")
    assert (repo / ".git" / "rebase-merge").is_dir() and sha not in _everything(repo)
    assert _command_hook(repo, repo, "git commit -m b", before)
    assert sha in _made(repo)


@pytest.mark.parametrize("finish", ["git merge --continue", "git revert --continue", "git commit --no-edit"])
def test_command_hook_fills_a_finished_conflict_in_the_right_field(repo, no_wait, finish) -> None:
    """부딪힌 merge · revert · cherry-pick 을 끝낸 커밋도 `post-commit` 과 같은 칸에 메운다."""
    _other_branch_commit(repo, "a.txt", "남의 글")
    first = _write_commit(repo, "a.txt", "내 글")
    second = _write_commit(repo, "a.txt", "다시 쓴 내 글")
    start = {"git merge --continue": ["merge", "side"], "git revert --continue": ["revert", first],
             "git commit --no-edit": ["cherry-pick", "side"]}[finish]
    assert _git(repo, *start, check=False).returncode != 0
    (repo / "a.txt").write_text("합친 글", encoding="utf-8")
    _git(repo, "add", "a.txt")
    before = _head(repo)
    _git(repo, *finish.split()[1:], sid=None)
    sha = _head(repo)
    assert sha not in _everything(repo)
    assert _command_hook(repo, repo, finish, before)
    picked = "cherry-pick" in start
    assert (_made(repo), _brought(repo)) == ([first, second, *([] if picked else [sha])], [sha] if picked else [])


@pytest.mark.parametrize("pre_head", [None, "f" * 40])
def test_command_hook_does_not_guess_without_a_known_start(repo, no_wait, pre_head) -> None:
    """명령 전 HEAD 를 모르면(기록이 없거나 HEAD 기록에 없으면) 어림으로 적지 않는다."""
    _write_commit(repo, "a.txt", sid=None, age=0)
    assert not _command_hook(repo, repo, "git commit -m a", pre_head, output="1 file changed")
    assert _everything(repo) == set() and no_wait == []


def test_without_the_hook_someone_elses_recorded_commit_is_skipped_too(repo, no_wait) -> None:
    """`post-commit` 이 안 깔린 저장소에서도 이미 남의 것으로 적힌 커밋은 내 것으로 적지 않는다."""
    prh.hook_path(repo, "post-commit").unlink()
    before = _head(repo)
    mine, theirs = _write_commit(repo, "mine.txt"), _write_commit(repo, "theirs.txt", sid=OTHER)
    scl.append_commit(str(repo), OTHER, theirs)
    assert _command_hook(repo, repo, "git commit -m mine && sleep 60", before)
    assert (_made(repo), _made(repo, OTHER)) == ([mine], [theirs])
    assert no_wait == []
