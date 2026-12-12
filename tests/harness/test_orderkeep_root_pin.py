"""창마다 장부 뿌리 고정(2026-12-12 실사용 결함).

창의 작업 폴더가 다른 저장소로 옮겨 가자 그 뒤의 사장님 글과 카드가 옮겨 간 저장소 장부에 적혀 둘로 갈라졌다.
이제 `main_root()` 는 창마다 처음 잡은 뿌리를 핀 파일로 따른다. 핀 폴더는 conftest 가 tmp 로 돌린다.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
for _p in (REPO / "tools" / "harness", REPO / ".claude" / "hooks"):
    sys.path.insert(0, str(_p))

import order_ledger as ol  # noqa: E402


def _repo(path: Path) -> Path:
    path.mkdir(parents=True)
    subprocess.run(["git", "init", "-q"], cwd=path, check=True)
    return path


@pytest.fixture()
def two(tmp_path, monkeypatch):
    a, b = _repo(tmp_path / "a"), _repo(tmp_path / "b")
    monkeypatch.delenv("CLAUDE_PROJECT_DIR", raising=False)
    monkeypatch.delenv("FOMS_ORDER_TASKS_ROOT", raising=False)
    return a.resolve(), b.resolve()


def test_root_stays_pinned_when_cwd_moves_to_other_repo(two, monkeypatch):
    a, b = two
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "S1")
    monkeypatch.chdir(a)
    assert ol.main_root() == a
    monkeypatch.chdir(b)
    assert ol.main_root() == a
    assert ol.tasks_root() == a / ol.RUNTIME_REL


def test_no_session_follows_cwd(two, monkeypatch):
    a, b = two
    monkeypatch.delenv("CLAUDE_CODE_SESSION_ID", raising=False)
    monkeypatch.chdir(a)
    assert ol.main_root() == a
    monkeypatch.chdir(b)
    assert ol.main_root() == b


def test_project_dir_wins_on_first_pin(two, monkeypatch):
    a, b = two
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "S1")
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(a))
    monkeypatch.chdir(b)
    assert ol.main_root() == a


def test_project_dir_not_repo_falls_back_to_cwd(two, tmp_path, monkeypatch):
    a, _ = two
    empty = tmp_path / "empty"
    empty.mkdir()
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "S1")
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(empty))
    monkeypatch.chdir(a)
    assert ol.main_root() == a


def test_pin_to_vanished_repo_is_rederived(two, monkeypatch):
    a, b = two
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "S1")
    monkeypatch.chdir(a)
    ol.main_root()
    ol._pin_file("S1").write_text(str(a.parent / "gone"), encoding="utf-8")
    monkeypatch.chdir(b)
    assert ol.main_root() == b


def test_sessions_are_pinned_separately_and_scope_binds_hook_session(two, monkeypatch):
    a, b = two
    monkeypatch.delenv("CLAUDE_CODE_SESSION_ID", raising=False)
    monkeypatch.chdir(a)
    with ol.session_scope("H1"):
        assert ol.main_root() == a
    monkeypatch.chdir(b)
    with ol.session_scope("H2"):
        assert ol.main_root() == b
    with ol.session_scope("H1"):
        assert ol.main_root() == a


def test_explicit_start_beats_pin(two, monkeypatch):
    a, b = two
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "S1")
    monkeypatch.chdir(a)
    ol.main_root()
    assert ol.main_root(b) == b
    with ol.root_from(b):
        assert ol.main_root() == b


def test_order_hook_run_writes_to_first_repo_after_cwd_moves(two, monkeypatch):
    """훅 배분기가 입력의 창 번호로 뿌리를 묶어, 작업 폴더가 옮겨 가도 같은 장부에 적는다."""
    import order_hook  # noqa: PLC0415
    a, b = two
    monkeypatch.delenv("CLAUDE_CODE_SESSION_ID", raising=False)
    seen: list[Path] = []
    monkeypatch.setitem(order_hook.HOOKS, "Probe", (("probe", lambda p: seen.append(ol.tasks_root())),))
    monkeypatch.setattr(ol, "mode", lambda: "log")
    monkeypatch.chdir(a)
    order_hook.run("Probe", {"session_id": "HX"})
    monkeypatch.chdir(b)
    order_hook.run("Probe", {"session_id": "HX"})
    assert seen == [a / ol.RUNTIME_REL, a / ol.RUNTIME_REL]
