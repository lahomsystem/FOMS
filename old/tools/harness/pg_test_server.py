"""PC 에서 데이터베이스 시험을 돌릴 때 쓰는 PostgreSQL 17 서버를 만들고, 켜고, 끈다.

설계서: docs/specs/2026-12-23-pc-github-tests_SPEC.md §2.1. 부르는 곳: tests/postgres/conftest.py 의 ``_admin_dsn_from_env``.

    python tools/harness/pg_test_server.py status | start | stop | dsn

- 저장소 밖 전용 폴더(``%LOCALAPPDATA%\\foms-pg-test\\17``)에 처음 한 번 만들고, 필요할 때 켜서 그대로 켜 둔다.
  개발용 데이터베이스와는 폴더도 포트도 다르고 시험 자료만 들어 있다. 이 PC 안에서만 붙을 수 있다(127.0.0.1).
- 여러 창과 여러 일꾼이 한꺼번에 불러도 이름 있는 잠금 덕분에 서버는 하나만 켜진다.
- 켜져 있는지는 적어 둔 것만 믿지 않고 실제로 붙어 본다. 켜지지 않으면 폴더를 새로 만든다.
- 비밀번호는 만들 때 무작위로 지어 그 폴더에만 두고, 화면과 기록에는 찍지 않는다.
- 끝내 켜지 못하면 까닭을 돌려준다. 시험은 건너뛰고, 푸시를 막지는 않는다.

환경 변수: ``CI`` 가 있으면 켜지 않는다. ``FOMS_PG_LANE=off`` 면 쓰지 않는다. ``FOMS_PG_BIN`` 은 PostgreSQL 17 프로그램
폴더, ``FOMS_PG_TEST_DIR`` 은 서버를 둘 폴더를 바꾼다.
"""
from __future__ import annotations

import functools
import hashlib
import os
import secrets
import shutil
import socket
import subprocess
import sys
import time
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.qa.local_pg import find_bin  # noqa: E402

VERSION = "17"  # 스테이징 · 운영 · GitHub 와 같은 판
HOST = "127.0.0.1"
USER = "postgres"
#: 이 PC 의 다른 데이터베이스가 쓰는 포트. 꺼져 있을 때 비어 보여도 고르지 않는다.
AVOID_PORTS = frozenset({5432, 5433, 5434, 5448})
LOCK_WAIT_S = 120.0
WAKE_WAIT_S = 30.0
LOG_LIMIT_BYTES = 5 * 1024 * 1024
TIDY_EVERY_S = 60 * 60
#: 부른 쪽의 CPU 순위를 물려받게 두면, 가장 낮은 순위로 도는 시험이 서버를 처음 켰을 때 서버도 그 순위로 남는다.
#: 그러면 나중에 도는 푸시의 데이터베이스 시험까지 밀리므로, 누가 켜든 '보통보다 한 칸 낮게'로 같게 둔다.
PRIORITY = getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0)

#: 죽은 시험이 남긴 데이터베이스. 새 데이터베이스를 만들면 PG_VERSION 파일이 그때 생기므로 그 시각을 만든 때로 본다.
LEFTOVERS_SQL = r"""
SELECT datname FROM pg_database d
WHERE datname LIKE 'foms\_test\_%'
  AND NOT EXISTS (SELECT 1 FROM pg_stat_activity a WHERE a.datid = d.oid)
  AND (pg_stat_file('base/' || d.oid || '/PG_VERSION', true)).modification < now() - interval '2 hours'
"""


class Unusable(RuntimeError):
    """시험용 서버를 쓸 수 없다. 글이 그 까닭이다."""


@dataclass(frozen=True)
class Answer:
    """시험이 물었을 때 돌려주는 답. 주소에 비밀번호가 들어 있어 repr 에는 넣지 않는다."""

    state: str  # on · ci · off · unusable
    dsn: str | None = field(default=None, repr=False)
    reason: str = ""


@dataclass(frozen=True)
class RunningNote:
    """서버가 켜질 때 스스로 적는 postmaster.pid 의 앞 네 줄 가운데 쓰는 것."""

    pid: int
    started: float
    port: int


def _default_home(env: Mapping[str, str]) -> Path:
    base = env.get("LOCALAPPDATA", "").strip()
    return (Path(base) if base else Path.home() / "AppData" / "Local") / "foms-pg-test" / VERSION


def find_programs(env: Mapping[str, str]) -> Path:
    """PostgreSQL 17 프로그램 폴더. ``FOMS_PG_BIN`` 이 있으면 그곳만 본다."""
    chosen = env.get("FOMS_PG_BIN", "").strip()
    if chosen:
        if not (Path(chosen) / "initdb.exe").exists():
            raise Unusable("FOMS_PG_BIN 폴더에 PostgreSQL 프로그램(initdb.exe)이 없습니다")
        return Path(chosen)
    try:
        return find_bin(VERSION)
    except FileNotFoundError as exc:
        raise Unusable(f"이 PC에 PostgreSQL {VERSION}이 깔려 있지 않습니다") from exc


def free_port() -> int:
    """비어 있는 포트 하나. 다른 데이터베이스가 쓰는 번호는 고르지 않는다."""
    while True:
        with socket.socket() as probe:
            probe.bind((HOST, 0))
            port = int(probe.getsockname()[1])
        if port not in AVOID_PORTS:
            return port


def _port_answers(port: int) -> bool:
    try:
        with socket.create_connection((HOST, port), timeout=1.0):
            return True
    except OSError:
        return False


def _process_created(pid: int) -> float | None:
    """그 번호의 프로세스가 시작한 때(초). 없거나 볼 수 없으면 None."""
    import ctypes
    from ctypes import wintypes

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.OpenProcess.restype = wintypes.HANDLE
    k32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    k32.GetExitCodeProcess.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD))
    k32.GetProcessTimes.argtypes = (wintypes.HANDLE, *[ctypes.POINTER(wintypes.FILETIME)] * 4)
    k32.CloseHandle.argtypes = (wintypes.HANDLE,)
    handle = k32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return None
    try:
        code = wintypes.DWORD()
        times = [wintypes.FILETIME() for _ in range(4)]
        if not k32.GetExitCodeProcess(handle, ctypes.byref(code)) or code.value != 259:  # STILL_ACTIVE
            return None
        if not k32.GetProcessTimes(handle, *[ctypes.byref(t) for t in times]):
            return None
        ticks = (times[0].dwHighDateTime << 32) + times[0].dwLowDateTime
        return ticks / 10_000_000 - 11_644_473_600  # 1601년부터 센 것을 1970년부터로
    finally:
        k32.CloseHandle(handle)


@contextmanager
def _only_one(name: str, wait_s: float) -> Iterator[None]:
    """PC 전체에서 한 번에 하나만. 쥔 쪽이 죽으면 윈도우가 풀어 주고, 너무 오래 기다리면 Unusable."""
    from tests._big_run_lock import Mutex

    lock = Mutex(name)
    deadline = time.monotonic() + wait_s
    try:
        while not lock.wait():
            if time.monotonic() > deadline:
                raise Unusable(f"다른 창이 시험용 서버를 켜는 것을 {wait_s:.0f}초 기다렸지만 끝나지 않았습니다")
            time.sleep(0.1)
        try:
            yield
        finally:
            lock.release()
    finally:
        lock.close()


class LocalServer:
    """전용 폴더 하나에 든 시험용 서버."""

    def __init__(self, env: Mapping[str, str] | None = None) -> None:
        self.env = os.environ if env is None else env
        self.default_home = _default_home(self.env)
        self.home = Path(self.env.get("FOMS_PG_TEST_DIR", "").strip() or self.default_home).absolute()
        self.data = self.home / "data"
        self.log = self.home / "server.log"
        self.password_file = self.home / "password.txt"

    # --- 지금 어떤지 -------------------------------------------------------------------------

    @property
    def lock_name(self) -> str:
        where = os.path.normcase(os.path.abspath(self.home))
        return "Local\\FOMS_PG_TEST_SERVER_" + hashlib.sha256(where.encode("utf-8")).hexdigest()[:12]

    def note(self) -> RunningNote | None:
        try:
            lines = (self.data / "postmaster.pid").read_text(encoding="utf-8", errors="replace").splitlines()
            return RunningNote(pid=int(lines[0]), started=float(lines[2]), port=int(lines[3]))
        except (OSError, ValueError, IndexError):
            return None

    def running_pid(self) -> int | None:
        """이 폴더의 서버가 살아 있으면 그 번호.

        PC 를 껐다 켜면 같은 번호를 다른 프로그램이 쓸 수 있다. 시작한 때까지 맞아야 우리 것으로 보고,
        그래야 남의 데이터베이스를 끄지 않는다.
        """
        note = self.note()
        created = _process_created(note.pid) if note else None
        return note.pid if note and created is not None and abs(created - note.started) < 60 else None

    def _connect(self, port: int) -> Any:
        from foms.services.db_url_resolver import postgres_dbapi_connect

        conn = postgres_dbapi_connect({
            "host": HOST, "port": port, "user": USER, "dbname": "postgres", "connect_timeout": 10,
            "password": self.password_file.read_text(encoding="ascii").strip(),
        })
        conn.autocommit = True
        return conn

    def answering_dsn(self) -> str | None:
        """실제로 붙어 보고, 이 폴더의 서버가 맞으면 주소를 준다."""
        import psycopg

        note = self.note()
        if note is None or not _port_answers(note.port):
            return None
        try:
            with self._connect(note.port) as conn:
                folder = conn.execute("SHOW data_directory").fetchone()[0]
            if not os.path.samefile(folder, self.data):
                return None
            password = self.password_file.read_text(encoding="ascii").strip()
        except (OSError, psycopg.Error):
            return None
        return f"postgresql://{USER}:{password}@{HOST}:{note.port}/postgres"

    # --- 만들고 켜고 끄기 --------------------------------------------------------------------

    def _run(self, program: str, *args: str, timeout: float, keep_output: bool = False) -> tuple[int, str]:
        """PostgreSQL 프로그램 하나를 돌린다.

        ``pg_ctl start`` 의 출력은 받지 않는다. 뒤에 남는 서버가 출력 통로를 물고 있어 부른 쪽이 끝나지 않는다.
        서버 폴더에서 돌린다. 켠 창의 작업 폴더에서 돌리면, 서버가 켜져 있는 동안 그 폴더를 지울 수 없다.
        """
        out = subprocess.PIPE if keep_output else subprocess.DEVNULL
        done = subprocess.run(
            [str(find_programs(self.env) / program), *args],
            stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT if keep_output else out,
            close_fds=True, creationflags=PRIORITY, timeout=timeout, check=False, cwd=self.home,
            env={k: v for k, v in self.env.items() if not k.upper().startswith("PG")},
        )
        # 한글 윈도우의 initdb 는 cp949 로 말한다.
        return done.returncode, (done.stdout or b"").decode("cp949", errors="replace").strip()

    def _make_folder(self) -> None:
        if self.data.exists():
            if self.home != self.default_home and not self.password_file.exists():
                raise Unusable("FOMS_PG_TEST_DIR 폴더에 이 도구가 만들지 않은 data 폴더가 있어 건드리지 않습니다")
            self._remove_data()
        self.home.mkdir(parents=True, exist_ok=True)
        self.password_file.write_text(secrets.token_hex(24), encoding="ascii")
        code, said = self._run(
            "initdb.exe", "-D", str(self.data), "-U", USER, "-E", "UTF8", "--locale=en_US.UTF-8",
            "--auth=scram-sha-256", f"--pwfile={self.password_file}", timeout=180, keep_output=True,
        )
        if code:
            raise Unusable(f"시험용 데이터베이스 폴더를 만들지 못했습니다: {said[-300:]}")

    def _remove_data(self) -> None:
        for left in range(9, -1, -1):  # 방금 끈 서버가 파일을 잠깐 더 쥐고 있을 수 있다
            try:
                shutil.rmtree(self.data)
                return
            except OSError as exc:
                if not left:
                    raise Unusable("망가진 시험용 데이터베이스 폴더를 지우지 못했습니다") from exc
                time.sleep(0.5)

    def _start(self) -> str | None:
        """한 번 켜 본다. 붙을 수 있으면 주소를 준다."""
        if self.running_pid() is None:
            (self.data / "postmaster.pid").unlink(missing_ok=True)
        if self.log.exists() and self.log.stat().st_size > LOG_LIMIT_BYTES:
            os.replace(self.log, self.home / "server.old.log")
        options = f"-p {free_port()} -c listen_addresses={HOST} -c max_connections=200"
        self._run("pg_ctl.exe", "start", "-D", str(self.data), "-l", str(self.log), "-w", "-t", "60", "-o", options, timeout=90)
        return self.answering_dsn()

    def _halt(self, mode: str) -> None:
        self._run("pg_ctl.exe", "stop", "-D", str(self.data), "-m", mode, "-w", "-t", "30", timeout=60)
        if self.running_pid() is not None:
            raise Unusable("시험용 서버가 멈춘 채 꺼지지 않습니다")

    def _wake(self) -> str | None:
        """프로세스는 있는데 붙지 못했을 때: 켜지는 중일 수 있어 기다려 보고, 멈춘 것이면 끈다."""
        deadline = time.monotonic() + WAKE_WAIT_S
        while self.running_pid() is not None:
            dsn = self.answering_dsn()
            if dsn:
                return dsn
            if time.monotonic() > deadline:
                note = self.note()
                if note and _port_answers(note.port):
                    # 살아서 받고는 있다. 다른 창의 시험이 쓰는 중일 수 있어 끄지 않는다.
                    raise Unusable("시험용 서버가 켜져 있는데 붙을 수 없습니다. pg_test_server.py stop 으로 끈 뒤 다시 해 보세요")
                self._halt("immediate")
                return None
            time.sleep(0.5)
        return None

    def ensure(self) -> str:
        """켜져 있으면 그대로, 꺼져 있으면 켜서 주소를 준다. 끝내 안 되면 Unusable."""
        find_programs(self.env)
        dsn = self.answering_dsn()
        if dsn:
            return dsn
        with _only_one(self.lock_name, LOCK_WAIT_S):
            dsn = self.answering_dsn() or self._wake()
            for rebuild in (False, True):
                if dsn:
                    return dsn
                if rebuild or not (self.data / "PG_VERSION").exists():
                    self._make_folder()
                # 고른 포트를 그 사이 남이 가져가거나, 방금 죽은 서버의 뒷정리가 덜 끝났을 수 있어 두 번 해 본다.
                for _attempt in range(2):
                    dsn = self._start()
                    if dsn:
                        break
                    if self.running_pid() is not None:
                        self._halt("immediate")
                    time.sleep(0.5)
        if dsn:
            return dsn
        raise Unusable(f"시험용 서버를 새로 만들어도 켜지지 않습니다. 기록: {self.log}")

    def stop(self) -> bool:
        """이 폴더의 서버만 끈다. 켜져 있지 않았으면 False."""
        if self.running_pid() is None:
            return False
        with _only_one(self.lock_name, LOCK_WAIT_S):
            if self.running_pid() is not None:
                self._halt("fast")
        return True

    # --- 뒷정리 ------------------------------------------------------------------------------

    def tidy(self) -> int:
        """죽은 시험이 남긴 데이터베이스를 한 시간에 한 번 치운다. 치우지 못해도 시험은 그대로 간다."""
        import psycopg

        stamp = self.home / "last-tidy.txt"
        dropped = 0
        try:
            if stamp.exists() and time.time() - stamp.stat().st_mtime < TIDY_EVERY_S:
                return 0
            stamp.touch()
            note = self.note()
            if note is None:
                return 0
            with self._connect(note.port) as conn:
                conn.execute("SET statement_timeout = '10s'")
                for (name,) in conn.execute(LEFTOVERS_SQL).fetchall():
                    conn.execute(f'DROP DATABASE IF EXISTS "{name}"')  # 그 사이 누가 붙었으면 여기서 거절된다
                    dropped += 1
        except (OSError, psycopg.Error):
            pass
        return dropped


def ask(env: Mapping[str, str] | None = None) -> Answer:
    """시험이 부르는 자리: 쓸 수 있으면 주소를, 아니면 까닭을 돌려준다. 예외를 내지 않는다."""
    env = os.environ if env is None else env
    if env.get("CI", "").strip():
        return Answer("ci")
    if env.get("FOMS_PG_LANE", "").strip().lower() == "off":
        return Answer("off")
    if sys.platform != "win32":
        return Answer("unusable", reason="시험용 서버는 윈도우에서만 켭니다")
    server = LocalServer(env)
    try:
        dsn = server.ensure()
    except (Unusable, OSError, subprocess.SubprocessError) as exc:
        return Answer("unusable", reason=str(exc))
    server.tidy()
    return Answer("on", dsn=dsn)


#: 한 프로세스에서는 한 번만 묻는다.
ask_once = functools.cache(ask)


def _hidden(dsn: str) -> str:
    head, _, tail = dsn.rpartition("@")
    return f"{head.rpartition(':')[0]}:***@{tail}"


def main(argv: list[str]) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    command = argv[0] if len(argv) == 1 else ""
    if command not in ("status", "start", "stop", "dsn"):
        print("쓰는 법: python tools/harness/pg_test_server.py status | start | stop | dsn", file=sys.stderr)
        return 2
    if sys.platform != "win32":
        print("시험용 서버는 윈도우에서만 켭니다.", file=sys.stderr)
        return 1
    server = LocalServer()
    try:
        if command == "stop":
            print("시험용 서버를 껐습니다." if server.stop() else "시험용 서버는 켜져 있지 않습니다.")
            return 0
        dsn = server.ensure() if command == "start" else server.answering_dsn()
    except (Unusable, OSError, subprocess.SubprocessError) as exc:
        print(f"못 했습니다: {exc}", file=sys.stderr)
        return 1
    if not dsn:
        print(f"시험용 서버는 켜져 있지 않습니다. 폴더: {server.home}")
        return 1
    print(_hidden(dsn) if command == "dsn" else f"시험용 서버가 켜져 있습니다. {_hidden(dsn)} · 폴더: {server.home}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
