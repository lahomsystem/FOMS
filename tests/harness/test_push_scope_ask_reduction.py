"""deploy 푸시 확인 창 — 내 커밋인데 못 알아봐서 묻던 경우(설계서 2026-12-02-push-scope-ask-reduction).

되돌리면 실패: ``git -C <폴더> commit`` · ``git -c 이름=값 commit`` 이 원장에 안 적힘 · 이 세션의 revert · merge 커밋이 안 적힘 ·
cherry-pick 이 '들여온 것'으로 안 적힘 · 로컬 ``origin/deploy`` 기억이 낡았을 때 이미 올라간 남의 커밋 때문에 물음.
그대로여야 하는 것: 다른 창의 안 올라간 커밋이 섞이면 묻는다 · 받아 오기가 실패하면 묻는다 · fast-forward 로 옮겨 온 남의 커밋은
내 것이 아니다 · 세션 worktree 의 세탁 검사는 cherry-pick 을 내 것으로 치지 않는다.
"""
from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
HARNESS = REPO_ROOT / "tools" / "harness"
HOOKS = REPO_ROOT / ".claude" / "hooks"
SID = "sess-ask-reduction"
ME = ("-c", "user.email=t@t", "-c", "user.name=t")


def _load(name: str, path: Path):
    for folder in (str(HARNESS), str(HOOKS)):
        if folder not in sys.path:
            sys.path.insert(0, folder)
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


SCOPE = _load("deploy_push_scope_ask_ut", HARNESS / "deploy_push_scope.py")
LEDGER = _load("session_commit_ledger_ask_ut", HARNESS / "session_commit_ledger.py")
RECORD = _load("record_git_commit_ledger_ask_ut", HARNESS / "record_git_commit_ledger.py")


def _git(cwd: Path, *args: str) -> str:
    done = subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True)
    return done.stdout.strip()


def _commit(repo: Path, name: str) -> str:
    (repo / name).write_text(name + "\n", encoding="utf-8")
    _git(repo, "add", name)
    _git(repo, *ME, "commit", "-q", "-m", name)
    return _git(repo, "rev-parse", "HEAD")


@pytest.fixture
def repos(tmp_path: Path) -> dict[str, Path]:
    """원격(bare) + 내 클론 ``mine`` + 다른 창 클론 ``other`` — 모두 deploy 가지, 바탕 커밋 하나."""
    bare = tmp_path / "remote.git"
    mine, other = tmp_path / "mine", tmp_path / "other"
    _git(tmp_path, "init", "-q", "--bare", str(bare))
    _git(tmp_path, "clone", "-q", str(bare), str(mine))
    _git(mine, "checkout", "-q", "-b", "deploy")
    _commit(mine, "README")
    _git(mine, "push", "-q", "-u", "origin", "deploy")
    _git(tmp_path, "clone", "-q", "-b", "deploy", str(bare), str(other))
    return {"bare": bare, "mine": mine, "other": other}


def _hook(repos: dict[str, Path], monkeypatch, command: str, stdout: str = "", cwd: Path | None = None) -> None:
    hook = _load("record_commit_ledger_ask_ut", HOOKS / "record_commit_ledger.py")
    monkeypatch.setattr(hook, "get_project_root", lambda: str(repos["mine"]))
    hook.process({"session_id": SID, "cwd": str(cwd or repos["mine"]), "tool_input": {"command": command},
                  "tool_response": {"stdout": stdout, "stderr": ""}})


def _mine(repos: dict[str, Path]) -> list[str]:
    return LEDGER.session_shas(str(repos["mine"]), SID)


def _imported(repos: dict[str, Path]) -> list[str]:
    return LEDGER.session_imported_shas(str(repos["mine"]), SID)


# --------------------------------------------------------------------------- #
# (가) 커밋 알아보기 — 전역 옵션이 사이에 껴도
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("command", [
    "git -C {repo} commit -q -m x",
    "git -c user.name=t -c user.email=t@t commit -q -m x",
    'git -C "{repo}" -c core.quotepath=false commit -q -F msg.txt',
    "git --no-pager commit -q -m x",
])
def test_commit_with_global_options_is_recorded(repos, monkeypatch, tmp_path, command) -> None:
    sha = _commit(repos["mine"], "a.txt")
    elsewhere = tmp_path if "{repo}" in command else None  # -C 로 폴더를 댄 명령은 다른 곳에서 친다
    _hook(repos, monkeypatch, command.format(repo=repos["mine"].as_posix()), cwd=elsewhere)
    assert _mine(repos) == [sha]


def test_other_git_commands_and_help_are_not_recorded(repos, monkeypatch) -> None:
    _commit(repos["mine"], "a.txt")
    for command in ("git status", "git log --grep commit", "git commit --help", "git push origin deploy"):
        _hook(repos, monkeypatch, command)
    assert _mine(repos) == [] and _imported(repos) == []


# --------------------------------------------------------------------------- #
# (나) 이 세션의 revert · merge · cherry-pick
# --------------------------------------------------------------------------- #
def test_revert_commit_is_mine(repos, monkeypatch) -> None:
    target = _commit(repos["mine"], "a.txt")
    _git(repos["mine"], *ME, "revert", "--no-edit", target)
    _hook(repos, monkeypatch, f"git revert --no-edit {target[:8]}")
    assert _mine(repos) == [_git(repos["mine"], "rev-parse", "HEAD")]


def test_merge_commit_is_mine_but_merged_in_commits_are_not(repos, monkeypatch) -> None:
    _git(repos["mine"], "checkout", "-q", "-b", "side")
    theirs = _commit(repos["mine"], "side.txt")
    _git(repos["mine"], "checkout", "-q", "deploy")
    _commit(repos["mine"], "main.txt")  # 원장에 안 적은 커밋 — 갈라지게만 한다
    _git(repos["mine"], *ME, "merge", "-q", "--no-edit", "side")
    _hook(repos, monkeypatch, "git merge --no-edit side")
    assert _mine(repos) == [_git(repos["mine"], "rev-parse", "HEAD")]
    assert theirs not in _mine(repos)


def test_fast_forward_merge_records_nothing(repos, monkeypatch) -> None:
    _git(repos["mine"], "checkout", "-q", "-b", "side")
    _commit(repos["mine"], "side.txt")
    _git(repos["mine"], "checkout", "-q", "deploy")
    _git(repos["mine"], "merge", "-q", "--ff-only", "side")
    _hook(repos, monkeypatch, "git merge --ff-only side")
    assert _mine(repos) == [] and _imported(repos) == []


def test_cherry_picked_commits_are_imported_and_pass_the_push_check(repos, monkeypatch) -> None:
    _git(repos["mine"], "checkout", "-q", "-b", "side")
    first, second = _commit(repos["mine"], "p1.txt"), _commit(repos["mine"], "p2.txt")
    _git(repos["mine"], "checkout", "-q", "deploy")
    _git(repos["mine"], *ME, "cherry-pick", first, second)
    picked = _git(repos["mine"], "log", "--reverse", "--format=%H", "origin/deploy..HEAD").splitlines()
    _hook(repos, monkeypatch, f"git cherry-pick {first[:8]} {second[:8]}")
    assert sorted(_imported(repos)) == sorted(picked) and _mine(repos) == []
    assert SCOPE.classify_deploy_scope(str(repos["mine"]), SID).kind == "own"
    # 세션 worktree 의 세탁 검사(전 세션 합집합)는 들여온 커밋을 내 것으로 치지 않는다
    assert LEDGER.all_known_shas(str(repos["mine"])) == []


def test_stale_reflog_entries_are_not_taken(repos) -> None:
    target = _commit(repos["mine"], "a.txt")
    _git(repos["mine"], *ME, "revert", "--no-edit", target)
    assert RECORD.fresh_action_shas(str(repos["mine"]), ("revert",))[0]
    assert RECORD.fresh_action_shas(str(repos["mine"]), ("revert",), now=10**10) == ([], [])


# --------------------------------------------------------------------------- #
# (라) 낡은 origin/deploy 기억 — 물어야 할 때만 한 번 받아 와 다시 센다
# --------------------------------------------------------------------------- #
def _take_remote_without_updating_tracking_ref(repos: dict[str, Path]) -> None:
    """다른 창이 올린 커밋을 내 가지에 들이되 ``origin/deploy`` 기억은 낡은 채로 둔다(주소로 받아 오기)."""
    _git(repos["mine"], "fetch", "-q", str(repos["bare"]), "deploy")
    _git(repos["mine"], "merge", "-q", "--ff-only", "FETCH_HEAD")


def test_commits_already_on_remote_do_not_ask(repos) -> None:
    _commit(repos["other"], "theirs.txt")
    _git(repos["other"], "push", "-q", "origin", "deploy")
    _take_remote_without_updating_tracking_ref(repos)
    mine = _commit(repos["mine"], "mine.txt")
    LEDGER.append_commit(str(repos["mine"]), SID, mine)
    assert SCOPE._classify_once(str(repos["mine"]), SID).kind == "foreign"  # 낡은 기억으로는 남의 커밋이 섞여 보인다
    assert SCOPE.classify_deploy_scope(str(repos["mine"]), SID).kind == "own"


def test_no_ledger_but_everything_already_on_remote_is_empty(repos) -> None:
    _commit(repos["other"], "theirs.txt")
    _git(repos["other"], "push", "-q", "origin", "deploy")
    _take_remote_without_updating_tracking_ref(repos)
    assert SCOPE._classify_once(str(repos["mine"]), SID).kind == "unknown"
    assert SCOPE.classify_deploy_scope(str(repos["mine"]), SID).kind == "empty"


def test_unpushed_commit_of_another_window_still_asks(repos) -> None:
    theirs = _commit(repos["mine"], "theirs.txt")  # 같은 워킹트리에서 다른 창이 만든, 아직 안 올라간 커밋
    mine = _commit(repos["mine"], "mine.txt")
    LEDGER.append_commit(str(repos["mine"]), SID, mine)
    result = SCOPE.classify_deploy_scope(str(repos["mine"]), SID)
    assert result.kind == "foreign" and result.foreign_shas == (theirs,)
    assert f"push_own_session_commits.py --session-id {SID}" in result.label  # 바로 칠 수 있는 명령


def test_refresh_failure_keeps_asking(repos, monkeypatch) -> None:
    _commit(repos["other"], "theirs.txt")
    _git(repos["other"], "push", "-q", "origin", "deploy")
    _take_remote_without_updating_tracking_ref(repos)
    mine = _commit(repos["mine"], "mine.txt")
    LEDGER.append_commit(str(repos["mine"]), SID, mine)
    monkeypatch.setattr(SCOPE, "_refresh_origin_deploy", lambda root: False)
    assert SCOPE.classify_deploy_scope(str(repos["mine"]), SID).kind == "foreign"


def test_passing_push_does_not_fetch(repos, monkeypatch) -> None:
    mine = _commit(repos["mine"], "mine.txt")
    LEDGER.append_commit(str(repos["mine"]), SID, mine)
    monkeypatch.setattr(SCOPE, "_refresh_origin_deploy", lambda root: pytest.fail("통과할 푸시에는 받아 오지 않는다"))
    assert SCOPE.classify_deploy_scope(str(repos["mine"]), SID).kind == "own"


# --------------------------------------------------------------------------- #
# (바) 커밋 번호를 이어 주는 훅 — 세션을 열 때 없으면 깐다
# --------------------------------------------------------------------------- #
def test_session_start_installs_the_post_rewrite_hook(repos) -> None:
    start = _load("session_start_ask_ut", HOOKS / "session_start.py")
    hook_file = repos["mine"] / ".git" / "hooks" / "post-rewrite"
    assert not hook_file.exists()
    start._ensure_ledger_rewrite_hook(str(repos["mine"]))
    assert "record_rewrite_ledger.py" in hook_file.read_text(encoding="utf-8")
    start._ensure_ledger_rewrite_hook(str(repos["mine"]))  # 두 번 불러도 그대로
