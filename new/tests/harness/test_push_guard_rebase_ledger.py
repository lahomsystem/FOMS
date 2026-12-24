"""직접 만든 작업 폴더에서 rebase 한 뒤 push 해도 묻지 않는가(설계서 2026-12-08 push-guard-rebase-ledger F1 · F2).

12-08 에 일어난 일을 임시 저장소로 그대로 되짚는다: 메인에서 커밋하고 원장에 적은 뒤, `git worktree add --detach` 로
만든 폴더(이름이 `foms-s-` 가 아니다)에서 `git rebase origin/deploy` 를 하고 push 판정을 본다. post-rewrite 훅은
진짜로 깔아서 돌린다.

되돌리면 실패: 그 폴더에서 원장을 못 찾아 "레저 없음"으로 물음 · rebase 뒤 새 번호가 어느 원장에도 안 적힘.
그대로여야 하는 것: 남의 세션 커밋이 끼면 묻는다 · 어느 원장에도 이 세션 기록이 없으면 "레저 없음"으로 묻는다.
"""
from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
HARNESS = REPO_ROOT / "tools" / "harness"
SID = "sess-rebase-ledger"
OTHER_SID = "sess-somebody-else"
ME = ("-c", "user.email=t@t", "-c", "user.name=t", "-c", "commit.gpgsign=false")


def _load(name: str, path: Path):
    if str(HARNESS) not in sys.path:
        sys.path.insert(0, str(HARNESS))
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


GUARD = _load("guard_policy_rebase_ledger_ut", HARNESS / "guard_policy.py")
LEDGER = _load("session_commit_ledger_rebase_ledger_ut", HARNESS / "session_commit_ledger.py")


def _git(cwd: Path, *args: str) -> str:
    done = subprocess.run(["git", *ME, *args], cwd=cwd, check=True, capture_output=True, text=True, encoding="utf-8")
    return done.stdout.strip()


def _commit(repo: Path, name: str) -> str:
    (repo / name).write_text(name + "\n", encoding="utf-8")
    _git(repo, "add", name)
    _git(repo, "commit", "-q", "-m", name)
    return _git(repo, "rev-parse", "HEAD")


def _install_hook(main: Path) -> None:
    """worktree 도구가 까는 것과 같은 꼴의 post-rewrite 훅(부르는 파일은 이 저장소의 진짜 스크립트)."""
    hook = main / ".git" / "hooks" / "post-rewrite"
    hook.parent.mkdir(parents=True, exist_ok=True)
    script = (HARNESS / "record_rewrite_ledger.py").as_posix()
    hook.write_text(f'#!/bin/sh\npython "{script}" "$@" || exit 0\n', encoding="utf-8", newline="\n")
    os.chmod(hook, 0o755)  # 리눅스에서는 실행 권한이 없으면 git 이 훅을 무시한다(session_worktree.py 와 같은 방식)


@pytest.fixture
def repos(tmp_path: Path) -> dict[str, Path]:
    """원격(bare) + 메인 클론 + 다른 클론(원격을 앞서게 하는 용도). 메인에는 원장이 있고 훅이 깔려 있다."""
    bare, main, other = tmp_path / "origin.git", tmp_path / "main", tmp_path / "other"
    _git(tmp_path, "init", "-q", "--bare", str(bare))
    _git(tmp_path, "clone", "-q", str(bare), str(main))
    _git(main, "checkout", "-q", "-b", "deploy")
    _commit(main, "base.txt")
    _git(main, "push", "-q", "-u", "origin", "deploy")
    _git(tmp_path, "clone", "-q", "-b", "deploy", str(bare), str(other))
    _install_hook(main)
    return {"tmp": tmp_path, "main": main, "other": other}


def _advance_origin(repos: dict[str, Path]) -> str:
    """다른 창이 deploy 에 커밋을 올렸다 — 내 쪽은 받아 와서 rebase 가 필요하게 된다."""
    sha = _commit(repos["other"], "upstream.txt")
    _git(repos["other"], "push", "-q", "origin", "deploy")
    _git(repos["main"], "fetch", "-q", "origin")
    return sha


def _add_folder(repos: dict[str, Path], name: str = "foms-clean-wa") -> Path:
    """12-08 처럼 도구를 거치지 않고 직접 만든 폴더(이름이 foms-s- 로 시작하지 않는다)."""
    folder = repos["tmp"] / name
    _git(repos["main"], "worktree", "add", "-q", "--detach", str(folder), "HEAD")
    return folder


def _push_verdict(repos: dict[str, Path], folder: Path) -> tuple[str, str]:
    return GUARD.classify_command(
        "git push origin HEAD:deploy", project_root=str(repos["main"]), session_id=SID, cwd=str(folder)
    )


def test_main_commit_then_rebase_in_hand_made_folder_passes(repos) -> None:
    """12-08 되짚기 — 메인 커밋 → 직접 만든 폴더 → rebase → push 판정이 묻지 않는다."""
    mine = _commit(repos["main"], "mine.txt")
    LEDGER.append_commit(str(repos["main"]), SID, mine)
    _advance_origin(repos)
    folder = _add_folder(repos)
    assert _push_verdict(repos, folder) == ("allow", "")  # rebase 전: 읽는 쪽(F1)

    _git(folder, "rebase", "-q", "origin/deploy")
    rebased = _git(folder, "rev-parse", "HEAD")
    assert rebased != mine
    assert LEDGER.sha_in_list(rebased, LEDGER.session_shas(str(repos["main"]), SID))  # 이어 적는 쪽(F2)
    assert _push_verdict(repos, folder) == ("allow", "")  # rebase 뒤


def test_other_session_commit_in_main_ledger_still_asks(repos) -> None:
    """대조 — 메인 원장에 다른 세션 id 로 적힌 커밋이 섞여 있으면 여전히 묻는다."""
    theirs = _commit(repos["main"], "theirs.txt")
    LEDGER.append_commit(str(repos["main"]), OTHER_SID, theirs)
    mine = _commit(repos["main"], "mine.txt")
    LEDGER.append_commit(str(repos["main"]), SID, mine)
    folder = _add_folder(repos)
    decision, label = _push_verdict(repos, folder)
    assert decision == "ask" and "타 세션" in label and theirs[:8] in label


def test_other_session_commit_survives_rebase_and_still_asks(repos) -> None:
    """대조 — rebase 뒤에도 남의 커밋은 남의 것으로 이어 적혀서 묻는다."""
    theirs = _commit(repos["main"], "theirs.txt")
    LEDGER.append_commit(str(repos["main"]), OTHER_SID, theirs)
    mine = _commit(repos["main"], "mine.txt")
    LEDGER.append_commit(str(repos["main"]), SID, mine)
    _advance_origin(repos)
    folder = _add_folder(repos)
    _git(folder, "rebase", "-q", "origin/deploy")
    decision, label = _push_verdict(repos, folder)
    assert decision == "ask" and "타 세션" in label
    rebased_theirs = _git(folder, "rev-parse", "HEAD~1")
    assert LEDGER.sha_in_list(rebased_theirs, LEDGER.session_shas(str(repos["main"]), OTHER_SID))
    assert not LEDGER.sha_in_list(rebased_theirs, LEDGER.session_shas(str(repos["main"]), SID))


def test_no_record_of_this_session_anywhere_asks_ledger_missing(repos) -> None:
    """대조 — 어느 원장에도 이 세션 기록이 없으면 지금처럼 "레저 없음"으로 묻는다."""
    _commit(repos["main"], "unrecorded.txt")
    folder = _add_folder(repos)
    decision, label = _push_verdict(repos, folder)
    assert decision == "ask" and "레저 없음" in label


def test_imported_commit_in_main_ledger_passes_from_hand_made_folder(repos) -> None:
    """들여온(cherry-pick) 커밋도 같은 세션 id 면 이 세션 몫이다."""
    brought = _commit(repos["main"], "brought.txt")
    LEDGER.append_imported(str(repos["main"]), SID, brought)
    folder = _add_folder(repos)
    assert _push_verdict(repos, folder) == ("allow", "")


def _session_folder(repos: dict[str, Path]) -> Path:
    folder = repos["tmp"] / "foms-s-x"
    _git(repos["main"], "worktree", "add", "-q", "-b", "session/x", str(folder), "origin/deploy")
    return folder


def test_session_folder_own_commit_plus_imported_commit_passes(repos) -> None:
    """`foms-s-*` 폴더 — 그 폴더에서 만든 커밋 + 이 세션이 메인 원장에 들여온 것으로 적은 커밋이 같이 있어도 통과한다."""
    brought = _commit(repos["main"], "brought.txt")
    LEDGER.append_imported(str(repos["main"]), SID, brought)
    folder = _session_folder(repos)
    _git(folder, "merge", "-q", "--ff-only", brought)  # cherry-pick 은 초가 넘어가면 SHA 가 바뀌어 흔들린다
    made = _commit(folder, "made.txt")
    LEDGER.append_commit(str(folder), SID, made)
    assert _push_verdict(repos, folder) == ("allow", "")


def test_session_folder_commit_in_no_ledger_is_still_foreign(repos) -> None:
    """대조 — `foms-s-*` 폴더에서 어느 원장에도 없는 커밋은 여전히 "ledger 밖 커밋"으로 묻는다."""
    folder = _session_folder(repos)
    made = _commit(folder, "made.txt")
    LEDGER.append_commit(str(folder), SID, made)
    _commit(folder, "stray.txt")
    decision, label = _push_verdict(repos, folder)
    assert decision == "ask" and "ledger 밖" in label


def test_session_folder_commit_of_other_session_in_main_ledger_is_still_foreign(repos) -> None:
    """대조 — 메인 원장에 다른 세션 id 로 들여온 것으로 적힌 커밋은 이 세션 몫이 아니다."""
    theirs = _commit(repos["main"], "theirs.txt")
    LEDGER.append_imported(str(repos["main"]), OTHER_SID, theirs)
    folder = _session_folder(repos)
    _git(folder, "cherry-pick", theirs)
    made = _commit(folder, "made.txt")
    LEDGER.append_commit(str(folder), SID, made)
    decision, label = _push_verdict(repos, folder)
    assert decision == "ask" and "ledger 밖" in label
