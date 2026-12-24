"""시안 비교용 준비물 서버 틀.

화면마다 `tools/qa/fixtures/<화면>.py` 가 자료를 심고, 이 틀이 앱을 띄운다.
- 자료는 파일 SQLite 에 심는다. 운영 · 스테이징 DB 에는 붙지 않는다(DATABASE_URL 을 여기서 덮어쓴다).
  비교 도구는 이 컴퓨터 안의 빈 임시 PostgreSQL 주소를 줄 수 있다(`database_url`). 바깥 주소는 거절한다.
- 바깥으로 나가는 연결은 서버 안에서 막고 장부(`--egress-log`)에 적는다. 장부가 비어 있어야 바깥 요청 0 이다.
- 서버는 별도 프로세스로 띄운다(앱을 읽기 전에 환경변수를 정해야 해서). 끝나면 프로세스를 끝내 포트를 닫는다.

쓰는 법(시험 · 비교 도구):
    with FixtureServer("installer_pay") as srv:
        srv.base_url   # http://127.0.0.1:<포트>
        srv.login      # (사용자 이름, 비밀번호) — 관리자
        srv.login_for("installer")   # 준비물이 `LOGINS` 로 내놓은 역할 계정(없는 이름표는 LookupError)

역할 계정: 준비물 모듈이 `LOGINS`(이름표 → 계정 칸)와 `ENV`(서버 띄울 때 켤 환경 변수)를 내놓으면 `serve` 가 계정을 만든다.
역할 계정의 비밀번호는 서버를 띄울 때마다 새로 지은 임시 값이고 파일 · 출력에 남기지 않는다. 내놓지 않는 준비물은 관리자 하나만 쓴다.
"""
from __future__ import annotations

import argparse
import contextlib
import importlib
import ipaddress
import os
import re
import secrets
import socket
import subprocess
import sys
import tempfile
import time
import urllib.parse
from pathlib import Path
from typing import Any, Callable, Iterator, Optional

REPO_ROOT = Path(__file__).resolve().parents[3]
LOGIN_USER = "qa_cmp"
LOGIN_PASSWORD = "qa-pass-1"
_READY = "SERVING "
ROLE_PASSWORD_ENV = "FOMS_FIXTURE_ROLE_PASSWORD"
LOGIN_LABELS = ("admin", "installer", "shipper")


def _is_local(host: Any) -> bool:
    """호스트가 이 컴퓨터 안(루프백 · localhost)인지."""
    if isinstance(host, bytes):
        host = host.decode("utf-8", "ignore")
    if host in (None, "", "localhost"):
        return True
    try:
        return ipaddress.ip_address(str(host).strip("[]")).is_loopback
    except ValueError:
        return False


def install_egress_guard(log_path: str) -> None:
    """바깥(루프백이 아닌) 연결과 이름 찾기를 막고 장부에 적는다.

    Args:
        log_path: 막은 요청을 한 줄씩 적을 파일.
    """
    real_getaddrinfo = socket.getaddrinfo
    real_connect = socket.socket.connect
    real_connect_ex = socket.socket.connect_ex

    def note(kind: str, target: Any) -> None:
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write(f"{kind} {target}\n")

    def guarded_getaddrinfo(host, *args, **kwargs):
        if not _is_local(host):
            note("DNS", host)
            raise socket.gaierror(f"fixture: 바깥 이름 찾기 막음 {host}")
        return real_getaddrinfo(host, *args, **kwargs)

    def _target_host(address: Any) -> Any:
        return address[0] if isinstance(address, tuple) and address else address

    def guarded_connect(self, address):
        if self.family != getattr(socket, "AF_UNIX", -1) and not _is_local(_target_host(address)):
            note("CONNECT", address)
            raise OSError(f"fixture: 바깥 연결 막음 {address}")
        return real_connect(self, address)

    def guarded_connect_ex(self, address):
        if self.family != getattr(socket, "AF_UNIX", -1) and not _is_local(_target_host(address)):
            note("CONNECT", address)
            return 111
        return real_connect_ex(self, address)

    socket.getaddrinfo = guarded_getaddrinfo
    socket.socket.connect = guarded_connect
    socket.socket.connect_ex = guarded_connect_ex


def _make_role_users(user_cls: Any, db: Any, logins: dict[str, dict]) -> dict[str, Any]:
    """`LOGINS` 의 역할 계정을 만든다. 비밀번호는 서버를 띄운 쪽이 환경 변수로 넘긴 임시 값."""
    from foms.services.security.password_policy import hash_password

    password = os.environ.get(ROLE_PASSWORD_ENV) or LOGIN_PASSWORD
    users = {}
    for label, spec in logins.items():
        u = user_cls(username=spec["username"], password=hash_password(password), role=spec["role"],
                     team=spec.get("team"), name=spec["name"], is_active=True)
        if hasattr(user_cls, "password_policy_version"):
            u.password_policy_version = 1
        db.add(u)
        users[label] = u
    db.commit()
    return users


def serve(seed: Callable[[Any], None], argv: Optional[list[str]] = None,
          logins: Optional[dict[str, dict]] = None) -> None:
    """앱을 띄우고 `seed` 로 자료를 심은 뒤 서버를 돌린다(끝나지 않는다).

    Args:
        seed: 앱 모듈 묶음(`ctx`)을 받아 자료를 심는 함수. `ctx` 는 flask_app · db_session · user(관리자) ·
            users(이름표 → 역할 계정)를 가진다.
        argv: 명령줄 인자(기본은 sys.argv).
        logins: 역할 계정(이름표 → username · role · team · name). 없으면 관리자 하나만.
    """
    ap = argparse.ArgumentParser()
    ap.add_argument("--tree", default=str(REPO_ROOT))
    ap.add_argument("--port", type=int, default=0)
    ap.add_argument("--db", required=True)
    ap.add_argument("--egress-log", required=True)
    ap.add_argument("--database-url", default="")
    a = ap.parse_args(argv)

    t0 = time.perf_counter()
    if a.database_url and not _is_local(urllib.parse.urlsplit(a.database_url).hostname or "?"):
        raise SystemExit("준비물 서버는 이 컴퓨터 안의 DB 에만 붙습니다")
    if os.path.exists(a.db):
        os.remove(a.db)
    open(a.egress_log, "w", encoding="utf-8").close()
    os.environ["DATABASE_URL"] = a.database_url or "sqlite:///" + a.db.replace("\\", "/")
    os.environ["SECRET_KEY"] = "fixture-local-secret"
    os.environ.setdefault("PYTHONUTF8", "1")
    os.chdir(a.tree)
    sys.path.insert(0, a.tree)
    install_egress_guard(a.egress_log)

    from tools.qa import compare_server

    recorders = compare_server.from_env(a.tree, Path(a.db).parent)

    from types import SimpleNamespace

    from db import Base, db_session, engine
    from models import User

    if recorders:
        recorders.clock.follow_in_db(engine)
    if a.database_url:
        Base.metadata.create_all(bind=engine)  # PostgreSQL 이면 앱이 뜰 때 표가 있는지부터 본다
    from app import app as flask_app
    from foms.services.security.password_policy import hash_password
    from werkzeug.serving import make_server

    Base.metadata.create_all(bind=engine)
    if recorders:
        recorders.attach(flask_app, engine)
    flask_app.config["SESSION_COOKIE_SECURE"] = False
    user = User(username=LOGIN_USER, password=hash_password(LOGIN_PASSWORD), role="ADMIN",
                name="비교 점검", is_active=True)
    if hasattr(User, "password_policy_version"):
        user.password_policy_version = 1
    db_session.add(user)
    db_session.commit()

    users = _make_role_users(User, db_session, logins or {})
    seed(SimpleNamespace(flask_app=flask_app, db_session=db_session, user=user, users=users))
    if recorders:
        compare_server.move_settings_to_db()
    db_session.remove()
    print(f"SEEDED in {time.perf_counter() - t0:.1f}s", flush=True)

    srv = make_server("127.0.0.1", a.port, flask_app, threaded=True)
    print(f"{_READY}{srv.server_port} ready_after={time.perf_counter() - t0:.1f}s", flush=True)
    srv.serve_forever()


class FixtureServer:
    """준비물 서버를 별도 프로세스로 띄우고 끝낸다(with 문으로 쓴다)."""

    def __init__(self, name: str, *, tree: Optional[str] = None, timeout: float = 180.0,
                 env: Optional[dict[str, str]] = None, database_url: Optional[str] = None) -> None:
        """Args:
            name: 화면 이름(`tools/qa/fixtures/<name>.py`).
            tree: 앱 코드 나무(기본은 이 저장소).
            timeout: 서버가 뜰 때까지 기다릴 초.
            env: 이 서버에만 더 줄 환경변수.
            database_url: SQLite 대신 쓸 이 컴퓨터 안의 빈 DB 주소.
        """
        self.name, self.tree, self.timeout = name, tree or str(REPO_ROOT), timeout
        self.extra_env, self.database_url = env or {}, database_url or ""
        self.port = 0
        self.base_url = ""
        self.login = (LOGIN_USER, LOGIN_PASSWORD)
        self.logins = {"admin": self.login}
        self._tmp = tempfile.TemporaryDirectory(prefix="foms-fixture-")
        self.egress_log = str(Path(self._tmp.name) / "egress.log")
        self.db_path = str(Path(self._tmp.name) / "qa.db")
        self.effects_log = str(Path(self._tmp.name) / "effects.jsonl")
        self._proc: Optional[subprocess.Popen] = None
        self._log: Any = None
        self.log_path = ""

    def start(self) -> "FixtureServer":
        """프로세스를 띄우고, 서버가 스스로 받은 번호를 로그에 적을 때까지 기다린다.

        번호를 미리 골라 넘기거나 두드려 보지 않는다. 윈도우는 빈 번호를 모든 프로그램에 차례로 나눠 주어서, 서버가 뜨는
        수십 초 사이 같은 번호가 남에게 갈 수 있다. 그 문이 열린 것을 우리 서버로 알면 첫 요청이 거부된다.
        """
        env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8", **self._prepare_roles(), **self.extra_env}
        self.log_path = str(Path(self._tmp.name) / "server.log")
        cmd = [sys.executable, "-m", f"tools.qa.fixtures.{self.name}", "--tree", self.tree,
               "--db", self.db_path, "--egress-log", self.egress_log, "--database-url", self.database_url]
        # 출력은 파일로 보낸다. 관(PIPE)으로 잡고 안 읽으면 요청이 쌓여 관이 차고 서버가 멈춘다.
        self._log = open(self.log_path, "wb")
        self._proc = subprocess.Popen(cmd, cwd=str(REPO_ROOT), env=env, stdout=self._log, stderr=subprocess.STDOUT)
        started = time.monotonic()
        while time.monotonic() - started < self.timeout:
            if self._proc.poll() is not None:
                break
            self.port = self._served_port()
            if self.port:
                self.base_url = f"http://127.0.0.1:{self.port}"
                return self
            time.sleep(0.2)
        code, waited, tail = self._proc.poll(), time.monotonic() - started, self._log_tail()
        self.stop()
        why = "아직 안 뜸" if code is None else f"종료 코드 {code}"
        raise RuntimeError(f"준비물 서버가 뜨지 못했습니다({why}, {waited:.0f}초):\n{tail}")

    def _served_port(self) -> int:
        """서버가 로그에 적은 제 번호. 아직 안 적었으면 0."""
        log = Path(self.log_path).read_text(encoding="utf-8", errors="replace")
        found = re.search(rf"{_READY}(\d+) ready_after=", log)
        return int(found.group(1)) if found else 0

    def _prepare_roles(self) -> dict[str, str]:
        """준비물 모듈의 `LOGINS` · `ENV` 를 읽어 역할 계정 목록을 정하고 서버에 줄 환경 변수를 돌려준다."""
        mod = importlib.import_module(f"tools.qa.fixtures.{self.name}")
        logins, env = getattr(mod, "LOGINS", None) or {}, dict(getattr(mod, "ENV", None) or {})
        if logins:
            password = secrets.token_urlsafe(12)
            self.logins.update({label: (spec["username"], password) for label, spec in logins.items()})
            env[ROLE_PASSWORD_ENV] = password
        return env

    def login_for(self, label: str) -> tuple[str, str]:
        """이름표(admin · installer · shipper)에 맞는 (사용자 이름, 비밀번호). 이 준비물에 없으면 LookupError."""
        if label not in self.logins:
            raise LookupError(f"준비물 {self.name} 에는 로그인 이름표 '{label}' 이 없습니다(있는 것: {sorted(self.logins)})")
        return self.logins[label]

    def _log_tail(self) -> str:
        """서버 로그 끝 30줄."""
        try:
            self._log.flush()
            text = Path(self.log_path).read_text(encoding="utf-8", errors="replace")
        except (OSError, AttributeError):
            return ""
        return "\n".join(text.splitlines()[-30:])

    def egress_requests(self) -> list[str]:
        """막힌 바깥 요청 목록(비어 있어야 정상)."""
        try:
            return [x for x in Path(self.egress_log).read_text(encoding="utf-8").splitlines() if x.strip()]
        except FileNotFoundError:
            return []

    def stop(self) -> None:
        """서버를 끝내고 임시 폴더를 지운다. 포트는 프로세스와 함께 닫힌다."""
        proc, self._proc = self._proc, None
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=10)
        log, self._log = getattr(self, "_log", None), None
        if log is not None:
            log.close()
        with contextlib.suppress(OSError):
            self._tmp.cleanup()

    def __enter__(self) -> "FixtureServer":
        return self.start()

    def __exit__(self, *exc: Any) -> None:
        self.stop()


def port_is_open(port: int) -> bool:
    """이 컴퓨터의 포트가 열려 있는지."""
    with socket.socket() as s:
        s.settimeout(1.0)
        return s.connect_ex(("127.0.0.1", port)) == 0


@contextlib.contextmanager
def running(name: str, **kw: Any) -> Iterator[FixtureServer]:
    """`FixtureServer` 를 with 문으로 쓰는 짧은 길."""
    with FixtureServer(name, **kw) as srv:
        yield srv
