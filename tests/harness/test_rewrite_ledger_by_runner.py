"""고쳐 쓴 커밋의 주인을 "누가 돌렸나 · 내용이 같은가"로 적는지(설계서 2026-12-09 F2, 7절 7~9).

되돌리면 실패: 남이 amend 한 내 커밋이 내 원장에 이어 적혀 남의 파일이 묻지 않고 같이 올라감 · 남이 충돌을 다르게 풀어
rebase 한 커밋이 내 것으로 적힘 · 번호만 바뀐 깨끗한 rebase 가 "내용이 달라졌다"로 읽혀 내 커밋이 막힘(두 줄 옆이 바뀐 경우 포함).
임시 git 저장소에 진짜 post-rewrite 훅을 깔고 `CLAUDE_CODE_SESSION_ID` 를 바꿔 가며 진짜 git 으로 돈다. 진짜 push 는 하지 않는다.
"""
from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
from pathlib import Path

import pytest

HARNESS = Path(__file__).resolve().parents[2] / "tools" / "harness"
A, B = "sess-A", "sess-B"
ENV_NAME = "CLAUDE_CODE_SESSION_ID"


def _load(name: str, path: Path):
    if str(HARNESS) not in sys.path:
        sys.path.insert(0, str(HARNESS))
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


GUARD = _load("guard_policy_rewrite_runner_ut", HARNESS / "guard_policy.py")
LEDGER = _load("session_commit_ledger_rewrite_runner_ut", HARNESS / "session_commit_ledger.py")
RRL = _load("record_rewrite_ledger_runner_ut", HARNESS / "record_rewrite_ledger.py")
RECORD = _load("record_git_commit_ledger_rewrite_runner_ut", HARNESS / "record_git_commit_ledger.py")
LINES = "".join(f"line{n}\n" for n in range(1, 11))


def _git(cwd: Path, *args: str, who: str | None = None) -> str:
    env = {k: v for k, v in os.environ.items() if k != ENV_NAME}
    if who:
        env[ENV_NAME] = who
    done = subprocess.run(
        ["git", "-c", "user.email=t@t", "-c", "user.name=t", "-c", "commit.gpgsign=false",
         "-c", "core.editor=true", *args],
        cwd=cwd, capture_output=True, text=True, encoding="utf-8", env=env,
    )
    assert done.returncode == 0, (args, done.stdout, done.stderr)
    return done.stdout.strip()


def _write_commit(repo: Path, name: str, text: str, who: str | None = None) -> str:
    (repo / name).write_text(text, encoding="utf-8")
    _git(repo, "add", name)
    _git(repo, "commit", "-q", "-m", f"edit {name}")
    return _git(repo, "rev-parse", "HEAD")


@pytest.fixture
def repos(tmp_path: Path) -> dict[str, Path]:
    """원격 + 메인 클론(원장과 post-rewrite 훅 있음) + 원격을 앞서게 하는 다른 클론. 공통 파일 `f.txt` 열 줄."""
    bare, main, other = tmp_path / "origin.git", tmp_path / "main", tmp_path / "other"
    _git(tmp_path, "init", "-q", "--bare", str(bare))
    _git(tmp_path, "clone", "-q", str(bare), str(main))
    _git(main, "checkout", "-q", "-b", "deploy")
    _write_commit(main, "f.txt", LINES)
    _git(main, "push", "-q", "-u", "origin", "deploy")
    _git(tmp_path, "clone", "-q", "-b", "deploy", str(bare), str(other))
    hook = main / ".git" / "hooks" / "post-rewrite"
    hook.parent.mkdir(parents=True, exist_ok=True)
    script = (HARNESS / "record_rewrite_ledger.py").as_posix()
    hook.write_text(f'#!/bin/sh\npython "{script}" "$@" || exit 0\n', encoding="utf-8", newline="\n")
    os.chmod(hook, 0o755)
    return {"main": main, "other": other}


def _upstream(repos: dict[str, Path], name: str, text: str) -> None:
    """다른 창이 deploy 에 커밋을 올렸다 — main 은 받아 오기만 한다."""
    _write_commit(repos["other"], name, text)
    _git(repos["other"], "push", "-q", "origin", "deploy")
    _git(repos["main"], "fetch", "-q", "origin")


def _mine(repos: dict[str, Path], name: str, text: str, sid: str = A) -> str:
    sha = _write_commit(repos["main"], name, text)
    LEDGER.append_commit(str(repos["main"]), sid, sha)
    return sha


def _owned(repos: dict[str, Path], sid: str, field: str = "shas") -> list[str]:
    main = str(repos["main"])
    return LEDGER.session_shas(main, sid) if field == "shas" else LEDGER.session_imported_shas(main, sid)


def _head(repos: dict[str, Path]) -> str:
    return _git(repos["main"], "rev-parse", "HEAD")


def _verdict(repos: dict[str, Path], sid: str) -> str:
    return GUARD.classify_command(
        "git push origin HEAD:deploy", project_root=str(repos["main"]), session_id=sid, cwd=str(repos["main"])
    )[0]


def _log(repos: dict[str, Path]) -> str:
    path = repos["main"] / RRL.REWRITE_LOG
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def test_amend_by_owner_is_carried(repos) -> None:
    old = _mine(repos, "a.txt", "a\n")
    (repos["main"] / "a2.txt").write_text("a2\n", encoding="utf-8")
    _git(repos["main"], "add", "a2.txt")
    _git(repos["main"], "commit", "-q", "--amend", "--no-edit", who=A)
    assert _head(repos) != old and LEDGER.sha_in_list(_head(repos), _owned(repos, A))
    assert _verdict(repos, A) == "allow"


def test_amend_by_other_session_is_nobodys_and_both_ask(repos) -> None:
    old = _mine(repos, "a.txt", "a\n")
    (repos["main"] / "b-only.txt").write_text("b\n", encoding="utf-8")
    _git(repos["main"], "add", "b-only.txt")
    _git(repos["main"], "commit", "-q", "--amend", "--no-edit", who=B)
    new = _head(repos)
    assert new != old
    assert not LEDGER.sha_in_list(new, _owned(repos, A)) and not LEDGER.sha_in_list(new, _owned(repos, B))
    log = _log(repos)
    assert "[skip]" in log and new[:10] in log and old[:10] in log and B in log and A in log
    assert _verdict(repos, A) == "ask" and _verdict(repos, B) == "ask"


def test_amend_by_other_session_is_not_written_by_commit_hook_either(repos) -> None:
    old = _mine(repos, "a.txt", "a\n")
    main = str(repos["main"])
    _git(repos["main"], "commit", "-q", "--amend", "-m", "reworded", who=B)
    assert RECORD.record_head_commit(main, B, "git commit --amend -m reworded", "", main_root=main, pre_head=old) is False
    assert not LEDGER.sha_in_list(_head(repos), _owned(repos, B))


def test_amend_by_owner_commit_hook_writes_same_field(repos) -> None:
    old = _mine(repos, "a.txt", "a\n")
    main = str(repos["main"])
    _git(repos["main"], "commit", "-q", "--amend", "-m", "reworded", who=A)
    assert RECORD.record_head_commit(main, A, "git commit --amend -m reworded", "", main_root=main, pre_head=old)
    assert LEDGER.sha_in_list(_head(repos), _owned(repos, A))


def test_amend_without_session_variable_is_not_carried(repos) -> None:
    _mine(repos, "a.txt", "a\n")
    _git(repos["main"], "commit", "-q", "--amend", "-m", "reworded")
    assert not LEDGER.sha_in_list(_head(repos), _owned(repos, A))
    assert "[skip]" in _log(repos) and "모름" in _log(repos)


def test_clean_rebase_by_other_session_is_carried_back_to_owner(repos) -> None:
    mine = _mine(repos, "a.txt", "a\n")
    _upstream(repos, "u.txt", "u\n")
    _git(repos["main"], "rebase", "-q", "origin/deploy", who=B)
    assert _head(repos) != mine and LEDGER.sha_in_list(_head(repos), _owned(repos, A))
    assert not LEDGER.sha_in_list(_head(repos), _owned(repos, B))
    assert _verdict(repos, A) == "allow"


def test_rebase_over_change_two_lines_away_is_still_same_content(repos) -> None:
    """대조 — 내 커밋은 2째 줄, 위쪽에서 온 변경은 4째 줄. 주변 세 줄을 넣어 재면 달라 보이지만 -U0 으로는 같다."""
    mine = _mine(repos, "f.txt", LINES.replace("line2", "mine2"))
    _upstream(repos, "f.txt", LINES.replace("line4", "up4"))
    _git(repos["main"], "rebase", "-q", "origin/deploy", who=B)
    assert _head(repos) != mine and LEDGER.sha_in_list(_head(repos), _owned(repos, A))
    assert _verdict(repos, A) == "allow"


def _conflicting_rebase(repos: dict[str, Path], who: str | None, resolved: str) -> str:
    mine = _mine(repos, "f.txt", LINES.replace("line2", "mine2"))
    _upstream(repos, "f.txt", LINES.replace("line2", "theirs2"))
    done = subprocess.run(
        ["git", "rebase", "origin/deploy"], cwd=repos["main"], capture_output=True, text=True,
        env={**{k: v for k, v in os.environ.items() if k != ENV_NAME}, **({ENV_NAME: who} if who else {})},
    )
    assert done.returncode != 0
    (repos["main"] / "f.txt").write_text(LINES.replace("line2", resolved), encoding="utf-8")
    _git(repos["main"], "add", "f.txt")
    _git(repos["main"], "rebase", "--continue", who=who)
    return mine


def test_conflict_resolved_differently_by_other_session_is_nobodys(repos) -> None:
    mine = _conflicting_rebase(repos, B, "b-way2")
    assert _head(repos) != mine
    assert not LEDGER.sha_in_list(_head(repos), _owned(repos, A))
    assert not LEDGER.sha_in_list(_head(repos), _owned(repos, B))
    assert "[skip]" in _log(repos) and _head(repos)[:10] in _log(repos)
    assert _verdict(repos, A) == "ask"


def test_conflict_resolved_by_owner_is_carried(repos) -> None:
    _conflicting_rebase(repos, A, "a-way2")
    assert LEDGER.sha_in_list(_head(repos), _owned(repos, A))
    assert _verdict(repos, A) == "allow"


def test_imported_commit_rebased_by_other_session_stays_imported(repos) -> None:
    sha = _write_commit(repos["main"], "a.txt", "a\n")
    LEDGER.append_imported(str(repos["main"]), A, sha)
    _upstream(repos, "u.txt", "u\n")
    _git(repos["main"], "rebase", "-q", "origin/deploy", who=B)
    assert LEDGER.sha_in_list(_head(repos), _owned(repos, A, "imported"))
    assert not LEDGER.sha_in_list(_head(repos), _owned(repos, A))


def test_squash_by_other_session_is_not_carried_but_by_owner_is(repos) -> None:
    first = _mine(repos, "a.txt", "a\n")
    second = _mine(repos, "b.txt", "b\n")
    lines = [f"{first} {'c' * 40}", f"{second} {'c' * 40}"]
    root = str(repos["main"])
    assert RRL.process_rewrite(root, lines, RRL.RewriteContext("rebase", B)) == 0
    assert not LEDGER.sha_in_list("c" * 40, _owned(repos, A))
    assert RRL.process_rewrite(root, lines, RRL.RewriteContext("rebase", A)) == 1
    assert LEDGER.sha_in_list("c" * 40, _owned(repos, A))


def test_hook_without_argument_follows_rebase_rule(repos) -> None:
    """옛 꼴(인자 없음): 변수가 없어도 내용이 같은 rebase 는 옛 주인에게, 달라지면 아무에게도 안 적는다."""
    assert RRL.context_from_env([], {}) == RRL.RewriteContext("rebase", None)
    assert RRL.context_from_env(["amend"], {ENV_NAME: " s "}) == RRL.RewriteContext("amend", "s")
    mine = _mine(repos, "a.txt", "a\n")
    _upstream(repos, "u.txt", "u\n")
    _git(repos["main"], "rebase", "-q", "origin/deploy")
    assert LEDGER.sha_in_list(_head(repos), _owned(repos, A))
    assert mine not in _head(repos)


def test_git_failure_counts_as_changed_and_is_not_carried(repos) -> None:
    """지문을 못 구하면(없는 번호) 달라졌다고 친다 — 묻는 쪽."""
    _mine(repos, "a.txt", "a\n")
    old = _head(repos)
    assert RRL.process_rewrite(str(repos["main"]), [f"{old} {'d' * 40}"], RRL.RewriteContext("rebase", B)) == 0
    assert not LEDGER.sha_in_list("d" * 40, _owned(repos, A))
