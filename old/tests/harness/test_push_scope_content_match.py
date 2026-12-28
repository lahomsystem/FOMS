"""rebase 뒤 새 번호가 원장에 안 적혔어도 "내용"으로 짝을 찾아 묻지 않는가(설계서 2026-12-08 push-guard-rebase-ledger F3).

post-rewrite 훅을 일부러 깔지 않은 임시 저장소에서 rebase 한다(훅이 안 돈 경우). 커밋 시각은 모두 환경변수로 고정해서
초 경계에 따라 번호나 시각이 흔들리지 않는다(글쓴 시각은 시험이 정하고, 커밋한 시각은 늘 같은 값).

되돌리면 실패: 짝이 있는데 묻는다.
통과하면 안 되는 쪽(설계서 5절 대조표): 다른 시각 · 공백만 다른 내용 · 달라진 내용 · 빈 커밋 · 병합 커밋 · 이미 원격에 있는 짝 ·
한 원장 커밋으로 둘 · 다른 글쓴이 메일 · git 실패 · 시간 초과 · 한도 초과.
못 박아 두는 것: 남이 내 커밋을 그대로 옮긴 사본은 통과한다(남는 위험) · 그냥 통과하는 푸시는 patch-id 를 부르지 않는다.
"""
from __future__ import annotations

import importlib
import importlib.util
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
HARNESS = REPO_ROOT / "tools" / "harness"
SID = "sess-content-match"
T0 = 1796000000  # 시험이 쓰는 글쓴 시각(초)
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


GUARD = _load("guard_policy_content_match_ut", HARNESS / "guard_policy.py")
LEDGER = _load("session_commit_ledger_content_match_ut", HARNESS / "session_commit_ledger.py")
if str(HARNESS) not in sys.path:
    sys.path.insert(0, str(HARNESS))
CM = importlib.import_module("push_scope_content_match")  # deploy_push_scope 가 부르는 바로 그 모듈
SCOPE = importlib.import_module("deploy_push_scope")


def _env(at: int | None = None) -> dict[str, str]:
    env = dict(os.environ)
    env["GIT_COMMITTER_DATE"] = f"{T0 + 999} +0000"  # 커밋한 시각은 늘 같다 — 번호는 부모와 내용만 정한다
    if at is not None:
        env["GIT_AUTHOR_DATE"] = f"{at} +0000"
    return env


def _git(cwd: Path, *args: str, at: int | None = None, email: str = "t@t", stdin: str | None = None) -> str:
    ident = ("-c", f"user.email={email}", "-c", "user.name=t", "-c", "commit.gpgsign=false")
    done = subprocess.run(
        ["git", *ident, *args], cwd=cwd, check=True, capture_output=True, text=True, encoding="utf-8",
        env=_env(at), input=stdin,
    )
    return done.stdout.strip()


def _commit(repo: Path, name: str, body: str | None = None, at: int = T0, email: str = "t@t", msg: str = "") -> str:
    (repo / name).write_text(body if body is not None else name + "\n", encoding="utf-8")
    _git(repo, "add", name)
    _git(repo, "commit", "-q", "-m", msg or name, at=at, email=email)
    return _git(repo, "rev-parse", "HEAD")


@pytest.fixture
def repos(tmp_path: Path) -> dict[str, Path]:
    """원격(bare) + 메인 클론 + 다른 클론. post-rewrite 훅은 깔지 않는다(훅이 안 돈 경우)."""
    bare, main, other = tmp_path / "origin.git", tmp_path / "main", tmp_path / "other"
    _git(tmp_path, "init", "-q", "--bare", str(bare))
    _git(tmp_path, "clone", "-q", str(bare), str(main))
    _git(main, "checkout", "-q", "-b", "deploy")
    _commit(main, "base.txt", at=T0 - 5000)
    _git(main, "push", "-q", "-u", "origin", "deploy")
    _git(tmp_path, "clone", "-q", "-b", "deploy", str(bare), str(other))
    return {"tmp": tmp_path, "main": main, "other": other}


def _advance_origin(repos: dict[str, Path]) -> None:
    _commit(repos["other"], "upstream.txt", at=T0 - 4000)
    _git(repos["other"], "push", "-q", "origin", "deploy")
    _git(repos["main"], "fetch", "-q", "origin")


def _ledger(repos: dict[str, Path], sha: str, field: str = "shas") -> None:
    add = LEDGER.append_imported if field == "imported" else LEDGER.append_commit
    add(str(repos["main"]), SID, sha)


def _mine(repos: dict[str, Path], sha: str) -> list[str]:
    """이 세션 몫으로 적힌 번호 전부(만든 칸 + 들여온 칸)."""
    root = str(repos["main"])
    return [*LEDGER.session_shas(root, SID), *LEDGER.session_imported_shas(root, SID)]


def _verdict(repos: dict[str, Path], folder: Path | None = None) -> tuple[str, str]:
    return GUARD.classify_command(
        "git push origin HEAD:deploy", project_root=str(repos["main"]), session_id=SID,
        cwd=str(folder or repos["main"]),
    )


def _main_log(repos: dict[str, Path]) -> str:
    path = repos["main"] / "docs" / "harness" / "runtime" / "record_rewrite_ledger.log"
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def _old_on_side_branch(repos: dict[str, Path], name: str = "mine.txt", body: str | None = None, at: int = T0) -> str:
    """내 옛 커밋 — deploy 줄기 밖(가지)에 두고 원장에 적는다. rebase 되어 사라진 옛 번호를 흉내 낸다."""
    main = repos["main"]
    _git(main, "checkout", "-q", "-b", "old-side", "deploy")
    old = _commit(main, name, body, at=at)
    _ledger(repos, old)
    _git(main, "checkout", "-q", "deploy")
    return old


def _no_patch_id(monkeypatch) -> list[str]:
    """patch-id 를 부르면 기록한다."""
    calls: list[str] = []
    real = CM._patch_ids

    def spy(git, shas):
        calls.append("patch-id")
        return real(git, shas)

    monkeypatch.setattr(CM, "_patch_ids", spy)
    return calls


def test_rebase_without_hook_is_matched_by_content_and_recorded(repos) -> None:
    """12-08 되짚기에서 훅만 뺐다 — 직접 만든 폴더에서 rebase, 원장은 안 이어졌다 → 통과 + 원장 들여온 칸에 새 번호 + 기록 한 줄."""
    mine = _commit(repos["main"], "mine.txt")
    _ledger(repos, mine)
    _advance_origin(repos)
    folder = repos["tmp"] / "foms-clean-wa"
    _git(repos["main"], "worktree", "add", "-q", "--detach", str(folder), "HEAD")
    _git(folder, "rebase", "-q", "origin/deploy")
    rebased = _git(folder, "rev-parse", "HEAD")
    assert rebased != mine and not LEDGER.sha_in_list(rebased, _mine(repos, rebased))  # 훅이 안 돌아 원장은 그대로

    assert _verdict(repos, folder) == ("allow", "")
    assert LEDGER.sha_in_list(rebased, LEDGER.session_imported_shas(str(repos["main"]), SID))
    assert not LEDGER.sha_in_list(rebased, LEDGER.session_shas(str(repos["main"]), SID))  # 승격 도구가 보는 칸은 그대로
    log = _main_log(repos)
    assert "[match]" in log and rebased[:10] in log and mine[:10] in log and "foms-clean-wa" in log
    assert _verdict(repos, folder) == ("allow", "")  # 두 번째부터는 원장만으로 통과


def test_two_commits_rebased_both_matched_and_imported_stays_imported(repos) -> None:
    """옛 커밋이 만든 칸이든 들여온 칸이든 새 번호는 늘 들여온 칸에 적힌다(만든 커밋으로 올라서지 않는다 — 승격 판정 그대로)."""
    first = _commit(repos["main"], "first.txt", at=T0)
    second = _commit(repos["main"], "second.txt", at=T0 + 10)
    _ledger(repos, first)
    _ledger(repos, second, "imported")
    _advance_origin(repos)
    _git(repos["main"], "rebase", "-q", "origin/deploy")
    new_first, new_second = _git(repos["main"], "rev-parse", "HEAD~1"), _git(repos["main"], "rev-parse", "HEAD")
    assert _verdict(repos) == ("allow", "")
    assert LEDGER.sha_in_list(new_first, LEDGER.session_imported_shas(str(repos["main"]), SID))
    assert not LEDGER.sha_in_list(new_first, LEDGER.session_shas(str(repos["main"]), SID))
    assert LEDGER.sha_in_list(new_second, LEDGER.session_imported_shas(str(repos["main"]), SID))
    assert not LEDGER.sha_in_list(new_second, LEDGER.session_shas(str(repos["main"]), SID))


def test_same_content_different_author_time_asks(repos) -> None:
    """대조 — 남이 같은 줄을 따로 고친 커밋(내용만 같음, 글쓴 시각 다름)은 묻는다."""
    old = _old_on_side_branch(repos, at=T0)
    new = _commit(repos["main"], "mine.txt", at=T0 + 60)
    same_patch = lambda sha: _git(repos["main"], "show", sha).split("\n\n", 1)[1].split("diff", 1)[1].split("@@", 1)[1]  # noqa: E731
    assert same_patch(old) == same_patch(new)  # 내용(변경)은 같고
    assert _git(repos["main"], "log", "-1", "--format=%at", old) != _git(repos["main"], "log", "-1", "--format=%at", new)  # 시각은 다르다
    decision, label = _verdict(repos)
    assert decision == "ask" and "타 세션" in label
    assert not LEDGER.sha_in_list(new, _mine(repos, new)) and _main_log(repos) == ""


def test_different_author_email_asks(repos) -> None:
    """대조 — 내용 · 시각이 같아도 글쓴이 메일이 다르면 묻는다."""
    _old_on_side_branch(repos)
    _commit(repos["main"], "mine.txt", email="someone@else")
    assert _verdict(repos)[0] == "ask"


def test_whitespace_only_difference_asks_verbatim_not_stable(repos) -> None:
    """대조 — 공백만 다른 커밋(파이썬 들여쓰기는 뜻이 바뀐다)은 묻는다. `--stable` 은 같다고 하고 `--verbatim` 은 다르다고 한다."""
    old = _old_on_side_branch(repos, "code.py", "if x:\n    y = 1\n")
    new = _commit(repos["main"], "code.py", "if x:\n  y = 1\n")

    def pid(flag: str, sha: str) -> str:
        diff = _git(repos["main"], "diff-tree", "--root", "-p", sha)
        return _git(repos["main"], "patch-id", flag, stdin=diff + "\n").split()[0]

    assert pid("--stable", old) == pid("--stable", new)
    assert pid("--verbatim", old) != pid("--verbatim", new)
    assert _verdict(repos)[0] == "ask"


def test_changed_content_asks(repos) -> None:
    """대조 — 충돌을 풀다 내용이 달라진 커밋은 묻는다."""
    _old_on_side_branch(repos, "mine.txt", "one\n")
    _commit(repos["main"], "mine.txt", "one\ntwo\n")
    assert _verdict(repos)[0] == "ask"


def test_empty_commit_asks(repos) -> None:
    """대조 — 빈 커밋은 patch-id 가 비어 있어 짝이 아니다."""
    main = repos["main"]
    _git(main, "checkout", "-q", "-b", "old-side", "deploy")
    _git(main, "commit", "-q", "--allow-empty", "-m", "empty-old", at=T0)
    old = _git(main, "rev-parse", "HEAD")
    _ledger(repos, old)
    _git(main, "checkout", "-q", "deploy")
    _git(main, "commit", "-q", "--allow-empty", "-m", "empty-new", at=T0)
    new = _git(main, "rev-parse", "HEAD")
    diff = _git(main, "diff-tree", "--stdin", "-p", stdin=new + "\n")
    assert diff == ""  # 변경이 없어서 patch-id 도 비어 있다
    assert _git(main, "patch-id", "--verbatim", stdin=diff) == ""
    assert _verdict(repos)[0] == "ask"


def test_merge_commit_asks(repos) -> None:
    """대조 — 병합 커밋(부모 둘)은 같은 시각 · 메일의 원장 커밋이 있어도 안 본다."""
    main = repos["main"]
    _old_on_side_branch(repos, "mine.txt", at=T0)
    _git(main, "checkout", "-q", "-b", "feature", "deploy")
    feature = _commit(main, "feature.txt", at=T0 + 5)
    _ledger(repos, feature)
    _git(main, "checkout", "-q", "deploy")
    _commit(main, "ahead.txt", at=T0 + 6)
    _ledger(repos, _git(main, "rev-parse", "HEAD"))
    _git(main, "merge", "-q", "--no-ff", "-m", "merge", "feature", at=T0)
    merge = _git(main, "rev-parse", "HEAD")
    assert len(_git(main, "log", "-1", "--format=%P", merge).split()) == 2
    decision, label = _verdict(repos)
    assert decision == "ask" and merge[:8] in label


def test_pair_already_on_origin_deploy_asks(repos) -> None:
    """대조 — 짝이 될 원장 커밋이 이미 원격 deploy 에 있으면(남이 되돌렸다 다시 넣은 사본) 보증 못 한다."""
    main = repos["main"]
    original = _commit(main, "mine.txt", at=T0)
    _ledger(repos, original)
    _git(main, "push", "-q", "origin", "deploy")
    revert_sha = _git(main, "revert", "--no-edit", original, at=T0 + 100) and _git(main, "rev-parse", "HEAD")
    _ledger(repos, revert_sha)
    _git(main, "cherry-pick", original, at=None)  # 글쓴 시각 · 내용이 원래 것과 같은 사본
    copy = _git(main, "rev-parse", "HEAD")
    assert _git(main, "log", "-1", "--format=%at", copy) == str(T0)
    decision, label = _verdict(repos)
    assert decision == "ask" and copy[:8] in label


def _rebased_then_pushed_scene(repos) -> tuple[str, str]:
    """내 커밋 A 를 rebase 해 A' 로 만들어(훅 없음) 원격에 올렸다. 원장에는 옛 번호 A 만 남아 있다. (A, A') 를 돌려준다."""
    main = repos["main"]
    old = _commit(main, "mine.txt", at=T0)
    _ledger(repos, old)
    _advance_origin(repos)
    _git(main, "rebase", "-q", "origin/deploy")
    return old, _git(main, "rev-parse", "HEAD")


def _revert_then_copy(repos, rebased: str) -> str:
    """남이 A' 를 되돌렸다가(원장에 적힌 커밋) 같은 커밋을 다시 옮겼다 — 글쓴 시각 · 내용이 A 와 같은 사본을 돌려준다."""
    main = repos["main"]
    _git(main, "revert", "--no-edit", rebased, at=T0 + 100)
    _ledger(repos, _git(main, "rev-parse", "HEAD"))
    _git(main, "cherry-pick", rebased)
    return _git(main, "rev-parse", "HEAD")


def test_old_sha_cannot_vouch_for_copy_of_what_origin_already_has(repos) -> None:
    """F3 구멍 — A' 가 원격에 올라간 뒤 남이 되돌렸다 다시 옮긴 사본을, 원격에 없는 옛 번호 A 가 보증해 통과하던 것을 막는다."""
    old, rebased = _rebased_then_pushed_scene(repos)
    _git(repos["main"], "push", "-q", "origin", "deploy")
    copy = _revert_then_copy(repos, rebased)
    assert _git(repos["main"], "log", "-1", "--format=%at", copy) == _git(repos["main"], "log", "-1", "--format=%at", old)
    decision, label = _verdict(repos)
    assert decision == "ask" and copy[:8] in label
    assert not LEDGER.sha_in_list(copy, _mine(repos, copy)) and _main_log(repos) == ""


def test_old_sha_vouches_only_once_across_pushes(repos) -> None:
    """같은 옛 번호가 여러 번 사본을 보증하는 길도 막는다 — 첫 푸시(rebase 한 A')는 통과하고, 올라간 뒤의 사본은 묻는다."""
    _old, rebased = _rebased_then_pushed_scene(repos)
    assert _verdict(repos) == ("allow", "")
    _git(repos["main"], "push", "-q", "origin", "deploy")
    assert LEDGER.sha_in_list(rebased, _mine(repos, rebased))
    copy = _revert_then_copy(repos, rebased)
    decision, label = _verdict(repos)
    assert decision == "ask" and copy[:8] in label


def test_origin_deploy_scan_limit_asks(repos, monkeypatch) -> None:
    """조건 6 에서 origin/deploy 를 훑을 한도를 넘으면 묻는다(닫힌 쪽으로 실패). 한도를 되돌리면 같은 장면이 통과한다."""
    _passing_rebase_scene(repos)
    monkeypatch.setattr(CM, "MAX_DEPLOY_SCAN", 0)
    assert _verdict(repos)[0] == "ask"
    monkeypatch.setattr(CM, "MAX_DEPLOY_SCAN", 3000)
    assert _verdict(repos) == ("allow", "")


def test_one_ledger_commit_vouches_for_one_commit(repos) -> None:
    """대조 — 같은 내용 · 같은 시각 커밋 둘은 한 원장 커밋으로 둘 다 통과시킬 수 없다(둘째는 묻고, 원장은 그대로)."""
    main = repos["main"]
    old = _old_on_side_branch(repos, "f.txt", "x\n")
    first = _commit(main, "f.txt", "x\n", msg="first copy")  # 메시지까지 같으면 번호도 같아진다
    _git(main, "rm", "-q", "f.txt")
    _git(main, "commit", "-q", "-m", "delete", at=T0 + 20)
    _ledger(repos, _git(main, "rev-parse", "HEAD"))
    second = _commit(main, "f.txt", "x\n", msg="second copy")
    decision, label = _verdict(repos)
    assert decision == "ask" and "(2/3" in label  # 남은 둘 + 내 삭제 커밋
    assert not LEDGER.sha_in_list(first, _mine(repos, first)) and not LEDGER.sha_in_list(second, _mine(repos, second))
    assert old in _mine(repos, old)


def test_someone_elses_verbatim_copy_of_my_commit_passes_known_risk(repos) -> None:
    """남는 위험을 못 박는다 — 남이 내 커밋을 그대로(내용 · 시각 같음) 옮긴 사본은 통과한다. 올라가는 내용은 내가 만든 그대로다."""
    old = _old_on_side_branch(repos)
    _ledger(repos, _commit(repos["main"], "pad.txt", at=T0 + 3))  # 부모가 달라야 사본의 번호가 달라진다
    _git(repos["main"], "cherry-pick", old)  # 다른 세션이 한 일이라고 치자 — 원장에는 없다
    copy = _git(repos["main"], "rev-parse", "HEAD")
    assert copy != old
    assert _verdict(repos) == ("allow", "")


def test_passing_push_never_calls_patch_id(repos, monkeypatch) -> None:
    """그냥 통과하는 푸시(전부 내 커밋)에서는 patch-id 를 부르지 않는다. 시각이 달라 짝이 못 될 때도 부르지 않는다."""
    calls = _no_patch_id(monkeypatch)
    mine = _commit(repos["main"], "mine.txt")
    _ledger(repos, mine)
    assert _verdict(repos) == ("allow", "")
    assert calls == []
    _commit(repos["main"], "stranger.txt", at=T0 + 77)  # 짝이 없는 커밋
    assert _verdict(repos)[0] == "ask"
    assert calls == []


def _passing_rebase_scene(repos) -> None:
    mine = _commit(repos["main"], "mine.txt")
    _ledger(repos, mine)
    _advance_origin(repos)
    _git(repos["main"], "rebase", "-q", "origin/deploy")


def test_scene_passes_without_any_fault_injection(repos) -> None:
    """바탕 확인 — 아래 실패 흉내 시험들이 쓰는 장면은 아무것도 안 건드리면 통과한다."""
    _passing_rebase_scene(repos)
    assert _verdict(repos) == ("allow", "")


def test_git_failure_asks_and_leaves_ledger_alone(repos, monkeypatch) -> None:
    """git 이 실패하면(옛 git 이 --verbatim 을 모르는 경우 포함) 묻는다."""
    _passing_rebase_scene(repos)
    real_run = subprocess.run

    def failing(cmd, *args, **kwargs):
        if list(cmd)[:2] == ["git", "patch-id"]:
            return subprocess.CompletedProcess(cmd, 129, b"", b"unknown option verbatim")
        return real_run(cmd, *args, **kwargs)

    monkeypatch.setattr(subprocess, "run", failing)
    before = _mine(repos, "")
    decision, label = _verdict(repos)
    assert decision == "ask" and "타 세션" in label
    assert _mine(repos, "") == before and _main_log(repos) == ""


def test_git_timeout_asks(repos, monkeypatch) -> None:
    """git 이 시간 초과하면 묻는다."""
    _passing_rebase_scene(repos)
    real_run = subprocess.run

    def hanging(cmd, *args, **kwargs):
        if list(cmd)[:2] == ["git", "cat-file"]:
            raise subprocess.TimeoutExpired(cmd, 1)
        return real_run(cmd, *args, **kwargs)

    monkeypatch.setattr(subprocess, "run", hanging)
    assert _verdict(repos)[0] == "ask"


def test_total_time_limit_asks(repos, monkeypatch) -> None:
    """통틀어 시간 한도를 이미 넘겼으면 git 을 부르지 않고 묻는다."""
    _passing_rebase_scene(repos)
    monkeypatch.setattr(CM, "TOTAL_SECONDS", 0.0)
    assert _verdict(repos)[0] == "ask"


def test_foreign_count_limit_asks(repos, monkeypatch) -> None:
    """남은 커밋이 한도(20개)를 넘으면 묻는다 — 한도를 1개로 줄이고 둘을 rebase 해 본다."""
    first = _commit(repos["main"], "first.txt", at=T0)
    second = _commit(repos["main"], "second.txt", at=T0 + 10)
    _ledger(repos, first)
    _ledger(repos, second)
    _advance_origin(repos)
    _git(repos["main"], "rebase", "-q", "origin/deploy")
    monkeypatch.setattr(CM, "MAX_FOREIGN", 1)
    assert _verdict(repos)[0] == "ask"
    monkeypatch.setattr(CM, "MAX_FOREIGN", 20)
    assert _verdict(repos) == ("allow", "")


def test_ledger_commit_limit_asks(repos, monkeypatch) -> None:
    """원장 커밋은 최근 200개까지만 본다 — 한도를 1개로 줄이면 더 오래된 짝은 못 찾아 묻는다."""
    first = _commit(repos["main"], "first.txt", at=T0)
    second = _commit(repos["main"], "second.txt", at=T0 + 10)
    _ledger(repos, first)
    _ledger(repos, second)
    _advance_origin(repos)
    _git(repos["main"], "rebase", "-q", "origin/deploy")
    monkeypatch.setattr(CM, "MAX_LEDGER_COMMITS", 1)
    assert _verdict(repos)[0] == "ask"


def test_unknown_session_never_matches(repos) -> None:
    """세션 id 가 없으면 짝을 찾지 않는다."""
    assert CM.content_match_all(str(repos["main"]), None, (), ("a" * 40,), ("a" * 40,)) is False
