"""이 프로그램이 이 컴퓨터 밖으로 붙으려는 것을 막고, 막을 때마다 어디로 가려 했는지 알린다.

파이썬이 소켓을 쓸 때마다 내는 감사 알림(`sys.addaudithook`)에서 막는다. `socket` 의 함수를 바꿔 끼우면 gevent 처럼
제 소켓을 쓰는 것과, 먼저 함수를 꺼내 둔 코드가 빠져나간다. 한번 켜면 프로그램이 끝날 때까지 꺼지지 않는다.

프록시가 이 컴퓨터 안에 있으면 요청은 '안'으로 붙은 뒤 프록시가 밖으로 옮기므로 소켓만 보아서는 막히지 않는다.
그래서 켤 때 이 프로그램이 프록시를 쓰지 않게 한다.

파이썬 소켓을 쓰지 않는 것은 보이지 않는다. DB 드라이버와, 따로 띄운 프로그램(브라우저 · node · 다른 파이썬)이 그렇다.
"""
from __future__ import annotations

import asyncio
import ipaddress
import os
import socket
import sys
from collections.abc import Callable
from typing import Any

FIND_NAME = {"socket.getaddrinfo", "socket.gethostbyname"}
#: 이미 붙은 소켓으로 보낼 때는 주소가 None 이다. 그 주소는 붙을 때 보았다.
REACH = {"socket.connect", "socket.sendto", "socket.sendmsg"}


def is_local(host: Any) -> bool:
    """이 컴퓨터 안을 가리키는 이름이나 주소인지."""
    if isinstance(host, bytes):
        host = host.decode("utf-8", "ignore")
    if host in (None, "", "localhost"):
        return True
    try:
        return ipaddress.ip_address(str(host).strip("[]")).is_loopback
    except ValueError:
        return False


def block_outbound(on_try: Callable[[str, str], str], names: frozenset[str] = frozenset()) -> None:
    """바깥으로 가려는 것을 모두 막는다.

    Args:
        on_try: 막기 바로 앞에 부른다. 하려던 일(`DNS` · `CONNECT`)과 갈 곳을 받고, 오류에 적을 말을 돌려준다.
        names: 주소를 찾는 것까지는 두는 이름. psycopg 는 DB 에 붙기 전에 파이썬으로 이름을 찾는다. 붙는 것은 그대로 막는다.
    """
    _forget_proxies()

    def look_up(host: Any) -> None:
        target = host.decode("utf-8", "ignore") if isinstance(host, bytes) else str(host)
        if not is_local(host) and target not in names:
            raise socket.gaierror(socket.EAI_NONAME, on_try("DNS", target))

    def reach(address: Any) -> None:
        # 이 컴퓨터 안의 프로그램끼리 쓰는 유닉스 소켓은 주소가 (호스트, 포트)가 아니라 파일 이름이다.
        if isinstance(address, tuple) and not is_local(address[0]):
            raise ConnectionRefusedError(on_try("CONNECT", f"{address[0]}:{address[1]}"))

    def hook(event: str, args: tuple[Any, ...]) -> None:
        if event in FIND_NAME:
            look_up(args[0])
        elif event in REACH:
            reach(args[1])

    sys.addaudithook(hook)
    if sys.platform == "win32":
        _watch_windows_asyncio(reach)


def _forget_proxies() -> None:
    """지우면 곧장 붙으려다 막히고, 장부에도 프록시가 아니라 가려던 곳이 남는다. 따로 띄우는 프로그램도 물려받는다."""
    for name in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY"):
        os.environ.pop(name, None)
        os.environ.pop(name.lower(), None)
    # 지우기만 하면 윈도우 · macOS 에서는 운영체제에 적어 둔 프록시를 대신 읽는다.
    os.environ["NO_PROXY"] = os.environ["no_proxy"] = "*"


def _watch_windows_asyncio(reach: Callable[[Any], None]) -> None:
    """윈도우의 asyncio 는 운영체제에 바로 붙어 달라고 해서 감사 알림이 나지 않는다."""
    real_connect = asyncio.IocpProactor.connect

    def connect(self: Any, conn: Any, address: Any) -> Any:
        reach(address)
        return real_connect(self, conn, address)

    asyncio.IocpProactor.connect = connect
