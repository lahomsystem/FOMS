"""비교할 때만 쓰는 PostgreSQL 을 임시 폴더에 띄우고, 끝나면 지운다. 이미 떠 있는 PostgreSQL 은 건드리지 않는다."""
from __future__ import annotations

import os
import shutil
import socket
import subprocess
import tempfile
from pathlib import Path


def find_bin(version: str | None = None) -> Path:
    """initdb 가 있는 폴더. 여러 판이면 가장 새 판, `version`("17" 처럼)을 주면 그 판만. 없으면 FileNotFoundError."""
    on_path = shutil.which("initdb") if version is None else None  # PATH 의 것은 몇 판인지 알 수 없다
    if on_path:
        return Path(on_path).parent
    roots = [Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "PostgreSQL", Path("/usr/lib/postgresql")]
    found = [p for root in roots for p in root.glob(f"{version or '*'}/bin") if (p / "initdb").exists() or (p / "initdb.exe").exists()]
    if not found:
        raise FileNotFoundError("PostgreSQL 프로그램(initdb)을 찾지 못했습니다")
    return max(found, key=lambda p: int(p.parent.name) if p.parent.name.isdigit() else 0)


def as_postgres() -> list[str]:
    """PostgreSQL 은 root 로는 켜지지 않는다. 리눅스에서 root 로 돌고 있으면(클라우드 세션) postgres 계정으로 돌리는 머리말."""
    return ["runuser", "-u", "postgres", "--"] if getattr(os, "geteuid", lambda: 1)() == 0 else []


class TempPostgres:
    """with 문으로 쓰는 임시 PostgreSQL. `url(이름)` 이 새 DB 를 만들어 접속 주소를 준다."""

    def __init__(self) -> None:
        self._bin = find_bin()
        self._who = as_postgres()
        self._tmp = tempfile.TemporaryDirectory(prefix="foms-pg-", ignore_cleanup_errors=True)
        if self._who:
            shutil.chown(self._tmp.name, "postgres")
        self._data = Path(self._tmp.name) / "data"
        self._server_log = Path(self._tmp.name) / "server.log"
        self.port = 0

    def _run(self, name: str, *args: str) -> None:
        # 출력은 파일로 보낸다. 관으로 잡으면 뒤에 남는 서버가 관을 물고 있어 끝나지 않는다.
        log = Path(self._tmp.name) / f"{name}.log"
        with log.open("wb") as out:
            done = subprocess.run([*self._who, str(self._bin / name), *args], stdout=out, stderr=subprocess.STDOUT, timeout=120)
        if done.returncode:
            logs = [p.read_text(encoding="utf-8", errors="replace")[-600:] for p in (log, self._server_log) if p.exists()]
            raise RuntimeError(f"{name} 실패: " + "\n".join(logs))

    def __enter__(self) -> "TempPostgres":
        self._run("initdb", "-D", str(self._data), "-U", "postgres", "--auth=trust", "--encoding=UTF8", "--locale=C", "--no-sync")
        # 번호는 켜기 바로 앞에서 고른다. 먼저 골라 두면 initdb 가 도는 사이 다른 프로그램이 그 번호를 받을 수 있다.
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        # 주소(TCP)로만 접속한다. 소켓 파일을 만들게 두면 리눅스에서는 권한이 없는 폴더에 쓰려다 켜지지 않는다.
        self._run("pg_ctl", "-D", str(self._data), "-w", "-l", str(self._server_log), "-o",
                  f"-p {self.port} -c listen_addresses=127.0.0.1 -c unix_socket_directories= -c fsync=off", "start")
        return self

    def url(self, name: str) -> str:
        """새 DB `name` 을 만들고 접속 주소를 돌려준다."""
        self._run("createdb", "-h", "127.0.0.1", "-p", str(self.port), "-U", "postgres", name)
        return f"postgresql://postgres@127.0.0.1:{self.port}/{name}"

    def __exit__(self, *exc: object) -> None:
        self._run("pg_ctl", "-D", str(self._data), "-w", "-m", "immediate", "stop")
        self._tmp.cleanup()
