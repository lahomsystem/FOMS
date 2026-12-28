"""적기 전에 서버와 오가는 것이 끝나기를 기다린다. 출고 일정판 · 출고 설정 · 쉬는 날 장면이 함께 쓴다.

출고 화면은 저장한 뒤 표를 새로 받거나 화면을 통째로 새로 읽고, 다 그린 뒤에도 설정과 추천을 더 읽는다. 정해 둔 시간만 기다리면
컴퓨터가 바쁠 때 덜 그린 화면이 적혀 같은 코드끼리도 달라 보인다.
"""
from __future__ import annotations

import time
from functools import wraps
from typing import Any, Callable

from tools.qa.behave.tab import Run, Tab

#: 이만큼(초) 오가는 것이 없으면 끝난 것으로 본다. LIMIT 를 넘기면 더 기다리지 않고 적는다.
QUIET, LIMIT = 0.6, 12.0
#: 끝나지 않고 이어지는 연결.
ENDLESS = "/socket.io/"


def settled(act: Callable[[Tab], None]) -> Callable[[Tab], None]:
    """`act` 가 장면을 적을 때마다, 정한 시간을 기다린 뒤 오가는 것이 끝날 때까지 더 기다리게 한다."""

    @wraps(act)
    def run(tab: Tab) -> None:
        going: set[Any] = set()
        last = [time.monotonic()]
        write, rest = tab.snap, tab.look.rest

        def start(request: Any) -> None:
            if ENDLESS not in request.url:
                going.add(request)
                last[0] = time.monotonic()

        def finish(request: Any) -> None:
            going.discard(request)
            last[0] = time.monotonic()

        def snap(name: str, ms: int | None = None, merge: str | None = None) -> None:
            tab.page.wait_for_timeout(rest if ms is None else ms)
            limit = time.monotonic() + LIMIT
            while time.monotonic() < limit and (going or time.monotonic() - last[0] < QUIET):
                tab.page.wait_for_timeout(100)
            going.clear()
            write(name, 100, merge)

        tab.page.on("request", start)
        tab.page.on("requestfinished", finish)
        tab.page.on("requestfailed", finish)
        tab.snap = snap  # type: ignore[method-assign]
        act(tab)

    return run


def all_settled(runs: list[Run]) -> list[Run]:
    """묶음마다 `settled` 를 씌운다. 함수 이름은 그대로여서 골라 돌리는 법도 그대로다."""
    return [Run(one.who, one.size, settled(one.act)) for one in runs]
