"""직접 `git worktree add` 막기(설계서 2026-12-08 F4, 시험 목록 9번).

임시 저장소 둘(FOMS 흉내 메인 · 다른 origin 저장소)로 가드의 실제 판정을 본다.
막는 꼴은 안내 글에 `session_worktree.py create` 가 있어야 하고, 4절 예외는 전부 통과해야 한다.
"""
from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

HARNESS = Path(__file__).resolve().parents[2] / "tools" / "harness"
SID = "sess-worktree-add-test"


def _load(name: str):
    if str(HARNESS) not in sys.path:
        sys.path.insert(0, str(HARNESS))
    spec = importlib.util.spec_from_file_location(f"{name}_wta_ut", HARNESS / f"{name}.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


GUARD = _load("guard_policy")


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *args],
        cwd=cwd, capture_output=True, text=True, encoding="utf-8", check=True,
    )


def _repo(path: Path, origin: str) -> Path:
    path.mkdir()
    _git(path, "init", "-q", "-b", "deploy")
    _git(path, "remote", "add", "origin", origin)
    (path / "a.txt").write_text("a", encoding="utf-8")
    _git(path, "add", "a.txt")
    _git(path, "commit", "-q", "-m", "a")
    return path


@pytest.fixture(scope="module")
def repos(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    tmp = tmp_path_factory.mktemp("wta")
    return {
        "main": _repo(tmp / "main", "https://example.com/foms.git"),
        "other": _repo(tmp / "other", "https://example.com/other.git"),
        "tmp": tmp,
    }


def _classify(command: str, repos, cwd: Path | None = None) -> tuple[str, str]:
    return GUARD.classify_command(
        command, project_root=str(repos["main"]), session_id=SID, cwd=str(cwd or repos["main"])
    )


def _p(path: Path) -> str:
    return path.as_posix()


def _assert_blocked(result: tuple[str, str]) -> None:
    assert result[0] == "deny", result
    assert "session_worktree.py create" in result[1]


def test_direct_worktree_add_is_denied(repos) -> None:
    _assert_blocked(_classify(f"git worktree add --detach {_p(repos['tmp'])}/x HEAD", repos))
    _assert_blocked(_classify(f"git worktree add {_p(repos['tmp'])}/x origin/deploy", repos))
    _assert_blocked(_classify(f"git worktree add -b feature/x {_p(repos['tmp'])}/x", repos))


def test_ordinary_folders_stay_blocked(repos) -> None:
    """예외를 넓혀도 일반 폴더(origin/deploy · HEAD 바탕, 다른 가지 이름)는 계속 막는다."""
    tmp = _p(repos["tmp"])
    _assert_blocked(_classify(f"git worktree add --detach {tmp}/x origin/deploy", repos))
    _assert_blocked(_classify(f"git worktree add {tmp}/x HEAD", repos))
    _assert_blocked(_classify(f"git worktree add -bfeature/x {tmp}/x origin/deploy", repos))
    _assert_blocked(_classify(f"git worktree add -b promotion/x {tmp}/x HEAD", repos))
    _assert_blocked(_classify(f"git worktree add {tmp}/origin/production HEAD", repos))  # 경로 이름이 같을 뿐


def test_cd_and_dash_c_forms_are_denied(repos) -> None:
    main = _p(repos["main"])
    _assert_blocked(_classify(f"cd {main} && git worktree add --detach /c/tmp/x HEAD", repos))
    _assert_blocked(_classify(f"git -C {main} worktree add --detach /c/tmp/x HEAD", repos))
    # 훅 입력 cwd 가 메인이 아니어도(다른 폴더에서 -C 로 메인을 가리킴) 막는다
    _assert_blocked(
        GUARD.classify_command(
            f"git -C {main} worktree add /c/tmp/x HEAD",
            project_root=main, session_id=SID, cwd=_p(repos["other"]),
        )
    )


def test_text_only_command_passes(repos) -> None:
    assert _classify('echo "git worktree add"', repos)[0] == "allow"
    assert _classify("grep -rn 'git worktree add' docs", repos)[0] == "allow"


def test_exceptions_pass(repos) -> None:
    tmp = _p(repos["tmp"])
    # 도구 · 승격 도구는 git 명령 글자가 아니다
    assert _classify("python tools/harness/session_worktree.py create --name demo", repos)[0] == "allow"
    assert _classify("python tools/harness/promote_own_to_production.py --session-id x", repos)[0] == "allow"
    assert _classify("python tools/harness/push_own_session_commits.py --session-id x", repos)[0] == "allow"
    # 손으로 하는 승격 폴더
    assert _classify(f"git worktree add -b promote/own-1 {tmp}/p origin/deploy", repos)[0] == "allow"
    assert _classify(f"git worktree add -B promote/own-1 {tmp}/p origin/deploy", repos)[0] == "allow"
    # 전체 승격 폴더(promo/…) · 붙여 쓴 -b · 승격 드라이런(바탕이 origin/production)
    assert _classify(f"git worktree add -b promo/all-1 {tmp}/p origin/production", repos)[0] == "allow"
    assert _classify(f"git worktree add -bpromote/x {tmp}/p origin/deploy", repos)[0] == "allow"
    assert _classify(f"git worktree add -Bpromo/x {tmp}/p origin/deploy", repos)[0] == "allow"
    assert _classify(f"git worktree add --detach {tmp}/p origin/production", repos)[0] == "allow"
    # 일꾼 isolation 폴더
    assert _classify(f"git worktree add .claude/worktrees/agent-1 HEAD", repos)[0] == "allow"
    # add 가 아닌 하위 명령
    for sub in ("list", "remove /c/tmp/x", "prune", "unlock /c/tmp/x"):
        assert _classify(f"git worktree {sub}", repos)[0] == "allow", sub


def test_other_repository_passes(repos) -> None:
    other = _p(repos["other"])
    assert _classify(f"cd {other} && git worktree add --detach /c/tmp/x HEAD", repos)[0] == "allow"
    assert _classify(f"git -C {other} worktree add --detach /c/tmp/x HEAD", repos)[0] == "allow"
    assert _classify("git worktree add /c/tmp/x HEAD", repos, cwd=repos["other"])[0] == "allow"


def test_unknown_repository_fails_open(repos) -> None:
    assert _classify("git -C /no/such/dir worktree add /c/tmp/x HEAD", repos)[0] == "allow"
    assert GUARD.classify_command("git worktree add /c/tmp/x HEAD")[0] == "allow"


def test_promote_tool_message_points_to_tool() -> None:
    text = (HARNESS / "promote_own_to_production.py").read_text(encoding="utf-8")
    assert "git worktree add" not in text
    assert "session_worktree.py create" in text
