"""deploy_push(올리기 명령) 시험 — 임시 git 저장소 + bare origin. 설계서 2026-12-09-push-queue-lean-smoke_SPEC.md §1.

멈춘 rebase 되돌리기는 설계서 2026-12-22-push-ledger-guard-fixes_SPEC.md §2.1 의 표를 한 줄씩 확인한다.

smoke 는 `skip_smoke` 로 뺀다. "남의 커밋" 판정은 `classify` 를 주입해 세션 원장 없이 시험하고,
진짜 `classify_deploy_scope` 를 쓰는 길은 임시 원장으로 따로 확인한다.
"""
from __future__ import annotations

import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

import pytest

HARNESS = Path(__file__).resolve().parents[2] / "tools" / "harness"
if str(HARNESS) not in sys.path:
    sys.path.insert(0, str(HARNESS))

import deploy_push as dp  # noqa: E402
import rebase_keep  # noqa: E402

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
    assert "올리기 전 상태로 되돌렸습니다" in capsys.readouterr().err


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


# --- 멈춘 rebase 되돌리기: 다른 창의 글은 폴더나 사본 중 한 곳에는 꼭 남는다 -----------------------------------------

SID = "cd428df6-1111-2222"


def _conflict(w: dict[str, Path]) -> str:
    """a.txt 를 서로 다르게 고쳐 부딪히게 한다. d.txt 는 deploy 에서만 바뀌고 x.txt 는 아무도 안 바꾼다. 내 커밋 번호를 돌려준다."""
    commit(w["other"], "x.txt", "x\n")
    commit(w["other"], "d.txt", "d\n")
    git(w["other"], "push", "-q", "origin", "deploy")
    git(w["me"], "pull", "-q", "origin", "deploy")
    commit(w["other"], "d.txt", "deploy 에서 바뀜\n")
    commit(w["other"], "a.txt", "other\n")
    git(w["other"], "push", "-q", "origin", "deploy")
    commit(w["me"], "m.txt", "mine\n")
    commit(w["me"], "a.txt", "mine\n")
    return commit(w["me"], "later.txt", "later\n")


def _when_stopped(monkeypatch: pytest.MonkeyPatch, edit: Callable[[], Any]) -> list[tuple[str, ...]]:
    """rebase 가 멈춘 바로 그 순간에 다른 창이 `edit` 를 한 것처럼 꾸민다. 그 뒤에 부른 git 명령을 모아 돌려준다."""
    real, calls = dp._git, []

    def spying(root: str, *args: str) -> Any:
        calls.append(args)
        proc = real(root, *args)
        if args == ("rebase", "origin/deploy"):
            assert proc.returncode != 0
            edit()
        return proc

    monkeypatch.setattr(dp, "_git", spying)
    return calls


def _write(w: dict[str, Path], name: str, text: str = "다른 창이 쓴 글\n") -> None:
    (w["me"] / name).write_text(text, encoding="utf-8")


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _keep(w: dict[str, Path]) -> Path:
    """이번에 뜬 사본 폴더(하나뿐이어야 한다)."""
    (folder,) = [p for p in (w["me"] / "docs/harness/runtime/rebase-keep").iterdir() if p.is_dir()]
    return folder


def _assert_restored(w: dict[str, Path], mine: str) -> None:
    assert git(w["me"], "rev-parse", "HEAD") == mine
    assert git(w["me"], "symbolic-ref", "--short", "HEAD") == "deploy"
    assert not (w["me"] / ".git" / "rebase-merge").exists()
    assert _read(w["me"] / "a.txt") == "mine\n"


def test_남이_상관없는_파일을_고치면_폴더에_그대로_남는다(
    world: dict[str, Path], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    mine = _conflict(world)
    calls = _when_stopped(monkeypatch, lambda: _write(world, "x.txt"))
    assert run(world, session_id=SID) == 2
    _assert_restored(world, mine)
    assert _read(world["me"] / "x.txt") == "다른 창이 쓴 글\n"
    assert ("rebase", "--abort") not in calls
    keep = _keep(world)
    assert keep.name.endswith("-cd428df6")
    assert _read(keep / "x.txt") == "다른 창이 쓴 글\n"
    assert "<<<<<<<" in _read(keep / "a.txt")  # 부딪힌 파일도 사본에 있다
    err = capsys.readouterr().err
    assert err.startswith(
        "최신 deploy 와 같은 곳을 고쳐 합치지 못했습니다. 올리기 전 상태로 되돌렸습니다.\n"
        "부딪힌 파일: a.txt\n"
        "그 사이 다른 창이 고친 것으로 보이는 파일: x.txt\n"
        "  지금 폴더에 그대로 있습니다.\n"
        f"사본: docs/harness/runtime/rebase-keep/{keep.name}/\n"
    )
    assert git(world["me"], "status", "--porcelain") == "M x.txt"  # 사본 폴더가 커밋에 섞여 들지 않는다


def test_deploy_에서도_바뀐_파일을_남이_고치면_사본에_남는다(
    world: dict[str, Path], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    mine = _conflict(world)
    calls = _when_stopped(monkeypatch, lambda: _write(world, "d.txt"))
    assert run(world, session_id=SID) == 2
    _assert_restored(world, mine)
    assert ("rebase", "--abort") in calls  # reset --merge 가 거절되는 꼴
    assert _read(world["me"] / "d.txt") == "d\n"
    assert _read(_keep(world) / "d.txt") == "다른 창이 쓴 글\n"
    err = capsys.readouterr().err
    assert "보이는 파일: d.txt\n  되돌리면서 폴더에서는 사라졌습니다. 아래 사본에서 꺼내세요.\n" in err
    assert f"rebase-keep/{_keep(world).name}/" in err


def test_부딪힌_파일을_남이_고치면_사본에_남는다(
    world: dict[str, Path], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    mine = _conflict(world)

    def edit() -> None:
        _write(world, "a.txt", _read(world["me"] / "a.txt") + "다른 창이 덧붙인 글\n")

    _when_stopped(monkeypatch, edit)
    assert run(world, session_id=SID) == 2
    _assert_restored(world, mine)
    assert "다른 창이 덧붙인 글" in _read(_keep(world) / "a.txt")
    assert "보이는 파일: a.txt\n  되돌리면서 폴더에서는 사라졌습니다." in capsys.readouterr().err


def test_남이_git_add_까지_했으면_사본에_남는다(
    world: dict[str, Path], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    mine = _conflict(world)

    def edit() -> None:
        _write(world, "x.txt")
        _write(world, "새 파일.txt")
        git(world["me"], "add", "x.txt", "새 파일.txt")

    _when_stopped(monkeypatch, edit)
    assert run(world, session_id=SID) == 2
    _assert_restored(world, mine)
    assert _read(_keep(world) / "x.txt") == _read(_keep(world) / "새 파일.txt") == "다른 창이 쓴 글\n"
    err = capsys.readouterr().err
    assert "x.txt" in err and "새 파일.txt" in err and "사라졌습니다" in err
    assert "m.txt" not in err  # 이 rebase 가 스스로 올려 둔 파일은 남의 것으로 치지 않는다


def test_git_add_한_뒤_또_고쳤으면_두_판이_모두_사본에_남는다(
    world: dict[str, Path], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    mine = _conflict(world)

    def edit() -> None:
        _write(world, "x.txt", "먼저 쓴 글\n")
        git(world["me"], "add", "x.txt")
        _write(world, "x.txt", "나중에 쓴 글\n")

    _when_stopped(monkeypatch, edit)
    assert run(world, session_id=SID) == 2
    _assert_restored(world, mine)
    assert _read(_keep(world) / "x.txt") == "나중에 쓴 글\n"
    assert _read(_keep(world) / "_staged" / "x.txt") == "먼저 쓴 글\n"
    assert "_staged/" in capsys.readouterr().err


def test_남이_만든_새_파일은_폴더에_그대로_남는다(world: dict[str, Path], monkeypatch: pytest.MonkeyPatch) -> None:
    mine = _conflict(world)
    _when_stopped(monkeypatch, lambda: _write(world, "new.txt"))
    assert run(world, session_id=SID) == 2
    _assert_restored(world, mine)
    assert _read(world["me"] / "new.txt") == "다른 창이 쓴 글\n"


def test_남이_고친_파일이_없으면_알림에서_그_문단을_뺀다(
    world: dict[str, Path], capsys: pytest.CaptureFixture[str],
) -> None:
    mine = _conflict(world)
    assert run(world) == 2
    _assert_restored(world, mine)
    err = capsys.readouterr().err
    assert "부딪힌 파일: a.txt\n사본: " in err
    assert "다른 창" not in err
    assert "git rebase origin/deploy" in err and "--abort" not in err  # git 도움말의 abort 권유는 옮기지 않는다


def test_남이_지운_파일은_지운_채로_두고_사본이_있다고_하지_않는다(
    world: dict[str, Path], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    _conflict(world)
    _when_stopped(monkeypatch, lambda: [(world["me"] / n).unlink() for n in ("x.txt", "d.txt")])
    assert run(world, session_id=SID) == 2
    err = capsys.readouterr().err
    assert not (_keep(world) / "x.txt").exists()
    assert "사본에서 꺼내세요" not in err
    for name in ("x.txt", "d.txt"):
        assert name in err
        assert (world["me"] / name).exists() == (f"되살아났습니다: {name}" in err)


def test_rebase_가_시작하자마자_unstaged_changes_로_멈춰도_남의_수정이_남는다(
    world: dict[str, Path], capsys: pytest.CaptureFixture[str],
) -> None:
    """12-21 에 실제로 일어난 꼴 — deploy 커밋으로 옮겨 간 직후 남의 수정이 생겨 rebase 가 진행 중인 채로 멈춘다."""
    mine = _conflict(world)
    hook = world["me"] / ".git" / "hooks" / "post-checkout"
    hook.write_text(
        "#!/bin/sh\n[ -f .git/once ] && exit 0\ntouch .git/once\nprintf 'other window\\n' > x.txt\n",
        encoding="utf-8", newline="\n",
    )
    hook.chmod(0o755)
    assert run(world, session_id=SID) == 2
    _assert_restored(world, mine)
    assert _read(world["me"] / "x.txt") == _read(_keep(world) / "x.txt") == "other window\n"
    err = capsys.readouterr().err
    assert "unstaged changes" in err
    assert "같은 곳을 고쳐" not in err and "부딪힌 파일" not in err and "직접 `git rebase" not in err  # 부딪힌 것이 아니므로 그렇게 말하지 않는다
    assert "보이는 파일: x.txt\n  지금 폴더에 그대로 있습니다." in err


def test_rebase_가_시작도_못_하고_거절되면_아무것도_건드리지_않는다(
    world: dict[str, Path], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    mine = _conflict(world)
    real, calls = dp._git, []

    def spying(root: str, *args: str) -> Any:
        calls.append(args)
        if args == ("rebase", "origin/deploy"):  # 상태 검사를 지난 직후에 남이 고쳤다
            _write(world, "x.txt")
        return real(root, *args)

    monkeypatch.setattr(dp, "_git", spying)
    assert run(world, session_id=SID) == 1
    _assert_restored(world, mine)
    assert _read(world["me"] / "x.txt") == "다른 창이 쓴 글\n"
    after = calls[calls.index(("rebase", "origin/deploy")) + 1:]
    assert not [args for args in after if args[0] in ("rebase", "reset", "switch")]
    assert "unstaged changes" in capsys.readouterr().err


def test_사본을_못_뜨면_되돌리지_않고_멈춘_채로_알린다(
    world: dict[str, Path], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    _conflict(world)
    calls = _when_stopped(monkeypatch, lambda: _write(world, "x.txt"))

    def broken(*_: Any, **__: Any) -> None:
        raise PermissionError("다른 프로그램이 쓰는 중")

    monkeypatch.setattr(rebase_keep.shutil, "copy2", broken)
    assert run(world, session_id=SID) == 2
    assert not [args for args in calls if args[0] in ("reset", "switch") or args[:2] in (("rebase", "--abort"), ("rebase", "--quit"))]
    assert (world["me"] / ".git" / "rebase-merge").exists()
    assert _read(world["me"] / "x.txt") == "다른 창이 쓴 글\n"
    err = capsys.readouterr().err
    assert "사본을 뜨지 못해" in err and "다른 프로그램이 쓰는 중" in err
    assert "되돌렸습니다" not in err


def test_abort_까지_실패하면_되돌리지_못했다고_알린다(
    world: dict[str, Path], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    """내 커밋이 만드는 later.txt 자리에 남이 같은 이름의 새 파일을 두면 reset --merge 도 abort 도 거절된다."""
    _conflict(world)
    calls = _when_stopped(monkeypatch, lambda: _write(world, "later.txt"))
    assert run(world, session_id=SID) == 2
    assert ("rebase", "--abort") in calls
    assert _read(world["me"] / "later.txt") == "다른 창이 쓴 글\n"
    err = capsys.readouterr().err
    assert "되돌리지 못했습니다" in err and "되돌렸습니다" not in err
    assert "지금 상태:" in err and "rebase 가 멈춰 있습니다" in err
    assert "later.txt" in err  # git 이 거절한 까닭을 그대로 보여 준다


def test_가지로_돌아가지_못하면_되돌리지_못했다고_알린다(
    world: dict[str, Path], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    _conflict(world)
    real = dp._git

    def no_switch(root: str, *args: str) -> Any:
        return real(root, *(("--version",) if args[0] == "switch" else args))  # 성공했다고 답하지만 실제로는 안 옮겨 간다

    monkeypatch.setattr(dp, "_git", no_switch)
    assert run(world, session_id=SID) == 2
    err = capsys.readouterr().err
    assert "되돌리지 못했습니다" in err and "가지에서 떨어져" in err


def test_사본은_14일이_지나면_다음_실행_때_지운다(world: dict[str, Path]) -> None:
    base = world["me"] / "docs/harness/runtime/rebase-keep"
    for name in ("20261201-090000-aaaaaaaa", "20261210-090000-bbbbbbbb", "사람이 만든 폴더"):
        (base / name).mkdir(parents=True)
        (base / name / "f.txt").write_text("x", encoding="utf-8")
    rebase_keep.prune(dp._git, str(world["me"]), now=datetime(2026, 12, 22, 9, 0, 0))
    assert sorted(p.name for p in base.iterdir()) == ["20261210-090000-bbbbbbbb", "사람이 만든 폴더"]
    (base / "20200101-000000-cccccccc").mkdir()
    assert run(world) == 0
    assert not (base / "20200101-000000-cccccccc").exists()


# --- smoke 앞에서도 남의 커밋을 본다 ---------------------------------------------------------------------------


def test_남의_커밋이면_smoke_를_돌기_전에_멈춘다(world: dict[str, Path]) -> None:
    before = origin_head(world)
    commit(world["me"], "m.txt", "mine\n")
    ran: list[str] = []
    assert run(world, skip_smoke=False, smoke=lambda root: ran.append(root) or 0, classify=foreign) == 3
    assert ran == []
    assert origin_head(world) == before


def test_smoke_도중_섞인_남의_커밋도_막는다(world: dict[str, Path]) -> None:
    before = origin_head(world)
    commit(world["me"], "m.txt", "mine\n")

    def smoke(root: str) -> int:
        commit(world["me"], "x.txt", "smoke 가 도는 사이 다른 창이 커밋\n", "남의 커밋")
        return 0

    def classify(root: str, sid: Any, extra: Any) -> Scope:
        mixed = "남의 커밋" in git(Path(root), "log", "--format=%s", "origin/deploy..HEAD")
        return Scope("foreign", "섞였습니다") if mixed else Scope("own")

    assert run(world, skip_smoke=False, smoke=smoke, classify=classify) == 3
    assert origin_head(world) == before


def test_올릴_커밋이_없으면_smoke_앞의_검사를_건너뛴다(world: dict[str, Path]) -> None:
    assert run(world, skip_smoke=False, smoke=lambda root: 0, classify=foreign) == 0
