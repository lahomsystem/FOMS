"""push_lock(올리기 줄 서기) 시험 — 설계서 docs/specs/2026-12-09-push-queue-lean-smoke_SPEC.md §1.

Windows 이름 붙은 뮤텍스는 프로세스가 달라야 서로 막는다(같은 프로세스 · 스레드는 다시 잡힌다). 그래서 잡는 쪽을 자식 프로세스로 띄운다.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

HARNESS = Path(__file__).resolve().parents[2] / "tools" / "harness"
if str(HARNESS) not in sys.path:
    sys.path.insert(0, str(HARNESS))

import push_lock  # noqa: E402

WINDOWS_ONLY = pytest.mark.skipif(sys.platform != "win32", reason="Windows 이름 붙은 뮤텍스 전용")

# 자식 프로세스: 잠금을 잡고 HELD 를 알린 뒤 표준 입력 한 줄을 기다렸다 푼다. 못 잡으면 NOT_HELD.
_HOLDER = (
    "import sys; sys.path.insert(0, sys.argv[1]); from push_lock import push_lock\n"
    "with push_lock(float(sys.argv[2])) as held:\n"
    "    print('HELD' if held else 'NOT_HELD', flush=True)\n"
    "    if held and len(sys.argv) > 3:\n"
    "        sys.stdin.readline()\n"
)


def _git_init(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-q"], cwd=path, check=True)
    return path


def _spawn(repo: Path, timeout_s: float, *, hold: bool) -> subprocess.Popen[str]:
    args = [sys.executable, "-c", _HOLDER, str(HARNESS), str(timeout_s)] + (["hold"] if hold else [])
    return subprocess.Popen(
        args, cwd=repo, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )


def _first_line(proc: subprocess.Popen[str]) -> str:
    assert proc.stdout is not None
    return proc.stdout.readline().strip()


@WINDOWS_ONLY
def test_두_프로세스가_차례로_잡는다(tmp_path: Path) -> None:
    repo = _git_init(tmp_path / "repo")
    first = _spawn(repo, 5, hold=True)
    try:
        assert _first_line(first) == "HELD"
        info = json.loads((repo / ".git" / push_lock.INFO_NAME).read_text(encoding="utf-8"))
        assert info["pid"] == first.pid
        second = _spawn(repo, 1, hold=False)  # 첫째가 쥔 동안은 시간 안에 못 잡는다
        out, err = second.communicate(timeout=30)
        assert out.strip() == "NOT_HELD"
        assert "다른 창이 올리는 중" in err and f"PID {first.pid}" in err
        assert "줄을 서지 않고 진행" in err
        first.stdin.write("\n")  # type: ignore[union-attr]
        first.stdin.flush()  # type: ignore[union-attr]
        first.wait(timeout=30)
        assert not (repo / ".git" / push_lock.INFO_NAME).exists()  # 풀 때 정보 파일을 지운다
        third = _spawn(repo, 5, hold=False)
        assert third.communicate(timeout=30)[0].strip() == "HELD"
    finally:
        first.kill()


@WINDOWS_ONLY
def test_기다리는_중에_잡은_프로세스가_죽으면_버려진_뮤텍스도_잡는다(tmp_path: Path) -> None:
    """WAIT_ABANDONED(0x80)는 기다리다가 쥔 쪽이 죽을 때만 나온다 — 먼저 대기시킨 뒤에 죽인다."""
    repo = _git_init(tmp_path / "repo")
    holder = _spawn(repo, 5, hold=True)
    waiter = None
    try:
        assert _first_line(holder) == "HELD"
        waiter = _spawn(repo, 30, hold=False)
        assert waiter.stderr is not None
        assert "다른 창이 올리는 중" in waiter.stderr.readline()  # 대기에 들어간 것을 확인한 뒤에
        holder.kill()
        holder.wait(timeout=30)
        out, err = waiter.communicate(timeout=60)
        assert out.strip() == "HELD", err
        assert "앞 창이 끝났습니다" in err
    finally:
        holder.kill()
        if waiter is not None:
            waiter.kill()


@WINDOWS_ONLY
def test_잡은_프로세스를_죽이면_다음이_바로_잡는다(tmp_path: Path) -> None:
    repo = _git_init(tmp_path / "repo")
    holder = _spawn(repo, 5, hold=True)
    try:
        assert _first_line(holder) == "HELD"
        holder.kill()
        holder.wait(timeout=30)
        nxt = _spawn(repo, 5, hold=False)  # 죽은 뒤에 오면 그냥 잡힌다
        out, _err = nxt.communicate(timeout=30)
        assert out.strip() == "HELD"
    finally:
        holder.kill()


@WINDOWS_ONLY
def test_저장소가_다르면_서로_막지_않는다(tmp_path: Path) -> None:
    a = _git_init(tmp_path / "a")
    b = _git_init(tmp_path / "b")
    holder = _spawn(a, 5, hold=True)
    try:
        assert _first_line(holder) == "HELD"
        assert _spawn(b, 5, hold=False).communicate(timeout=30)[0].strip() == "HELD"
    finally:
        holder.kill()


def test_이름은_저장소_경로로_정해진다(tmp_path: Path) -> None:
    name = push_lock.mutex_name(str(tmp_path / "X" / ".git"))
    assert name.startswith("Local\\FOMS_DEPLOY_PUSH_") and len(name.rsplit("_", 1)[1]) == 12
    assert name == push_lock.mutex_name(str(tmp_path / "x" / ".GIT"))  # 대소문자 무시
    assert name != push_lock.mutex_name(str(tmp_path / "y" / ".git"))


def test_윈도우가_아니면_아무_일도_안_한다(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(push_lock.sys, "platform", "linux")
    monkeypatch.setattr(push_lock, "_kernel32", lambda: pytest.fail("뮤텍스를 건드리면 안 된다"))
    with push_lock.push_lock(cwd=str(tmp_path)) as held:
        assert held is False


def test_환경변수로_끄면_아무_일도_안_한다(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(push_lock.sys, "platform", "win32")
    monkeypatch.setenv("FOMS_PUSH_NO_LOCK", "1")
    monkeypatch.setattr(push_lock, "_kernel32", lambda: pytest.fail("뮤텍스를 건드리면 안 된다"))
    with push_lock.push_lock(cwd=str(tmp_path)) as held:
        assert held is False


def test_저장소가_아니면_경고하고_잠금_없이_진행한다(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(push_lock.sys, "platform", "win32")
    monkeypatch.delenv("FOMS_PUSH_NO_LOCK", raising=False)
    monkeypatch.setattr(push_lock, "_git_common_dir", lambda cwd: None)
    said: list[str] = []
    with push_lock.push_lock(cwd=str(tmp_path), say=said.append) as held:
        assert held is False
    assert said and "git 저장소" in said[0]


def test_정보_파일은_내_것일_때만_지운다(tmp_path: Path) -> None:
    info = tmp_path / "info.json"
    info.write_text(json.dumps({"pid": os.getpid() + 1}), encoding="utf-8")
    push_lock._clear_info(str(info))
    assert info.exists()  # 남의 정보는 건드리지 않는다
    info.write_text(json.dumps({"pid": os.getpid()}), encoding="utf-8")
    push_lock._clear_info(str(info))
    assert not info.exists()
