"""되돌리는 명령이 반쯤 되다 말거나 다른 창이 끼어든 뒤에도 남의 글을 지키고 사실대로 알리는지 시험 — rebase_keep.

검토 원장 2026-12-22-push-ledger-guard-fixes-review-ledger.md "다시 검토 — 고친 판" 나2-1 ~ 나2-5.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import pytest
from deploy_push_support import (  # noqa: F401 — world 는 pytest 장치
    SID,
    _assert_restored,
    _conflict,
    _do_what_it_says,
    _is_rebase,
    _keep,
    _read,
    _when_stopped,
    _write,
    commit,
    git,
    run,
    world,
)

import rebase_keep  # deploy_push_support 가 tools/harness 를 경로에 넣은 뒤라야 찾는다

_GONE = "  되돌리면서 폴더에서는 사라졌습니다. 아래 사본에서 꺼내세요.\n"
_LATE = "  되돌리는 도중에도 다른 창이 고쳤습니다. 지금 폴더의 글이 맞는지 아래 사본과 견줘 보세요.\n"
_only_windows = pytest.mark.skipif(os.name != "nt", reason="열어 둔 파일을 git 이 못 바꾸는 것은 윈도에서만 난다")


def _world2(w: dict[str, Path], cfg: bool = True) -> str:
    """b.txt · z.txt 는 deploy 에서도 바뀐다. `cfg` 면 deploy 가 cfg.json 을 추적에서 빼 무시 목록에 넣었다. 내 커밋 번호를 돌려준다."""
    for name in ("b.txt", "z.txt", *(["cfg.json"] if cfg else [])):
        commit(w["other"], name, "처음 글\n")
    git(w["other"], "push", "-q", "origin", "deploy")
    git(w["me"], "pull", "-q", "origin", "deploy")
    if cfg:
        git(w["other"], "rm", "-q", "cfg.json")
        commit(w["other"], ".gitignore", "cfg.json\n")
    for name in ("b.txt", "z.txt"):
        commit(w["other"], name, "deploy 에서 바뀜\n")
    commit(w["other"], "a.txt", "other\n")
    git(w["other"], "push", "-q", "origin", "deploy")
    return commit(w["me"], "a.txt", "mine\n")


def _lock(w: dict[str, Path], name: str = "index.lock") -> Path:
    return w["me"] / ".git" / name


def _resets(calls: list[tuple[str, ...]]) -> int:
    return len([args for args in calls if args[0] == "reset"])


def test_HEAD_잠금으로_반쯤_된_뒤_다시_떠도_앞_사본을_덮지_않는다(
    world: dict[str, Path], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    """나2-1 ㄱ. 첫 `reset --merge` 가 폴더를 처음 커밋 모습으로 바꿔 놓고 HEAD 만 못 옮긴다."""
    mine = _world2(world)
    lock = _lock(world, "HEAD.lock")

    def edit() -> None:
        _write(world, "a.txt", "손으로 푼 글\n")
        _write(world, "cfg.json")
        lock.write_text("", encoding="utf-8")

    monkeypatch.setattr(rebase_keep.time, "sleep", lambda _: lock.unlink(missing_ok=True))
    calls = _when_stopped(monkeypatch, edit)
    assert run(world, session_id=SID) == 2
    _assert_restored(world, mine)
    assert _resets(calls) == 2
    keep = _keep(world)
    assert _read(keep / "a.txt") == "손으로 푼 글\n"
    assert _read(keep / "cfg.json") == "다른 창이 쓴 글\n"
    assert not (keep / "_v2").exists() and not (keep / "z.txt").exists()  # git 이 되돌리며 쓴 글은 사본으로 뜨지 않는다
    err = capsys.readouterr().err
    assert "그대로 있습니다" not in err
    assert "보이는 파일: a.txt, cfg.json\n" + _GONE in err


@_only_windows
def test_열린_파일_때문에_반쯤_된_뒤_abort_로_되돌아가도_사본은_그대로다(
    world: dict[str, Path], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    """나2-1 ㄴ. `reset --merge` 가 a.txt · b.txt 를 바꿔 놓고 z.txt 에서 실패한다. abort 앞에서 그 프로그램이 닫힌다."""
    mine = _world2(world, cfg=False)
    held: list[Any] = []

    def edit() -> None:
        _write(world, "a.txt", "손으로 푼 글\n")
        held.append(open(world["me"] / "z.txt", encoding="utf-8"))

    calls = _when_stopped(monkeypatch, edit, lambda args: held[0].close() if args == ("rebase", "--abort") else None)
    try:
        assert run(world, session_id=SID) == 2
    finally:
        held[0].close()
    assert ("rebase", "--abort") in calls
    _assert_restored(world, mine)
    keep = _keep(world)
    assert _read(keep / "a.txt") == "손으로 푼 글\n" and not (keep / "_v2").exists()
    err = capsys.readouterr().err
    assert "올리기 전 상태로 되돌렸습니다" in err and "그대로 있습니다" not in err
    assert "보이는 파일: a.txt\n" + _GONE in err


@_only_windows
def test_열린_파일_때문에_abort_까지_막혀도_사본은_그대로이고_알림대로_하면_되돌아간다(
    world: dict[str, Path], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    """나2-1 ㄴ · 나2-4. 반쯤 된 폴더에서는 `reset --merge` 가 git 이 스스로 바꿔 둔 b.txt 에 걸리므로 그것부터 풀게 한다."""
    mine = _world2(world)
    held: list[Any] = []

    def edit() -> None:
        _write(world, "a.txt", "손으로 푼 글\n")
        _write(world, "cfg.json")
        held.append(open(world["me"] / "z.txt", encoding="utf-8"))

    calls = _when_stopped(monkeypatch, edit)
    try:
        assert run(world, session_id=SID) == 2
    finally:
        held[0].close()
    assert ("rebase", "--abort") in calls and (world["me"] / ".git" / "rebase-merge").exists()
    keep = _keep(world)
    assert _read(keep / "a.txt") == "손으로 푼 글\n" and _read(keep / "cfg.json") == "다른 창이 쓴 글\n"
    assert not (keep / "_v2").exists()
    err = capsys.readouterr().err
    assert "되돌리지 못했습니다" in err and "그대로 있습니다" not in err
    assert "보이는 파일: a.txt, cfg.json\n" + _GONE in err
    assert "막은 파일: cfg.json" in err and "`git rebase --abort` 는 쓰지 마세요" in err
    monkeypatch.undo()
    (world["me"] / "cfg.json").rename(world["me"] / "cfg.json.치움")
    assert _do_what_it_says(world, err) == ["restore --staged", "reset --merge", "rebase --quit", "switch deploy"]
    _assert_restored(world, mine)
    assert [_read(world["me"] / name) for name in ("b.txt", "z.txt", "cfg.json")] == ["처음 글\n"] * 3


def test_기다리는_사이_다른_창이_rebase_를_마치면_되돌리지_않는다(
    world: dict[str, Path], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    """나2-2. `reset --merge` 를 다시 부르면 가지가 처음 커밋으로 끌려가 다른 창이 푼 글이 사라진다."""
    _conflict(world)
    lock = _lock(world)

    def waiting(_: float) -> None:
        if lock.exists():
            lock.unlink()
            _write(world, "a.txt", "다른 창이 공들여 푼 글\n")
            git(world["me"], "add", "a.txt")
            git(world["me"], "-c", "core.editor=true", "rebase", "--continue")

    monkeypatch.setattr(rebase_keep.time, "sleep", waiting)
    calls = _when_stopped(monkeypatch, lambda: lock.write_text("", encoding="utf-8"))
    assert run(world, session_id=SID) == 2
    assert _resets(calls) == 1
    assert not [args for args in calls if args[0] == "switch" or args[:2] in (("rebase", "--abort"), ("rebase", "--quit"))]
    assert _read(world["me"] / "a.txt") == "다른 창이 공들여 푼 글\n"
    assert git(world["me"], "symbolic-ref", "--short", "HEAD") == "deploy"
    assert git(world["me"], "rev-list", "--count", "HEAD..origin/deploy") == "0"  # 다른 창이 마친 rebase 결과가 그대로다
    err = capsys.readouterr().err
    assert "되돌리지 않고 그대로 두었습니다" in err and "되돌렸습니다" not in err
    assert f"rebase-keep/{_keep(world).name}/" in err
    assert not [row for row in err.splitlines() if row.startswith("  git ")] and "rebase --quit" not in err


def test_세고_난_뒤_첫_사본_앞에_부딪힌_파일을_고쳐도_알림에_나온다(
    world: dict[str, Path], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    """나2-3. 상태 글자가 `UU` 그대로라 글을 견줘야 알 수 있다."""
    mine = _conflict(world)
    seen: list[str] = []

    def before(args: tuple[str, ...]) -> None:
        if args[0] == "status" and "-z" in args and "merge-tree" in seen and "edit" not in seen:
            _write(world, "a.txt", "세고 난 뒤 고친 글\n")
            seen.append("edit")
        seen.append(args[0])

    _when_stopped(monkeypatch, lambda: None, before)
    assert run(world, session_id=SID) == 2
    _assert_restored(world, mine)
    assert _read(_keep(world) / "a.txt") == "세고 난 뒤 고친 글\n"
    assert "보이는 파일: a.txt\n" + _GONE in capsys.readouterr().err


@pytest.mark.parametrize("name", ["a.txt", "d.txt"])
def test_지웠다가_기다리는_사이_다시_쓴_파일은_되살아났다고_하지_않는다(
    world: dict[str, Path], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], name: str,
) -> None:
    """나2-3 · 나2-5 (가). 다시 쓴 글은 사본에만 있다. a.txt 는 부딪힌 파일, d.txt 는 deploy 에서도 바뀐 파일이다."""
    mine = _conflict(world)
    lock = _lock(world)

    def edit() -> None:
        (world["me"] / name).unlink()
        lock.write_text("", encoding="utf-8")

    def waiting(_: float) -> None:
        _write(world, name, "다시 쓴 글\n")
        lock.unlink(missing_ok=True)

    monkeypatch.setattr(rebase_keep.time, "sleep", waiting)
    _when_stopped(monkeypatch, edit)
    assert run(world, session_id=SID) == 2
    _assert_restored(world, mine)
    assert _read(_keep(world) / name) == "다시 쓴 글\n"
    err = capsys.readouterr().err
    assert "되살아났습니다" not in err
    assert f"보이는 파일: {name}\n" + _LATE in err


def test_남이_부딪힌_파일을_지운_것도_알림에_나온다(
    world: dict[str, Path], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    """나2-3 과 같은 뿌리. 지운 파일은 사본이 없으니 알림에서 빠지면 아무도 모른다."""
    mine = _conflict(world)
    _when_stopped(monkeypatch, lambda: (world["me"] / "a.txt").unlink())
    assert run(world, session_id=SID) == 2
    _assert_restored(world, mine)
    assert "보이는 파일: a.txt\n  다른 창이 지웠던 파일이 되돌리면서 되살아났습니다.\n" in capsys.readouterr().err


def test_abort_까지_막히면_abort_하지_말라고_알리고_알림대로_하면_되돌아간다(
    world: dict[str, Path], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    """나2-4. `git status` 가 권하는 `git rebase --abort` 를 따르면 알림 뒤에 더 쓴 글이 어디에도 안 남는다."""
    mine = _conflict(world)
    _when_stopped(monkeypatch, lambda: (_write(world, "later.txt"), _write(world, "x.txt")))
    assert run(world, session_id=SID) == 2
    err = capsys.readouterr().err
    assert "되돌리지 못했습니다" in err and "손으로 되돌린 뒤" not in err
    assert "막은 파일: later.txt" in err and "`git rebase --abort` 는 쓰지 마세요" in err
    monkeypatch.undo()
    _write(world, "x.txt", "알림 뒤에 더 쓴 글\n")
    (world["me"] / "later.txt").rename(world["me"] / "later.txt.치움")
    assert _do_what_it_says(world, err) == ["reset --merge", "rebase --quit", "switch deploy"]
    _assert_restored(world, mine)
    assert _read(world["me"] / "x.txt") == "알림 뒤에 더 쓴 글\n"
    assert _read(world["me"] / "later.txt") == "later\n"


def _other_commits(w: dict[str, Path], how: str) -> str:
    """다른 창이 이 폴더의 가지 끝을 옮긴다: 새 커밋(commit) · 고쳐 쓴 커밋(amend) · 받은 패치(am) · 받아 온 커밋(merge)."""
    if how == "commit":
        return commit(w["me"], "n.txt", "새 글\n", "다른 창 커밋")
    if how == "amend":
        git(w["me"], "commit", "-q", "--amend", "-m", "다른 창 커밋")
    elif how == "merge":  # 남이 만든 커밋을 그대로 받아 가지를 앞으로 옮긴다(reflog 에는 커밋으로 남지 않는다)
        made = git(w["me"], "commit-tree", "HEAD^{tree}", "-p", "HEAD", "-m", "다른 창 커밋")
        git(w["me"], "merge", "-q", "--ff-only", made)
    else:
        commit(w["other"], "n.txt", "새 글\n", "다른 창 커밋")
        patch = git(w["other"], "format-patch", "-1", "-o", ".git/patches")
        git(w["me"], "am", "-q", str(w["other"] / patch))
    return git(w["me"], "rev-parse", "HEAD")


@pytest.mark.parametrize("how", ["commit", "amend", "am", "merge"])
def test_맞추기_직전에_남이_한_커밋은_되돌리라고_하지_않는다(
    world: dict[str, Path], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], how: str,
) -> None:
    """나2-5 (나). 가지 끝이 다른 창이 한 커밋이면 다 되돌려진 것이다. 처음 커밋으로 맞추면 그 커밋이 빠진다."""
    _conflict(world)
    shas: list[str] = []

    def before(args: tuple[str, ...]) -> None:
        if _is_rebase(args):
            shas.append(_other_commits(world, how))

    _when_stopped(monkeypatch, lambda: None, before)
    assert run(world, session_id=SID) == 2
    _assert_restored(world, shas[0])
    assert how in ("amend", "merge") or _read(world["me"] / "n.txt") == "새 글\n"
    err = capsys.readouterr().err
    assert "올리기 전 상태로 되돌렸습니다" in err
    assert "되돌리지 못했습니다" not in err and "손으로 되돌린 뒤" not in err and "cherry-pick" not in err
    if how == "merge":
        assert f"앞으로 옮겨 놓았습니다(지금 커밋 {shas[0][:12]})" in err
    else:
        assert f"얹혀 있습니다: {shas[0][:12]}(다른 창 커밋)" in err
    assert "남의 커밋이니 지우지 말고 그대로 두세요" in err


def test_git_add_한_판도_기다리는_사이_바뀌면_앞_판을_덮지_않는다(
    world: dict[str, Path], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    """나2-1 과 같은 뿌리. 폴더의 글도 `git add` 한 글도 판마다 따로 남는다."""
    mine = _conflict(world)
    lock = _lock(world)

    def edit() -> None:
        _write(world, "x.txt", "올린 첫 글\n")
        git(world["me"], "add", "x.txt")
        _write(world, "x.txt", "폴더 첫 글\n")
        lock.write_text("", encoding="utf-8")

    def waiting(_: float) -> None:
        if lock.exists():
            lock.unlink()
            git(world["me"], "add", "x.txt")
            _write(world, "x.txt", "폴더 둘째 글\n")

    monkeypatch.setattr(rebase_keep.time, "sleep", waiting)
    _when_stopped(monkeypatch, edit)
    assert run(world, session_id=SID) == 2
    _assert_restored(world, mine)
    keep = _keep(world)
    assert [_read(keep / part / "x.txt") for part in ("", "_v2", "_staged", "_staged/_v2")] == [
        "폴더 첫 글\n", "폴더 둘째 글\n", "올린 첫 글\n", "폴더 첫 글\n",
    ]
    err = capsys.readouterr().err
    assert "보이는 파일: x.txt\n" + _LATE in err
    assert "_v2/" in err and "_staged/" in err
