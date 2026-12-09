"""deploy_push(올리기 명령) 시험 — 임시 git 저장소 + bare origin. 설계서 2026-12-09-push-queue-lean-smoke_SPEC.md §1.

smoke 는 `skip_smoke` 로 뺀다. "남의 커밋" 판정은 `classify` 를 주입해 세션 원장 없이 시험하고,
진짜 `classify_deploy_scope` 를 쓰는 길은 임시 원장으로 따로 확인한다.
"""
from __future__ import annotations

import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

HARNESS = Path(__file__).resolve().parents[2] / "tools" / "harness"
if str(HARNESS) not in sys.path:
    sys.path.insert(0, str(HARNESS))

import deploy_push as dp  # noqa: E402

ME = ("-c", "user.email=t@t", "-c", "user.name=t")


@dataclass
class Scope:
    kind: str
    label: str = ""


def own(root: str, sid: Any, extra: Any) -> Scope:
    return Scope("own")


def foreign(root: str, sid: Any, extra: Any) -> Scope:
    return Scope("foreign", "남의 커밋 3개가 섞였습니다")


def git(cwd: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", *ME, *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8", check=True,
    )
    return proc.stdout.strip()


def commit(repo: Path, name: str, text: str, msg: str = "c") -> str:
    (repo / name).write_text(text, encoding="utf-8")
    git(repo, "add", name)
    git(repo, "commit", "-q", "-m", msg)
    return git(repo, "rev-parse", "HEAD")


def clone(origin: Path, dest: Path) -> Path:
    subprocess.run(["git", "clone", "-q", "-b", "deploy", str(origin), str(dest)], check=True)
    # CI 기계에는 git 이름 · 메일이 없다 — deploy_push 안의 rebase 가 "empty ident" 로 멈추지 않게 저장소에 적는다
    git(dest, "config", "user.email", "t@t")
    git(dest, "config", "user.name", "t")
    return dest


@pytest.fixture()
def world(tmp_path: Path) -> dict[str, Path]:
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "deploy", str(origin)], check=True)
    seed = tmp_path / "seed"
    seed.mkdir()
    git(seed, "init", "-q", "-b", "deploy")
    git(seed, "remote", "add", "origin", str(origin))
    commit(seed, "a.txt", "one\n", "seed")
    git(seed, "push", "-q", "origin", "deploy")
    return {"origin": origin, "me": clone(origin, tmp_path / "me"), "other": clone(origin, tmp_path / "other")}


def origin_head(w: dict[str, Path]) -> str:
    return git(w["origin"], "rev-parse", "deploy")


def run(w: dict[str, Path], **kw: Any) -> int:
    kw.setdefault("skip_smoke", True)
    kw.setdefault("classify", own)
    return dp.deploy_push(str(w["me"]), lock_timeout_s=5, **kw)


def test_정상으로_올린다(world: dict[str, Path], capsys: pytest.CaptureFixture[str]) -> None:
    sha = commit(world["me"], "m.txt", "mine\n")
    assert run(world) == 0
    assert origin_head(world) == sha
    out = capsys.readouterr().out
    assert f"ci_watch.py {sha} deploy" in out
    assert "[CI-GATE]" in out and "check_deploy_drift" in out  # push 훅이 붙이는 안내와 같은 내용


def test_올릴_것이_없으면_그냥_끝난다(world: dict[str, Path]) -> None:
    before = origin_head(world)
    assert run(world) == 0
    assert origin_head(world) == before


def test_뒤처졌으면_맞춰서_올린다(world: dict[str, Path]) -> None:
    commit(world["other"], "o.txt", "other\n")
    git(world["other"], "push", "-q", "origin", "deploy")
    commit(world["me"], "m.txt", "mine\n")
    assert run(world) == 0
    log = git(world["origin"], "log", "--format=%s", "deploy").splitlines()
    assert len(log) == 3
    assert (world["me"] / "o.txt").exists()


def test_남의_커밋이_섞이면_거절한다(world: dict[str, Path], capsys: pytest.CaptureFixture[str]) -> None:
    before = origin_head(world)
    commit(world["me"], "m.txt", "mine\n")
    assert run(world, classify=foreign) == 3
    assert origin_head(world) == before
    assert "남의 커밋 3개가 섞였습니다" in capsys.readouterr().err


def test_진짜_판정기로도_원장에_없으면_거절하고_있으면_올린다(world: dict[str, Path]) -> None:
    import session_commit_ledger as scl

    before = origin_head(world)
    sha = commit(world["me"], "m.txt", "mine\n")
    assert run(world, classify=None, session_id=None) == 3  # 세션을 모르면 닫힌 쪽으로
    assert origin_head(world) == before
    assert run(world, classify=None, session_id="sid-1") == 3  # 원장이 없어도 거절
    scl.append_commit(str(world["me"]), "sid-1", sha)
    assert run(world, classify=None, session_id="sid-1") == 0
    assert origin_head(world) == sha


def test_rebase_가_부딪히면_abort_하고_멈춘다(world: dict[str, Path], capsys: pytest.CaptureFixture[str]) -> None:
    commit(world["other"], "a.txt", "other\n")
    git(world["other"], "push", "-q", "origin", "deploy")
    mine = commit(world["me"], "a.txt", "mine\n")
    assert run(world) == 2
    assert git(world["me"], "status", "--porcelain") == ""  # 작업 트리 깨끗
    assert git(world["me"], "rev-parse", "HEAD") == mine  # rebase 가 중간에 멈춘 채로 남지 않았다
    assert not (world["me"] / ".git" / "rebase-merge").exists()
    assert not (world["me"] / ".git" / "rebase-apply").exists()
    assert "부딪혀 되돌렸습니다" in capsys.readouterr().err


def _race(world: dict[str, Path], times: int, monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """첫 `times` 번의 push 직전에 남이 먼저 올린다(다른 파일이라 rebase 는 부딪히지 않는다)."""
    real = dp._push_once
    calls: list[int] = []

    def racing(root: str, dry_run: bool) -> Any:
        calls.append(1)
        if len(calls) <= times:
            commit(world["other"], f"race{len(calls)}.txt", "r\n")
            git(world["other"], "pull", "-q", "--rebase", "origin", "deploy")
            git(world["other"], "push", "-q", "origin", "deploy")
        return real(root, dry_run)

    monkeypatch.setattr(dp, "_push_once", racing)
    return calls


def test_동시에_남이_올려_거절되면_다시_맞춰_올린다(world: dict[str, Path], monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _race(world, 1, monkeypatch)
    sha = commit(world["me"], "m.txt", "mine\n")
    assert run(world) == 0
    assert len(calls) == 2
    names = git(world["origin"], "log", "--format=%s", "deploy").splitlines()
    assert len(names) == 3  # seed + 남의 것 + 내 것
    assert git(world["me"], "rev-parse", "HEAD") != sha  # rebase 되어 번호가 바뀜
    assert origin_head(world) == git(world["me"], "rev-parse", "HEAD")


def test_계속_거절되면_두_번_다시_하고_멈춘다(world: dict[str, Path], monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _race(world, 99, monkeypatch)
    commit(world["me"], "m.txt", "mine\n")
    assert run(world) == 1
    assert len(calls) == 3  # 처음 + 다시 두 번


def test_smoke_가_실패하면_올리지_않는다(world: dict[str, Path]) -> None:
    before = origin_head(world)
    commit(world["me"], "m.txt", "mine\n")
    assert run(world, skip_smoke=False, smoke=lambda root: 1) == 1
    assert origin_head(world) == before
    assert run(world, skip_smoke=False, smoke=lambda root: 0) == 0


def test_dry_run_은_올리지_않는다(world: dict[str, Path], capsys: pytest.CaptureFixture[str]) -> None:
    before = origin_head(world)
    commit(world["me"], "m.txt", "mine\n")
    assert run(world, dry_run=True) == 0
    assert origin_head(world) == before
    assert "dry-run" in capsys.readouterr().out


def test_대상은_deploy_하나뿐이고_강제_옵션이_없다() -> None:
    assert dp.REFSPEC == "HEAD:deploy"
    with pytest.raises(SystemExit):
        dp.main(["--force"])
    with pytest.raises(SystemExit):
        dp.main(["--branch", "production"])


def _start_conflicting_rebase(w: dict[str, Path]) -> None:
    """내가 손으로 rebase 를 시작해 부딪힌 채로 멈춰 있고, 풀던 내용을 파일에 적어 둔 상태를 만든다."""
    commit(w["other"], "a.txt", "other\n")
    git(w["other"], "push", "-q", "origin", "deploy")
    commit(w["me"], "a.txt", "mine\n")
    git(w["me"], "fetch", "-q", "origin", "deploy")
    proc = subprocess.run(["git", *ME, "rebase", "origin/deploy"], cwd=w["me"], capture_output=True, text=True)
    assert proc.returncode != 0
    (w["me"] / "a.txt").write_text("손으로 푼 내용\n", encoding="utf-8")
    git(w["me"], "add", "a.txt")


def test_손으로_푸는_rebase_가_있으면_거절하고_푼_내용을_그대로_둔다(
    world: dict[str, Path], capsys: pytest.CaptureFixture[str],
) -> None:
    _start_conflicting_rebase(world)
    before = origin_head(world)
    assert run(world) == 1
    assert (world["me"] / ".git" / "rebase-merge").exists() or (world["me"] / ".git" / "rebase-apply").exists()
    assert (world["me"] / "a.txt").read_text(encoding="utf-8") == "손으로 푼 내용\n"
    assert origin_head(world) == before
    assert "rebase 가 아직 끝나지 않은" in capsys.readouterr().err


def test_merge_가_진행_중이어도_거절한다(world: dict[str, Path], capsys: pytest.CaptureFixture[str]) -> None:
    commit(world["me"], "m.txt", "mine\n")
    sha = git(world["me"], "rev-parse", "HEAD")
    (world["me"] / ".git" / "MERGE_HEAD").write_text(sha + "\n", encoding="utf-8")
    assert run(world) == 1
    assert (world["me"] / ".git" / "MERGE_HEAD").exists()
    assert "merge 가 아직 끝나지 않은" in capsys.readouterr().err


def test_HEAD_가_가지에서_떨어져_있으면_거절한다(world: dict[str, Path], capsys: pytest.CaptureFixture[str]) -> None:
    before = origin_head(world)
    commit(world["me"], "m.txt", "mine\n")
    git(world["me"], "checkout", "-q", "--detach")
    assert run(world) == 1
    assert origin_head(world) == before
    assert "detached" in capsys.readouterr().err


@pytest.mark.parametrize("staged", [False, True])
def test_커밋_안_한_변경이_있으면_거절한다(
    world: dict[str, Path], capsys: pytest.CaptureFixture[str], staged: bool,
) -> None:
    before = origin_head(world)
    commit(world["me"], "m.txt", "mine\n")
    (world["me"] / "a.txt").write_text("고치는 중\n", encoding="utf-8")
    if staged:
        git(world["me"], "add", "a.txt")
    assert run(world) == 1
    assert origin_head(world) == before
    assert (world["me"] / "a.txt").read_text(encoding="utf-8") == "고치는 중\n"
    assert "커밋하지 않은 변경" in capsys.readouterr().err


def test_추적하지_않는_새_파일은_막지_않는다(world: dict[str, Path]) -> None:
    sha = commit(world["me"], "m.txt", "mine\n")
    (world["me"] / "scratch.txt").write_text("메모\n", encoding="utf-8")
    assert run(world) == 0
    assert origin_head(world) == sha


def test_세션_id_는_환경변수가_정본이고_다르면_거절한다(
    world: dict[str, Path], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    before = origin_head(world)
    commit(world["me"], "m.txt", "mine\n")
    monkeypatch.setenv(dp.SESSION_ENV, "sid-mine")
    argv = ["--project-root", str(world["me"]), "--skip-smoke", "--session-id", "sid-other"]
    assert dp.main(argv) == 3
    assert origin_head(world) == before
    assert "sid-mine" in capsys.readouterr().err
    assert dp.resolve_session_id(None, "sid-mine") == ("sid-mine", None)  # 환경변수가 기본값
    assert dp.resolve_session_id("sid-mine", "sid-mine") == ("sid-mine", None)


def test_환경변수가_없고_인자만_있으면_받되_경고한다(capsys: pytest.CaptureFixture[str]) -> None:
    assert dp.resolve_session_id("sid-arg", None) == ("sid-arg", None)
    assert "경고" in capsys.readouterr().err
    assert dp.resolve_session_id(None, None) == (None, None)


def test_서버가_받지_않은_거절은_다시_하지_않고_원문을_보여_준다(
    world: dict[str, Path], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    hook = world["origin"] / "hooks" / "pre-receive"
    hook.write_text("#!/bin/sh\necho 'protected branch: 막힘' >&2\nexit 1\n", encoding="utf-8", newline="\n")
    hook.chmod(0o755)
    calls: list[int] = []
    real = dp._push_once
    monkeypatch.setattr(dp, "_push_once", lambda root, dry: calls.append(1) or real(root, dry))
    commit(world["me"], "m.txt", "mine\n")
    assert run(world) == 1
    assert len(calls) == 1  # 보호 가지 · 서버 훅 거절은 다시 해도 같다
    err = capsys.readouterr().err
    assert "remote rejected" in err and "protected branch: 막힘" in err
