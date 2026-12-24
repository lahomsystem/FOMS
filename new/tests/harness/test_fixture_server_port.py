"""준비물 서버의 번호는 서버가 스스로 받은 것을 쓴다.

윈도우는 빈 번호를 모든 프로그램에 차례로 나눠 준다. 미리 골라 둔 번호는 서버가 뜨는 수십 초 사이 남에게 넘어가고,
그 문이 열린 것만 보면 우리 서버가 뜬 줄 안다(12-23 시험이 몰린 때 `test_before_after` 아홉 개가 이렇게 깨진 것으로 본다).
"""
from __future__ import annotations

import socket
import subprocess
import sys
import urllib.request

import pytest

from tools.qa import fixtures

#: 앱 대신 뜨는 작은 서버. 진짜처럼 늦게 뜨고, 뜨면 받은 번호를 같은 꼴로 적는다.
_SERVER = """
import http.server, sys, time
class Ours(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.end_headers(); self.wfile.write(b"ours")
port = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 0
print("SERVING soon", flush=True)
time.sleep(1)
srv = http.server.HTTPServer(("127.0.0.1", port), Ours)
print("a line without an end ", end="", file=sys.stderr, flush=True)
print(f"SERVING {srv.server_port} ready_after=1.0s", flush=True)
srv.serve_forever()
"""


@pytest.fixture
def launch(monkeypatch):
    """준비물 서버 자리에 `code` 를 띄운다. 번호를 미리 정해 두었으면 그 번호로 남의 문을 먼저 연다."""
    real, doors = subprocess.Popen, []

    def use(code: str) -> None:
        def popen(cmd, **kw):
            port = int(cmd[cmd.index("--port") + 1]) if "--port" in cmd else 0
            if port:
                doors.append(socket.create_server(("127.0.0.1", port)))
            return real([sys.executable, "-c", code, *cmd[3:]], **kw)

        monkeypatch.setattr(fixtures.subprocess, "Popen", popen)

    yield use
    for door in doors:
        door.close()


def test_a_stranger_on_a_guessed_number_is_not_taken_for_our_server(launch):
    launch(_SERVER)
    with fixtures.FixtureServer("as_owners", timeout=30) as srv:
        assert urllib.request.urlopen(srv.base_url, timeout=30).read() == b"ours"


@pytest.mark.parametrize("code, timeout, why, log", [
    ("print('SERVING soon'); raise SystemExit('broken seed')", 30, "종료 코드 1", "broken seed"),
    # 로그 글은 따지지 않는다. PC 가 바쁘면 2초 안에 파이썬이 뜨지도 못한다.
    ("import time; print('SERVING soon', flush=True); time.sleep(60)", 2, "아직 안 뜸", ""),
], ids=["dies", "never-ready"])
def test_a_server_that_never_comes_up_is_reported_with_its_log(launch, code, timeout, why, log):
    launch(code)
    with pytest.raises(RuntimeError) as err, fixtures.FixtureServer("as_owners", timeout=timeout):
        pass
    assert why in str(err.value) and log in str(err.value)
