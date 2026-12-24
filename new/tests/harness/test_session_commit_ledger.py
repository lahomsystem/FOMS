"""session_commit_ledger 단위 테스트."""
from __future__ import annotations

import contextlib
import importlib.util
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest
from post_commit_support import (
    _brought,
    _everything,
    HARNESS,
    _made,
    RUNTIME,
    scl,
    SID,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


def _load():
    path = REPO_ROOT / "tools" / "harness" / "session_commit_ledger.py"
    name = "session_commit_ledger_ut"
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    # paths.py 가 같은 디렉터리에 있어야 함
    harness = str(REPO_ROOT / "tools" / "harness")
    if harness not in sys.path:
        sys.path.insert(0, harness)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_append_and_query(tmp_path: Path) -> None:
    """세션별 SHA append·조회·중복 무시."""
    ledger = _load()
    root = str(tmp_path)
    ledger.append_commit(root, "sess-a", "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa")
    ledger.append_commit(root, "sess-a", "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa")
    ledger.append_commit(root, "sess-a", "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb")
    ledger.append_commit(root, "sess-b", "cccccccccccccccccccccccccccccccccccccccc")

    assert ledger.session_shas(root, "sess-a") == [
        "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
        "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
    ]
    assert ledger.session_shas(root, "sess-b") == [
        "cccccccccccccccccccccccccccccccccccccccc",
    ]
    assert ledger.session_shas(root, "missing") == []


def test_unknown_session_id(tmp_path: Path) -> None:
    """빈 session_id 는 unknown 버킷."""
    ledger = _load()
    root = str(tmp_path)
    ledger.append_commit(root, None, "dddddddddddddddddddddddddddddddddddddddd")
    assert ledger.session_shas(root, "unknown") == [
        "dddddddddddddddddddddddddddddddddddddddd",
    ]


def test_set_session_shas_roundtrip(tmp_path: Path) -> None:
    """set → 회수, 공백·빈 문자열·비 hex 필터, 타 세션 보존."""
    ledger = _load()
    root = str(tmp_path)
    ledger.append_commit(root, "sess-keep", "cccccccccccccccccccccccccccccccccccccccc")

    ledger.set_session_shas(
        root,
        "sess-a",
        ["  AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA  ", "", "   ", "zzzz-not-hex", "bbbbbbbb"],
    )

    assert ledger.session_shas(root, "sess-a") == [
        "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
        "bbbbbbbb",
    ]
    # 기존 세션은 보존되고 union 에 함께 잡힌다
    assert ledger.session_shas(root, "sess-keep") == [
        "cccccccccccccccccccccccccccccccccccccccc",
    ]
    assert set(ledger.all_known_shas(root)) == {
        "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
        "bbbbbbbb",
        "cccccccccccccccccccccccccccccccccccccccc",
    }


def test_set_session_shas_replaces_not_appends(tmp_path: Path) -> None:
    """rebase 후 갱신 용도: 기존 목록을 통째로 교체한다(append 아님)."""
    ledger = _load()
    root = str(tmp_path)
    ledger.append_commit(root, "sess-a", "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa")
    ledger.set_session_shas(root, "sess-a", ["dddddddddddddddddddddddddddddddddddddddd"])
    assert ledger.session_shas(root, "sess-a") == [
        "dddddddddddddddddddddddddddddddddddddddd",
    ]
    assert ledger.latest_session_id(root) == "sess-a"


def test_all_known_shas_survives_corrupt_entries(tmp_path: Path) -> None:
    """손상 ledger(비-dict 엔트리·shas=null·비문자열)에도 예외 없이 union 반환."""
    ledger = _load()
    root = str(tmp_path)
    ledger.save_ledger(
        root,
        {
            "sessions": {
                "broken-type": "not-a-dict",
                "null-shas": {"shas": None, "updated_at": "2026-01-01T00:00:00+00:00"},
                "mixed": {"shas": ["eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee", 123, None]},
                "dup": {"shas": ["EEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEE"]},
            }
        },
    )
    assert ledger.all_known_shas(root) == [
        "eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee",
    ]
    assert ledger.latest_session_id(root) is not None


def test_sha_in_list_prefix() -> None:
    """abbrev prefix 매칭."""
    ledger = _load()
    known = ["aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"]
    assert ledger.sha_in_list("aaaaaaaa", known)
    assert not ledger.sha_in_list("bbbbbbbb", known)


# --------------------------------------------------------------------------- #
# 원장 잠금 — 진짜 프로세스 여럿
# --------------------------------------------------------------------------- #
WRITER = """
import sys, time
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import session_commit_ledger as scl
root, kind, number, gate = sys.argv[2], sys.argv[3], int(sys.argv[4]), Path(sys.argv[5])
(gate.parent / f"ready-{number}").touch()
while not gate.exists():
    time.sleep(0.005)
for i in range(10):
    sha = f"{number:04x}{i:036x}"
    if kind == "made":
        scl.append_commit(root, "같은 창", sha)
    elif kind == "brought":
        scl.append_imported(root, "같은 창", sha)
    else:
        scl.set_session_shas(root, f"창 {number}", [sha])
"""

HOLDER = """
import os, sys, time
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import session_commit_ledger as scl
with scl._ledger_lock(sys.argv[2]) as held:
    assert held
    Path(sys.argv[3]).touch()
    time.sleep(120)
"""


def _wait_for(done, seconds: float = 60) -> None:
    limit = time.monotonic() + seconds
    while not done():
        assert time.monotonic() < limit, "기다리다 시간이 다 됐다"
        time.sleep(0.01)


def test_lock_name_stays_the_same_while_the_ledger_is_replaced(tmp_path) -> None:
    """원장을 바꿔치기하는 순간에도 잠금 이름이 하나여야 두 창이 같은 잠금을 기다린다."""
    ledger = _load()
    path = Path(ledger.ledger_path(str(tmp_path)))
    path.parent.mkdir(parents=True)
    done = threading.Event()

    def replace_over_and_over() -> None:
        while not done.is_set():
            with contextlib.suppress(OSError):
                path.with_suffix(".tmp").write_text("{}", encoding="utf-8")
                os.replace(path.with_suffix(".tmp"), path)
                path.unlink()

    writer = threading.Thread(target=replace_over_and_over)
    writer.start()
    try:
        names = {ledger._mutex_name(str(path)) for _ in range(3000)}
    finally:
        done.set()
        writer.join()
    assert len(names) == 1


def test_many_processes_writing_at_once_lose_nothing(tmp_path) -> None:
    """프로세스 열둘이 한꺼번에 적어도 하나도 빠지지 않는다."""
    script, gate, root = tmp_path / "writer.py", tmp_path / "go", tmp_path / "root"
    script.write_text(WRITER, encoding="utf-8")
    kinds = ["made"] * 5 + ["brought"] * 4 + ["replaced"] * 3
    procs = [
        subprocess.Popen([sys.executable, str(script), str(HARNESS), str(root), kind, str(n), str(gate)],
                         stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")
        for n, kind in enumerate(kinds)
    ]
    _wait_for(lambda: len(list(tmp_path.glob("ready-*"))) == len(kinds))
    gate.touch()
    for proc in procs:
        _out, err = proc.communicate(timeout=120)
        assert proc.returncode == 0, err
    assert not (root / RUNTIME / "session_commit_ledger.log").exists()  # 잠금 없이 쓴 적이 없다

    def want(kind: str) -> set[str]:
        return {f"{n:04x}{i:036x}" for n, k in enumerate(kinds) if k == kind for i in range(10)}

    assert set(_made(root, "같은 창")) == want("made")
    assert set(_brought(root, "같은 창")) == want("brought")
    for n in (n for n, k in enumerate(kinds) if k == "replaced"):
        assert _made(root, f"창 {n}") == [f"{n:04x}{9:036x}"]


@pytest.fixture()
def holder(tmp_path):
    """다른 프로세스가 `root` 원장의 잠금을 쥐고 있다."""
    script, flag, root = tmp_path / "holder.py", tmp_path / "held", tmp_path / "root"
    script.write_text(HOLDER, encoding="utf-8")
    proc = subprocess.Popen([sys.executable, str(script), str(HARNESS), str(root), str(flag)])
    try:
        _wait_for(flag.exists)
        yield root, proc
    finally:
        proc.kill()
        proc.wait(30)


def test_lock_left_by_a_dead_process_does_not_block(holder) -> None:
    root, proc = holder
    proc.kill()
    proc.wait(30)
    with scl._ledger_lock(str(root)) as held:
        assert held
    scl.append_commit(str(root), SID, "a" * 40)
    assert _made(root) == ["a" * 40]
    assert not (root / RUNTIME / "session_commit_ledger.log").exists()


def test_waiting_too_long_writes_without_the_lock_and_logs(holder, monkeypatch) -> None:
    root, _proc = holder
    assert scl.LEDGER_LOCK_TIMEOUT_SECONDS == 5
    monkeypatch.setattr(scl, "LEDGER_LOCK_TIMEOUT_SECONDS", 0.3)
    scl.append_commit(str(root), SID, "b" * 40)
    assert _made(root) == ["b" * 40]
    assert "잠금 없이" in (root / RUNTIME / "session_commit_ledger.log").read_text(encoding="utf-8")


def test_each_ledger_has_its_own_lock(holder, tmp_path, monkeypatch) -> None:
    """한 원장의 잠금이 다른 원장을 막지 않는다."""
    monkeypatch.setattr(scl, "LEDGER_LOCK_TIMEOUT_SECONDS", 0.3)
    root, _proc = holder
    with scl._ledger_lock(str(tmp_path / "other-root")) as held:
        assert held
    with scl._ledger_lock(str(root)) as held:
        assert not held


# --------------------------------------------------------------------------- #
# 읽지 못한 원장을 빈 것으로 덮어쓰지 않는다
# --------------------------------------------------------------------------- #
WRITERS = {
    "append_commit": lambda root: scl.append_commit(root, SID, "c" * 40),
    "append_imported": lambda root: scl.append_imported(root, SID, "c" * 40),
    "set_session_shas": lambda root: scl.set_session_shas(root, SID, ["c" * 40]),
}


@pytest.fixture()
def full_ledger(tmp_path) -> Path:
    """다른 창 기록이 든 원장이 있는 폴더."""
    for n in range(3):
        scl.append_commit(str(tmp_path), f"창 {n}", f"{n}" * 40)
    return tmp_path


def _ledger_file(root: Path) -> Path:
    return Path(scl.ledger_path(str(root)))


def _ledger_log_text(root: Path) -> str:
    path = root / RUNTIME / scl.LEDGER_LOG_FILENAME
    return path.read_text(encoding="utf-8") if path.is_file() else ""


# 끝까지 내용이 깨져 있는 원장은 옆으로 옮겨 두고 새로 적는다(2026-12-22) — 그 시험은 test_ledger_second_review.py 에 있다.
@pytest.mark.parametrize("writer", WRITERS)
def test_ledger_unreadable_for_a_moment_loses_nothing(full_ledger, monkeypatch, writer) -> None:
    """잠깐 못 읽다가 풀리면 앞의 기록을 그대로 둔 채 적는다."""
    good = _ledger_file(full_ledger).read_bytes()
    _ledger_file(full_ledger).write_bytes(good[: len(good) // 2])
    monkeypatch.setattr(scl.time, "sleep", lambda _s: _ledger_file(full_ledger).write_bytes(good))
    WRITERS[writer](str(full_ledger))
    assert _everything(full_ledger) == {*(f"{n}" * 40 for n in range(3)), "c" * 40}
    assert _ledger_log_text(full_ledger) == ""


def test_missing_ledger_is_still_created(tmp_path) -> None:
    for name, write in WRITERS.items():
        write(str(tmp_path / name))
        assert _everything(tmp_path / name) == {"c" * 40}


def test_readers_still_see_an_empty_ledger_when_it_is_broken(full_ledger) -> None:
    """읽기만 하는 쪽은 예전처럼 빈 원장으로 보고 넘어간다."""
    _ledger_file(full_ledger).write_text("{깨짐", encoding="utf-8")
    assert scl.load_ledger(str(full_ledger)) == {"sessions": {}}
    assert _made(full_ledger, "창 1") == []


@pytest.mark.skipif(sys.platform != "win32", reason="파일을 혼자 쥐는 것은 Windows 에만 있다")
def test_ledger_held_by_another_program_loses_nothing(full_ledger, monkeypatch) -> None:
    """다른 프로그램이 원장 파일을 혼자 쥐고 있다가 잠시 뒤 놓아도 앞의 기록이 남는다."""
    holder = full_ledger / "hold.py"
    holder.write_text(
        "import ctypes, sys\n"
        "from pathlib import Path\n"
        "k = ctypes.WinDLL('kernel32', use_last_error=True)\n"
        "k.CreateFileW.restype = ctypes.c_void_p\n"
        "h = k.CreateFileW(sys.argv[1], 0x80000000, 0, None, 3, 0, None)\n"
        "assert h not in (None, ctypes.c_void_p(-1).value)\n"
        "Path(sys.argv[2]).touch()\n"
        "sys.stdin.read()\n",  # 놓으라고 할 때까지 쥔다. 몇 초로 정해 두면 바쁜 PC 에서 보기도 전에 놓는다
        encoding="utf-8",
    )
    flag = full_ledger / "held"
    proc = subprocess.Popen(
        [sys.executable, str(holder), str(_ledger_file(full_ledger)), str(flag)], stdin=subprocess.PIPE)
    _wait_for(flag.exists)
    with pytest.raises(OSError):
        _ledger_file(full_ledger).read_bytes()
    monkeypatch.setattr(scl.time, "sleep", lambda _s: proc.communicate(timeout=30))  # 못 읽고 쉬는 동안 놓는다
    scl.append_commit(str(full_ledger), SID, "c" * 40)
    assert proc.returncode == 0
    assert _everything(full_ledger) == {*(f"{n}" * 40 for n in range(3)), "c" * 40}
