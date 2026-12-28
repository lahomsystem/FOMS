"""이 PC 의 시험용 PostgreSQL 서버(``tools/harness/pg_test_server.py``)와 건너뜀 알림을 확인한다.

설계서: docs/specs/2026-12-23-pc-github-tests_SPEC.md §2.1. 서버를 진짜로 켜는 시험은 맨 아래 하나뿐이고,
임시 폴더에서 켰다가 끈다.
"""
from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from tests import _pg_lane_notice
from tests.postgres.conftest import _admin_dsn_from_env
from tools.harness import pg_test_server as tool

REPO = Path(__file__).resolve().parents[2]
PASSWORD = "not-a-real-password"
DSN = f"postgresql://postgres:{PASSWORD}@127.0.0.1:50999/postgres"
windows_only = pytest.mark.skipif(sys.platform != "win32", reason="윈도우에서만 켜는 서버다")


@pytest.fixture
def server(tmp_path: Path) -> tool.LocalServer:
    """아직 아무것도 없는 임시 폴더를 보는 서버."""
    return tool.LocalServer({**os.environ, "FOMS_PG_TEST_DIR": str(tmp_path / "pg")})


@pytest.fixture
def runs(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> list[tuple[list[str], dict]]:
    """프로그램을 진짜로 돌리지 않고, 무엇을 어떻게 부르려 했는지만 모은다."""
    seen: list[tuple[list[str], dict]] = []

    def record(command, **options):
        seen.append((command, options))
        return SimpleNamespace(returncode=0, stdout=b"")

    monkeypatch.setattr(tool.subprocess, "run", record)
    monkeypatch.setattr(tool, "find_programs", lambda env: tmp_path)
    return seen


# --- 켤지 말지 -------------------------------------------------------------------------------


@pytest.mark.parametrize("env, state", [
    ({"CI": "true"}, "ci"), ({"CI": "true", "FOMS_PG_LANE": "off"}, "ci"),
    ({"FOMS_PG_LANE": "off"}, "off"), ({"FOMS_PG_LANE": " OFF "}, "off"),
])
def test_github_and_switch_off_never_touch_the_server(monkeypatch, env, state):
    def touched(*_args):
        raise AssertionError("서버를 건드리면 안 된다")

    monkeypatch.setattr(tool, "LocalServer", touched)
    answer = tool.ask(env)
    assert (answer.state, answer.dsn) == (state, None)


def test_a_given_address_wins_and_other_lanes_never_start_the_server(monkeypatch):
    monkeypatch.setattr(tool, "ask_once", lambda: tool.Answer("on", dsn=DSN))
    monkeypatch.setenv("FOMS_TEST_DATABASE_URL", "postgresql://postgres@127.0.0.1:1/postgres")
    assert _admin_dsn_from_env(start_server=True) == "postgresql://postgres@127.0.0.1:1/postgres"
    monkeypatch.delenv("FOMS_TEST_DATABASE_URL")
    monkeypatch.delenv("PGHOST", raising=False)
    assert _admin_dsn_from_env(start_server=True) == DSN
    assert _admin_dsn_from_env() is None, "tests/postgres 밖의 시험은 지금처럼 SQLite 로 돌아야 한다"


@windows_only
def test_a_pc_without_postgresql_17_gets_a_reason_not_an_error(monkeypatch, tmp_path):
    def missing(version):
        raise FileNotFoundError(version)

    env = {"FOMS_PG_TEST_DIR": str(tmp_path / "pg")}
    monkeypatch.setattr(tool, "find_bin", missing)
    assert tool.ask(env) == tool.Answer("unusable", reason="이 PC에 PostgreSQL 17이 깔려 있지 않습니다")
    answer = tool.ask({**env, "FOMS_PG_BIN": str(tmp_path)})
    assert answer.state == "unusable" and "FOMS_PG_BIN" in answer.reason
    assert not (tmp_path / "pg").exists()


# --- 폴더 · 포트 · 잠금 ------------------------------------------------------------------------


def test_the_folder_is_outside_the_repository(tmp_path):
    home = tool.LocalServer({"LOCALAPPDATA": str(tmp_path)}).home
    assert home == tmp_path / "foms-pg-test" / "17"
    assert not tool.LocalServer({}).home.is_relative_to(REPO)


def test_ports_of_other_databases_are_never_picked(monkeypatch):
    offered = iter([5432, 5433, 5434, 5448, 50999])

    class FakeSocket:
        def __enter__(self):
            return self

        def __exit__(self, *_exc):
            return None

        def bind(self, address):
            assert address == ("127.0.0.1", 0)

        def getsockname(self):
            return ("127.0.0.1", next(offered))

    monkeypatch.setattr(tool.socket, "socket", FakeSocket)
    assert tool.free_port() == 50999


@windows_only
def test_waiting_for_another_window_has_a_limit(server):
    held, done = threading.Event(), threading.Event()

    def hold():
        with tool._only_one(server.lock_name, 1):
            held.set()
            done.wait(30)

    other = threading.Thread(target=hold)
    other.start()
    try:
        assert held.wait(10)
        with pytest.raises(tool.Unusable, match="다른 창"):
            with tool._only_one(server.lock_name, 0.3):
                pass
    finally:
        done.set()
        other.join()
    with tool._only_one(server.lock_name, 0.3):
        pass


@windows_only
def test_a_window_that_died_holding_the_lock_does_not_block_others(server):
    code = (
        "import os, sys; from tools.harness import pg_test_server as t\n"
        "with t._only_one(sys.argv[1], 1): print('held', flush=True); os._exit(0)"
    )
    done = subprocess.run([sys.executable, "-c", code, server.lock_name], cwd=REPO, capture_output=True, text=True, check=True)
    assert done.stdout.strip() == "held"
    with tool._only_one(server.lock_name, 1):
        pass


# --- 남의 것은 건드리지 않는다 -----------------------------------------------------------------


@windows_only
def test_a_reused_process_number_is_not_our_server(server):
    """PC 를 껐다 켠 뒤 같은 번호를 다른 프로그램이 쓰면 끄지 않는다."""
    server.data.mkdir(parents=True)
    started = tool._process_created(os.getpid())

    def write_note(at: float) -> None:
        (server.data / "postmaster.pid").write_text(f"{os.getpid()}\n{server.data}\n{int(at)}\n50999\n", encoding="utf-8")

    write_note(started)
    assert server.running_pid() == os.getpid()
    write_note(started - 3600)
    assert server.running_pid() is None
    assert server.stop() is False


def test_a_data_folder_this_tool_did_not_make_is_kept(server, runs):
    server.data.mkdir(parents=True)
    (server.data / "keep.txt").write_text("남의 자료", encoding="utf-8")
    with pytest.raises(tool.Unusable, match="만들지 않은"):
        server._make_folder()
    assert (server.data / "keep.txt").exists() and not runs


# --- 어떻게 켜는가 -----------------------------------------------------------------------------


def test_a_folder_given_as_a_relative_path_stays_where_it_was_meant():
    """프로그램은 서버 폴더에서 돈다. 상대 경로를 그대로 넘기면 그 안에서 다시 찾아 엉뚱한 자리를 본다."""
    assert tool.LocalServer({"FOMS_PG_TEST_DIR": "pg"}).data == Path.cwd() / "pg" / "data"


@windows_only
def test_programs_run_at_below_normal_priority_without_holding_our_output(server, runs, monkeypatch):
    """부른 쪽의 순위를 물려받으면 푸시 때(IDLE) 켠 서버가 계속 느리다. 순위를 정해서 넘기는지 본다."""
    monkeypatch.setattr(server, "answering_dsn", lambda: DSN)
    server._make_folder()
    server.data.mkdir(parents=True)
    assert server._start() == DSN
    (initdb, initdb_options), (start, start_options) = runs
    assert initdb_options["creationflags"] == start_options["creationflags"] == subprocess.BELOW_NORMAL_PRIORITY_CLASS
    assert start_options["stdout"] is subprocess.DEVNULL and start_options["close_fds"] is True
    assert {"--locale=en_US.UTF-8", "--auth=scram-sha-256", "UTF8"} <= set(initdb)
    assert "listen_addresses=127.0.0.1" in start[start.index("-o") + 1]
    password = server.password_file.read_text(encoding="ascii")
    assert len(password) == 48 and not any(password in part for part in (*initdb, *start))


def test_the_password_is_never_shown(monkeypatch, capsys):
    monkeypatch.setattr(tool.sys, "platform", "win32")
    monkeypatch.setattr(tool.LocalServer, "answering_dsn", lambda self: DSN)
    monkeypatch.setattr(tool.LocalServer, "ensure", lambda self: DSN)
    for command in ("status", "start", "dsn"):
        assert tool.main([command]) == 0
    shown = capsys.readouterr()
    assert shown.out.count("postgres:***@127.0.0.1:50999") == 3
    assert PASSWORD not in shown.out + shown.err + repr(tool.Answer("on", dsn=DSN))


# --- 건너뜀 알림 -------------------------------------------------------------------------------


def test_the_notice_counts_only_database_skips(monkeypatch):
    unusable = _pg_lane_notice.skip_text("unusable", "이 PC에 PostgreSQL 17이 깔려 있지 않습니다")
    turned_off = _pg_lane_notice.skip_text("off", "")
    assert _pg_lane_notice.notice_lines([unusable, unusable, "브라우저가 없다"]) == [
        "데이터베이스 시험 2개는 이 PC에서 돌리지 못했습니다. 올린 뒤 GitHub에서 확인합니다"
    ]
    assert _pg_lane_notice.notice_lines([turned_off]) == [
        "FOMS_PG_LANE=off로 꺼 두어 데이터베이스 시험 1개를 건너뛰었습니다. 올린 뒤 GitHub에서 확인합니다"
    ]
    assert _pg_lane_notice.notice_lines([_pg_lane_notice.skip_text("ci", ""), "브라우저가 없다"]) == []

    written: list[str] = []
    reporter = SimpleNamespace(
        stats={"skipped": [SimpleNamespace(longrepr=("a.py", 1, f"Skipped: {unusable}"))]},
        write_line=lambda line, **_style: written.append(line),
    )
    monkeypatch.setenv("CI", "true")
    _pg_lane_notice.terminal_summary(reporter)
    assert written == []
    monkeypatch.delenv("CI")
    _pg_lane_notice.terminal_summary(reporter)
    assert len(written) == 1


# --- 진짜로 켜 본다(이 시험 하나만) ------------------------------------------------------------


@windows_only
def test_real_server_starts_survives_damage_and_tidies(server, tmp_path):
    try:
        tool.find_programs(server.env)
    except tool.Unusable as exc:
        pytest.skip(str(exc))
    window = tmp_path / "window"
    window.mkdir()
    try:
        with pytest.MonkeyPatch.context() as here:
            here.chdir(window)
            first = server.ensure()
        window.rmdir()  # 서버가 켠 창의 작업 폴더를 붙들면, 그 창은 다 쓴 폴더를 지우지 못한다
        pid = server.running_pid()
        assert server.ensure() == first and server.running_pid() == pid, "켜져 있으면 그대로 써야 한다"

        with server._connect(server.note().port) as conn:
            for name in ("foms_test_new", "foms_test_old", "someone_old"):
                conn.execute(f"CREATE DATABASE {name}")
            oids = dict(conn.execute("SELECT datname, oid FROM pg_database").fetchall())
            three_hours_ago = time.time() - 3 * 3600
            for name in ("foms_test_old", "someone_old"):
                os.utime(server.data / "base" / str(oids[name]) / "PG_VERSION", (three_hours_ago, three_hours_ago))
            assert server.tidy() == 1
            left = {name for (name,) in conn.execute("SELECT datname FROM pg_database").fetchall()}
        assert {"foms_test_new", "someone_old"} <= left and "foms_test_old" not in left

        server._halt("immediate")
        (server.data / "global" / "pg_control").unlink()
        rebuilt = server.ensure()
        assert rebuilt != first and server.answering_dsn() == rebuilt
        assert server.stop() is True and server.answering_dsn() is None
    finally:
        if server.running_pid() is not None:
            server._halt("immediate")
