"""멈춘 rebase 되돌리기(rebase_keep) 시험 — 다른 창의 글은 폴더나 사본 중 한 곳에는 꼭 남는다.

설계서 2026-12-22-push-ledger-guard-fixes_SPEC.md §2.1 의 표를 한 줄씩 확인한다.
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import pytest
from deploy_push_support import (  # noqa: F401 — world 는 pytest 장치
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
        if _is_rebase(args):  # 상태 검사를 지난 직후에 남이 고쳤다
            _write(world, "x.txt")
        return real(root, *args)

    monkeypatch.setattr(dp, "_git", spying)
    assert run(world, session_id=SID) == 1
    _assert_restored(world, mine)
    assert _read(world["me"] / "x.txt") == "다른 창이 쓴 글\n"
    after = calls[[_is_rebase(args) for args in calls].index(True) + 1:]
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


# --- 되돌리는 도중에 끼어드는 일: 검토 원장 2026-12-22-push-ledger-guard-fixes-review-ledger.md "묶음 나" -----------------


def _conflict_untracked(w: dict[str, Path]) -> str:
    """deploy 가 추적에서 빼고 무시 목록에 넣은 파일이 내 처음 커밋에는 있는 꼴. later.log 는 내 뒤쪽 커밋이 만든다."""
    (w["other"] / "box").mkdir()
    for name in ("cfg.json", "foo", "box/in.txt"):
        commit(w["other"], name, "처음 글\n")
    git(w["other"], "push", "-q", "origin", "deploy")
    git(w["me"], "pull", "-q", "origin", "deploy")
    git(w["other"], "rm", "-q", "cfg.json", "foo", "box/in.txt")
    commit(w["other"], ".gitignore", "cfg.json\nfoo/\nbox\n*.log\n")
    commit(w["other"], "a.txt", "other\n")
    git(w["other"], "push", "-q", "origin", "deploy")
    commit(w["me"], "a.txt", "mine\n")
    return commit(w["me"], "later.log", "내 글\n")


@pytest.mark.parametrize("name", ["cfg.json", "later.log", "foo/n.txt", "box"])
def test_무시_목록에_든_파일이_덮여도_사본과_알림이_남는다(
    world: dict[str, Path], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], name: str,
) -> None:
    """차례로: 추적에서 뺀 파일 · 내 뒤쪽 커밋과 같은 이름 · 파일이 있던 자리의 폴더 · 폴더가 있던 자리의 파일(나-1)."""
    mine = _conflict_untracked(world)
    _when_stopped(monkeypatch, lambda: _write(world, name))
    assert run(world, session_id=SID) == 2
    _assert_restored(world, mine)
    assert _read(_keep(world) / name) == "다른 창이 쓴 글\n"
    assert (
        f"보이는 파일: {name}\n  되돌리면서 폴더에서는 사라졌습니다. 아래 사본에서 꺼내세요.\n" in capsys.readouterr().err
    )


def test_deploy_가_파일을_폴더로_바꾸거나_이름의_대소문자를_바꾼_것은_남의_것으로_치지_않는다(
    world: dict[str, Path], capsys: pytest.CaptureFixture[str],
) -> None:
    for name in ("foo", "Case.txt"):
        commit(world["other"], name, "처음 글\n")
    git(world["other"], "push", "-q", "origin", "deploy")
    git(world["me"], "pull", "-q", "origin", "deploy")
    git(world["other"], "rm", "-q", "foo")
    git(world["other"], "mv", "Case.txt", "case.txt")
    (world["other"] / "foo").mkdir()
    commit(world["other"], "foo/n.txt", "deploy 글\n")
    commit(world["other"], "a.txt", "other\n")
    git(world["other"], "push", "-q", "origin", "deploy")
    mine = commit(world["me"], "a.txt", "mine\n")
    assert run(world, session_id=SID) == 2
    _assert_restored(world, mine)
    assert "다른 창" not in capsys.readouterr().err
