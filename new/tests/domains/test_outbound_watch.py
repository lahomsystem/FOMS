"""시험과 견주기 서버가 이 컴퓨터 밖으로 나가지 못하는지 본다.

막는 장치는 한번 켜면 그 프로세스에서 꺼지지 않고 나가려 한 시험을 실패로 만든다. 그래서 일부러 나가려는 시험은 따로 띄운
pytest 에서 돌린다. 갈 곳은 세상에 없는 이름(`*.invalid`)과 문서에만 쓰는 주소(192.0.2.1)다.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]

SAMPLE = '''
import asyncio, socket, threading, urllib.request
from contextlib import suppress
import httpx, pytest, requests

@pytest.mark.parametrize("url", ["http://name.invalid/", "http://192.0.2.1/"])
@pytest.mark.parametrize("get", [requests.get, httpx.get, urllib.request.urlopen])
def test_library(get, url):
    with suppress(Exception):
        get(url, timeout=5)

@pytest.mark.parametrize("way", ["connect", "connect_ex"])
def test_raw(way):
    with socket.socket() as s, suppress(OSError):
        getattr(s, way)(("192.0.2.1", 443))

def test_datagram():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s, suppress(OSError):
        s.sendto(b"x", ("192.0.2.1", 9))

@pytest.mark.parametrize("host", ["name.invalid", "192.0.2.1"])
def test_asyncio(host):
    with suppress(OSError):
        asyncio.run(asyncio.wait_for(asyncio.open_connection(host, 443), 5))

def test_thread():
    def send():
        with suppress(OSError):
            socket.create_connection(("192.0.2.1", 443))
    t = threading.Thread(target=send)
    t.start()
    t.join()

@pytest.mark.xfail
def test_expected_failure():
    socket.create_connection(("192.0.2.1", 443))

@pytest.fixture
def leaky():
    with suppress(OSError):
        socket.create_connection(("192.0.2.1", 443))

def test_leaky_fixture(leaky):
    pass

def test_local_is_free():
    async def ask(port):
        _, writer = await asyncio.open_connection("127.0.0.1", port)
        writer.close()
    with socket.create_server(("127.0.0.1", 0)) as server:
        port = server.getsockname()[1]
        for host in ("127.0.0.1", "localhost"):
            socket.create_connection((host, port)).close()
        asyncio.run(ask(port))
'''
LEAKY = ["library", "raw", "datagram", "asyncio", "thread", "expected_failure", "leaky_fixture"]

GEVENT = '''
from gevent import monkey
monkey.patch_all()
import requests
from gevent import socket
from tools.qa.outbound_guard import block_outbound

def say(kind, target):
    print("막음", kind, target)
    return target

block_outbound(say)
for go in (lambda: requests.get("http://name.invalid/", timeout=5), lambda: socket.socket().connect(("192.0.2.1", 443))):
    try:
        go()
    except OSError:
        pass
with socket.create_server(("127.0.0.1", 0)) as server:
    socket.create_connection(server.getsockname()).close()
'''

ALLOWED_NAME = '''
import socket
from tools.qa.outbound_guard import block_outbound

block_outbound(lambda kind, target: print("막음", kind, target) or target, frozenset({"db.invalid"}))
for go in (lambda: socket.getaddrinfo("db.invalid", 5432), lambda: socket.getaddrinfo("other.invalid", 5432),
           lambda: socket.socket().connect(("192.0.2.1", 5432))):
    try:
        go()
    except OSError:
        pass
'''

LOCAL_PROXY = '''
import os, socket, urllib.request
import httpx, requests
from tools.qa.outbound_guard import block_outbound

proxy = socket.create_server(("127.0.0.1", 0))
where = "http://127.0.0.1:%d" % proxy.getsockname()[1]
for name in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY"):
    os.environ[name] = os.environ[name.lower()] = where
block_outbound(lambda kind, target: print("막음", kind, target) or target)
print("남은 설정", sorted(urllib.request.getproxies()))
for get in (requests.get, httpx.get, urllib.request.urlopen):
    for url in ("http://name.invalid/", "https://name.invalid/"):
        try:
            get(url, timeout=2)
        except (OSError, httpx.HTTPError):
            pass
proxy.setblocking(False)
try:
    proxy.accept()
    print("프록시까지 갔음")
except BlockingIOError:
    print("프록시에 온 것 없음")
'''

COMPARE_SERVER = '''
import sys
from pathlib import Path
import httpx, requests
from tools.qa import compare_server, fixtures

folder = Path(sys.argv[1])
fixtures.install_egress_guard(str(folder / "egress.log"))
compare_server.record_outbound(compare_server.Effects(folder / "effects.jsonl"))
for post in (requests.post, httpx.post):
    try:
        post("http://name.invalid/send", data={"text": "hello"}, timeout=5)
    except (requests.RequestException, httpx.HTTPError):
        pass
'''


def _python(*args: str, **env: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, "-X", "utf8", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                          env={**os.environ, "PYTHONPATH": str(ROOT), **env}, timeout=300)


def _run_sample(folder: Path, mode: str) -> str:
    """이 저장소의 conftest 를 그대로 써서 본보기 시험을 xdist 일꾼에게 돌리고 출력을 돌려준다.

    CI 가 시험을 나눠 돌리는 값은 비운다. 물려받으면 본보기 시험이 다른 몫으로 빠져 하나도 돌지 않는다.
    """
    path = folder / "test_sample.py"
    path.write_text(SAMPLE, encoding="utf-8")
    done = _python("-m", "pytest", str(path), "-p", "tests.conftest", "-p", "no:cacheprovider", "-p", "no:playwright",
                   "-n", "1", "-rA", "--rootdir", str(folder), FOMS_OUTBOUND_WATCH=mode, FOMS_TEST_SHARD="")
    return done.stdout + done.stderr


def _table(out: str) -> dict[str, int]:
    """끝에 나온 표에서 {시험 이름(대괄호 앞): 막은 횟수의 합}."""
    counts: dict[str, int] = {}
    for times, name in re.findall(r"^ *(\d+)번  \S+  \S*::test_(\w+)", out, re.M):
        counts[name] = counts.get(name, 0) + int(times)
    return counts


@pytest.mark.parametrize("mode", ["block", "count"])
def test_every_way_out_is_blocked_and_listed(tmp_path: Path, mode: str) -> None:
    out = _run_sample(tmp_path, mode)
    table = _table(out)
    assert sorted(table) == sorted(LEAKY), out
    assert table["library"] == 6 and table["asyncio"] == 2, out
    result = {name: word for word, name in re.findall(r"^(PASSED|FAILED|ERROR|XFAIL) \S*::test_(\w+)", out, re.M)}
    assert result.pop("local_is_free") == "PASSED", out
    if mode == "count":
        assert result == {**dict.fromkeys(LEAKY, "PASSED"), "expected_failure": "XFAIL"}, out
    else:
        assert result == {**dict.fromkeys(LEAKY, "FAILED"), "leaky_fixture": "ERROR"}, out
        assert "test_raw[connect] · 갈 곳: 192.0.2.1:443 · 1번" in out


def test_gevent_sockets_are_blocked() -> None:
    done = _python("-c", GEVENT)
    assert done.returncode == 0, done.stderr
    assert done.stdout.split("\n")[:-1] == ["막음 DNS name.invalid", "막음 CONNECT 192.0.2.1:443"]


def test_a_named_host_can_be_looked_up_but_not_reached() -> None:
    done = _python("-c", ALLOWED_NAME)
    assert done.returncode == 0, done.stderr
    assert done.stdout.split("\n")[:-1] == ["막음 DNS other.invalid", "막음 CONNECT 192.0.2.1:5432"]


def test_a_proxy_on_this_computer_does_not_carry_requests_outside() -> None:
    done = _python("-c", LOCAL_PROXY)
    assert done.returncode == 0, done.stderr
    assert done.stdout.split("\n")[:-1] == ["남은 설정 ['no']", *["막음 DNS name.invalid"] * 6, "프록시에 온 것 없음"]


def test_compare_server_writes_the_request_down_before_it_is_blocked(tmp_path: Path) -> None:
    done = _python("-c", COMPARE_SERVER, str(tmp_path))
    assert done.returncode == 0, done.stderr
    sent = [json.loads(line) for line in (tmp_path / "effects.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [(x["method"], x["url"], x["body"]) for x in sent] == [("POST", "http://name.invalid/send", "text=hello")] * 2
    assert (tmp_path / "egress.log").read_text(encoding="utf-8").splitlines() == ["DNS name.invalid"] * 2
