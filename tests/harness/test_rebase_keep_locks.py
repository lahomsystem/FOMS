"""되돌리는 도중에 끼어드는 일(잠금 · 다시 하기 · 다른 창의 커밋과 rebase) 시험 — rebase_keep.

검토 원장 2026-12-22-push-ledger-guard-fixes-review-ledger.md "묶음 나".
"""
from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

import pytest
from deploy_push_support import (  # noqa: F401 — world 는 pytest 장치
    ME,
    SID,
    _assert_restored,
    _conflict,
    _is_rebase,
    _keep,
    _read,
    _when_stopped,
    _write,
    commit,
    dp,
    git,
    run,
    world,
)

import rebase_keep  # deploy_push_support 가 tools/harness 를 경로에 넣은 뒤라야 찾는다


def _lock(w: dict[str, Path]) -> Path:
    return w["me"] / ".git" / "index.lock"


def _no_wait(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(rebase_keep.time, "sleep", lambda _: None)


def test_잠금을_기다리는_사이에_쓴_글도_사본에_남는다(
    world: dict[str, Path], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    """나-2. 앞서 뜬 사본은 새 글로 바꾸고, 그 사이 원래대로 돌아간 파일의 사본은 지우지 않는다."""
    mine = _conflict(world)

    def edit() -> None:
        _write(world, "m.txt", "먼저 쓴 글\n")
        _write(world, "x.txt", "곧 되돌릴 글\n")

    tries: list[int] = []

    def before(args: tuple[str, ...]) -> None:
        if args[0] == "reset":
            tries.append(1)
            if len(tries) == 1:
                _lock(world).write_text("", encoding="utf-8")

    def waiting(_: float) -> None:
        _lock(world).unlink()
        git(world["me"], "checkout", "--", "x.txt")
        _write(world, "a.txt", "부딪힌 파일에 쓴 글\n")
        for name in ("m.txt", "d.txt"):
            _write(world, name, "기다리는 사이 쓴 글\n")
            git(world["me"], "add", name)

    monkeypatch.setattr(rebase_keep.time, "sleep", waiting)
    _when_stopped(monkeypatch, edit, before)
    assert run(world, session_id=SID) == 2
    _assert_restored(world, mine)
    assert len(tries) == 2
    keep = _keep(world)
    assert _read(keep / "m.txt") == _read(keep / "d.txt") == "기다리는 사이 쓴 글\n"
    assert _read(keep / "a.txt") == "부딪힌 파일에 쓴 글\n"
    assert _read(keep / "x.txt") == "곧 되돌릴 글\n"
    line = next(row for row in capsys.readouterr().err.splitlines() if "보이는 파일" in row)
    assert all(name in line for name in ("a.txt", "d.txt", "m.txt"))


@pytest.mark.parametrize("moment", [("merge-tree",), ("rebase", "--abort")])
def test_남의_것을_세는_사이와_abort_앞에서_쓴_글도_사본에_남는다(
    world: dict[str, Path], monkeypatch: pytest.MonkeyPatch, moment: tuple[str, ...],
) -> None:
    """나-2. abort 는 reset --merge 가 거절된 다음 차례라, 거절된 뒤 첫 git 명령 앞에서 쓴 것으로 꾸민다."""
    mine = _conflict(world)
    refused: list[int] = []

    def before(args: tuple[str, ...]) -> None:
        hit = bool(refused) if moment[0] == "rebase" else args[0] == "merge-tree"
        if args[0] == "reset":
            refused.append(1)
        if hit and not (world["me"] / "new.txt").exists():
            _write(world, "new.txt")
            git(world["me"], "add", "new.txt")

    calls = _when_stopped(monkeypatch, lambda: _write(world, "d.txt"), before)
    assert run(world, session_id=SID) == 2
    _assert_restored(world, mine)
    assert ("rebase", "--abort") in calls
    assert _read(_keep(world) / "new.txt") == "다른 창이 쓴 글\n"


def test_다시_뜨는_사본이_실패해도_되돌리지_않고_멈춘다(
    world: dict[str, Path], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    _conflict(world)
    _no_wait(monkeypatch)
    real = rebase_keep.shutil.copy2

    def copy2(source: Any, target: Any, **kw: Any) -> Any:
        if _lock(world).exists():
            raise PermissionError("다른 프로그램이 쓰는 중")
        return real(source, target, **kw)

    def before(args: tuple[str, ...]) -> None:
        if args[0] == "reset":
            _lock(world).write_text("", encoding="utf-8")
            _write(world, "x.txt", "나중 글\n")

    monkeypatch.setattr(rebase_keep.shutil, "copy2", copy2)
    calls = _when_stopped(monkeypatch, lambda: _write(world, "x.txt", "먼저 글\n"), before)
    assert run(world, session_id=SID) == 2
    assert len([args for args in calls if args[0] == "reset"]) == 1 and ("rebase", "--abort") not in calls
    assert _read(world["me"] / "x.txt") == "나중 글\n"
    assert _read(_keep(world) / "x.txt") == "먼저 글\n"
    err = capsys.readouterr().err
    assert "사본을 뜨지 못해" in err and f"rebase-keep/{_keep(world).name}/" in err


def _stop_after_checkout(w: dict[str, Path]) -> None:
    """deploy 커밋으로 옮겨 간 직후 남의 수정이 생겨 rebase 가 멈추게 한다(12-21 꼴)."""
    hook = w["me"] / ".git" / "hooks" / "post-checkout"
    hook.write_text(
        "#!/bin/sh\n[ -f .git/once ] && exit 0\ntouch .git/once\nprintf 'other window\\n' > x.txt\n",
        encoding="utf-8", newline="\n",
    )
    hook.chmod(0o755)


def test_멈춘_사이_남이_커밋하면_그_번호와_다시_얹는_법을_알린다(
    world: dict[str, Path], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    """나-3. 고쳐 쓴(amend) 커밋은 마지막 것만 알린다."""
    mine = _conflict(world)
    _stop_after_checkout(world)
    shas: list[str] = []

    def edit() -> None:
        shas.append(commit(world["me"], "x.txt", "초안\n", "초안"))
        _write(world, "x.txt")
        git(world["me"], "commit", "-q", "-a", "--amend", "-m", "다른 창의 커밋")
        shas.append(git(world["me"], "rev-parse", "HEAD"))

    _when_stopped(monkeypatch, edit)
    assert run(world, session_id=SID) == 2
    _assert_restored(world, mine)
    err = capsys.readouterr().err
    draft, last = (sha[:12] for sha in shas)
    assert f"가지(deploy)에서 빠졌습니다: {last}(다른 창의 커밋)" in err and draft not in err
    assert f"`git cherry-pick {last}`" in err
    git(world["me"], "cherry-pick", last)
    assert _read(world["me"] / "x.txt") == "다른 창이 쓴 글\n"


def test_맞추기_전에_있던_커밋은_빠졌다고_알리지_않는다(
    world: dict[str, Path], capsys: pytest.CaptureFixture[str],
) -> None:
    _conflict(world)
    git(world["me"], "commit", "-q", "--amend", "-m", "고쳐 쓴 커밋")
    assert run(world, session_id=SID) == 2
    assert "cherry-pick" not in capsys.readouterr().err


def _do_what_it_says(w: dict[str, Path], err: str) -> list[str]:
    """알림이 시킨 줄을 그대로 따라 한다."""
    lines = [row.strip() for row in err.splitlines() if row.startswith("  git ")]
    for line in lines:
        git(w["me"], *line.split()[1:])
    return [" ".join(line.split()[1:3]) for line in lines]


def test_잠금이_끝내_안_풀리면_abort_하지_않고_할_일을_알린다(
    world: dict[str, Path], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    """나-4. 잠금은 abort 바로 앞에서 풀릴 수 있다 — 넘어가면 남의 글이 폴더에서 사라진다."""
    mine = _conflict(world)
    _no_wait(monkeypatch)

    def before(args: tuple[str, ...]) -> None:
        if args[0] == "reset":
            _lock(world).write_text("", encoding="utf-8")
        elif args == ("rebase", "--abort"):
            _lock(world).unlink()

    calls = _when_stopped(monkeypatch, lambda: _write(world, "x.txt"), before)
    assert run(world, session_id=SID) == 2
    assert ("rebase", "--abort") not in calls
    assert (world["me"] / ".git" / "rebase-merge").exists()
    assert _read(world["me"] / "x.txt") == _read(_keep(world) / "x.txt") == "다른 창이 쓴 글\n"
    err = capsys.readouterr().err
    assert "되돌리지 못했습니다" in err and f"rebase-keep/{_keep(world).name}/" in err
    _lock(world).unlink()
    monkeypatch.undo()
    assert _do_what_it_says(world, err) == ["reset --merge", "rebase --quit", "switch deploy"]
    _assert_restored(world, mine)
    assert _read(world["me"] / "x.txt") == "다른 창이 쓴 글\n"


@pytest.mark.parametrize("step", [("rebase", "--quit"), ("switch", "deploy")])
def test_quit_과_switch_도_잠금이_풀리면_다시_한다(
    world: dict[str, Path], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], step: tuple[str, ...],
) -> None:
    """나-5. `--quit` 은 index 를 잠그지 않아 진짜 잠금으로는 못 막으므로 git 이 거절한 것처럼 답을 꾸민다."""
    mine = _conflict(world)
    _no_wait(monkeypatch)
    tries: list[int] = []

    def before(args: tuple[str, ...]) -> Any:
        if args == step:
            tries.append(1)
            if len(tries) < 3:
                return subprocess.CompletedProcess(args, 128, "", "fatal: Unable to create '.git/index.lock': File exists.")
        return None

    _when_stopped(monkeypatch, lambda: None, before)
    assert run(world, session_id=SID) == 2
    _assert_restored(world, mine)
    assert len(tries) == 3
    assert "올리기 전 상태로 되돌렸습니다" in capsys.readouterr().err


def test_switch_만_끝내_못_하면_그_명령_하나만_하면_된다고_알린다(
    world: dict[str, Path], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    mine = _conflict(world)
    _no_wait(monkeypatch)
    _when_stopped(
        monkeypatch, lambda: _write(world, "x.txt"),
        lambda args: _lock(world).write_text("", encoding="utf-8") and None if args[0] == "switch" else None,
    )
    assert run(world, session_id=SID) == 2
    err = capsys.readouterr().err
    assert "`git switch deploy` 하나만 하면 됩니다" in err
    _lock(world).unlink()
    git(world["me"], "switch", "-q", "deploy")
    _assert_restored(world, mine)
    assert _read(world["me"] / "x.txt") == "다른 창이 쓴 글\n"


def test_남의_것을_세지_못하면_고쳐진_파일을_모두_알리고_이어_간다(
    world: dict[str, Path], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    """나-6."""
    mine = _conflict(world)

    def before(args: tuple[str, ...]) -> Any:
        broken = args[0] == "diff" and "--diff-filter=D" not in args
        return subprocess.CompletedProcess(args, 128, "", "fatal: boom") if broken else None

    _when_stopped(monkeypatch, lambda: _write(world, "x.txt"), before)
    assert run(world, session_id=SID) == 2
    _assert_restored(world, mine)
    assert _read(world["me"] / "x.txt") == _read(_keep(world) / "x.txt") == "다른 창이 쓴 글\n"
    err = capsys.readouterr().err
    line = next(row for row in err.splitlines() if "보이는 파일" in row)
    assert "a.txt" in line and "x.txt" in line and "사본을 뜨지 못해" not in err


def test_다른_창이_먼저_시작한_rebase_는_건드리지_않는다(
    world: dict[str, Path], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    """나-7. 상태 검사를 지난 직후에 다른 창이 손으로 rebase 를 시작해 풀고 있다."""
    _conflict(world)

    def before(args: tuple[str, ...]) -> None:
        if _is_rebase(args):
            subprocess.run(["git", *ME, "rebase", "origin/deploy"], cwd=world["me"], capture_output=True)
            _write(world, "a.txt", "손으로 푼 내용\n")
            git(world["me"], "add", "a.txt")

    calls = _when_stopped(monkeypatch, lambda: None, before)
    assert run(world, session_id=SID) == 2
    assert not [args for args in calls if args[0] in ("reset", "switch") or args[:2] in (("rebase", "--abort"), ("rebase", "--quit"))]
    assert (world["me"] / ".git" / "rebase-merge").exists()
    assert _read(world["me"] / "a.txt") == "손으로 푼 내용\n"
    err = capsys.readouterr().err
    assert "다른 창이 먼저 시작한 rebase" in err and "되돌렸습니다" not in err


def test_autostash_가_켜진_PC_에서도_남의_수정을_stash_로_옮기지_않는다(
    world: dict[str, Path], monkeypatch: pytest.MonkeyPatch,
) -> None:
    """나-8. 상태 검사를 지난 직후에 남이 고치면 rebase 가 거절돼야 한다."""
    _conflict(world)
    git(world["me"], "config", "rebase.autoStash", "true")
    _when_stopped(monkeypatch, lambda: None, lambda args: _write(world, "x.txt") if _is_rebase(args) else None)
    assert run(world, session_id=SID) == 1
    assert _read(world["me"] / "x.txt") == "다른 창이 쓴 글\n"
    assert git(world["me"], "stash", "list") == ""


def test_폴더에서_지운_새_파일을_폴더에_있다고_하지_않는다(
    world: dict[str, Path], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    """나-10. `git add` 한 판은 `_staged/` 에 있다."""
    _conflict(world)

    def edit() -> None:
        _write(world, "new.txt")
        git(world["me"], "add", "new.txt")
        (world["me"] / "new.txt").unlink()

    _when_stopped(monkeypatch, edit)
    assert run(world, session_id=SID) == 2
    err = capsys.readouterr().err
    assert "보이는 파일: new.txt\n  폴더에서 지워진 그대로입니다.\n" in err
    assert _read(_keep(world) / "_staged" / "new.txt") == "다른 창이 쓴 글\n"


def test_되돌린_뒤_파일을_읽지_못해도_알림은_끝까지_나온다(
    world: dict[str, Path], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    mine = _conflict(world)

    def busy(*_: Any, **__: Any) -> bool:
        raise PermissionError("다른 프로그램이 쓰는 중")

    def before(args: tuple[str, ...]) -> None:
        if args == ("rebase", "--abort"):  # 사본은 이미 떴다
            monkeypatch.setattr(rebase_keep.filecmp, "cmp", busy)
            # 못 읽는 파일은 `git status` 에도 고쳐진 것으로 나온다. 그것만 믿고 "그대로 있다"고 하면 안 된다
            monkeypatch.setattr(rebase_keep, "_changed", lambda *_: {"d.txt": " M"})

    _when_stopped(monkeypatch, lambda: _write(world, "d.txt"), before)
    assert run(world, session_id=SID) == 2
    _assert_restored(world, mine)
    assert "보이는 파일: d.txt\n  지금 폴더에 있는지 확인하지 못했습니다" in capsys.readouterr().err
