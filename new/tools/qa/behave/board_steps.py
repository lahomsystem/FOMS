"""이력 · 검색 · 현황판 눌러 보기가 함께 쓰는 걸음. 셋의 옛 코드를 모두 지울 때 함께 지운다.

기다리는 시간을 못 박아 두면 컴퓨터가 바쁠 때 화면이 바뀌기 전에 적는다. 그래서 `patient` 를 붙인 함수는
서버에 보낸 것이 모두 돌아오고 잠잠해진 뒤에 적는다.
"""
from __future__ import annotations

import time
from functools import wraps
from typing import Any, Callable

from tools.qa.behave.tab import MISSED, Tab

#: 답이 끝나지 않는 연결. 기다리면 끝이 없다.
ENDLESS = ("socket.io", "/stream", "/events")
CALM, LONGEST = 0.6, 20.0
#: 현황판에서 옛 화면과 새 화면이 저마다 붙이는 표시. 옛 화면이 태그에 적던 움직임은 새 화면에서 data-board-… 로 바뀌었다.
# data-graft-done 은 공용 스크립트가 서버 답을 받은 뒤에 붙인다. 언제 붙는지는 이 화면과 상관없다.
UNSEEN = (
    "class", "style", "hidden", "onclick", "onchange", "data-board-filter", "data-board-save-draftsmen", "data-board-send-revision",
    "data-graft-done",
)
#: 주소가 짚은 주문의 줄. 부드럽게 굴러가 잠깐 물들었다가 2.6초 뒤에 빠진다.
FOCUSED = ".is-focused"
#: 도면 · 당일 실측 알림 창을 부르는 주소. 직원 화면을 통째로 덮어 아무것도 못 누른다. 이 구역 것이 아니라서 알림이 없다고 답한다.
ALERTS, NO_ALERTS = "**/erp/api/notifications/pending-interrupts", '{"success": true, "data": {"items": []}, "error": null}'


class Traffic:
    """탭 하나에서 보냈는데 아직 돌아오지 않은 것."""

    def __init__(self, page: Any) -> None:
        self.page = page
        self.waiting: set[Any] = set()
        self.last = time.monotonic()
        page.on("request", self._leave)
        page.on("requestfinished", self._arrive)
        page.on("requestfailed", self._arrive)

    def _leave(self, request: Any) -> None:
        if request.is_navigation_request() and request.frame == self.page.main_frame:
            self.waiting.clear()
        if not any(part in request.url for part in ENDLESS):
            self.waiting.add(request)
        self.last = time.monotonic()

    def _arrive(self, request: Any) -> None:
        self.waiting.discard(request)
        self.last = time.monotonic()

    def settle(self) -> None:
        """오가는 것이 없는 채로 `CALM` 초가 지날 때까지 기다린다. 아무리 길어도 `LONGEST` 초다."""
        start = self.last = time.monotonic()
        while time.monotonic() - start < LONGEST and (self.waiting or time.monotonic() - self.last < CALM):
            self.page.wait_for_timeout(50)

    def land(self) -> str:
        """굴러가던 화면이 서고 짚은 줄의 물이 빠질 때까지 기다린다. 짚은 줄이 있었으면 그 주문 번호를 준다."""
        found = self.page.locator(FOCUSED)
        focused = found.first.get_attribute("data-order-id") if found.count() else None
        if found.count():
            self.page.wait_for_function("target => !document.querySelector(target)", arg=FOCUSED, timeout=8000)
        before, now = -1, self.page.evaluate("() => scrollY")
        while before != now:
            self.page.wait_for_timeout(150)
            before, now = now, self.page.evaluate("() => scrollY")
        return focused or ""


def patient(act: Callable[[Tab], None]) -> Callable[[Tab], None]:
    """`act` 안에서 화면을 적을 때마다 오가는 것이 잠잠해지기를 먼저 기다리게 한다."""
    @wraps(act)
    def run(tab: Tab) -> None:
        plain, traffic = tab.snap, {tab.page: Traffic(tab.page)}

        def snap(name: str, ms: int | None = None, merge: str | None = None) -> None:
            if tab.page not in traffic:
                traffic[tab.page] = Traffic(tab.page)
            traffic[tab.page].settle()
            focused = traffic[tab.page].land()
            if focused:
                tab.log.append(f"  짚은 줄 {focused}")
            plain(name, 200 if ms is None else ms, merge)

        tab.answer(ALERTS, 200, NO_ALERTS)
        tab.snap = snap  # type: ignore[method-assign]
        try:
            act(tab)
        finally:
            del tab.snap

    return run


def tap(tab: Tab, target: str, nth: int = 0, name: str = "") -> bool:
    """그림 글꼴이 안 실려 크기가 0 이 된 단추에 누름을 바로 보내고 적는다. 그런 것이 없으면 까닭을 적고 False."""
    found = tab.page.locator(target)
    if found.count() <= nth:
        tab.log.append(f"{MISSED}{target} [{nth}] 없음")
        return False
    found.nth(nth).dispatch_event("click")
    tab.snap(name or f"누름 {target} [{nth}]")
    return True


def leave_and_return(tab: Tab, target: str, nth: int = 0) -> None:
    """화면을 떠나는 단추를 누르고 뒤로 돌아온다."""
    if tab.click(target, nth):
        tab.back()
