"""준비물 서버를 여는 브라우저와, 서버를 켠 채 구역 스위치를 바꾸는 손잡이.

    with FixtureServer("completion", env={CLOCK_ENV: clock}) as server, sync_playwright() as pw:
        AreaSwitch(signed_in(server, "admin"), "completion", "/erp/completion", "").turn("all")  # old · admin · all
        context = open_context(pw, server, "sales", "phone")                 # 로그인한 새 브라우저
        page = still_page(context, clock)                                    # 시계가 멈춘 빈 화면
        context.browser.close()
"""
from __future__ import annotations

import datetime
import re
import time
from typing import Any, Callable

from tools.qa.before_after import PC_UA, Client, Visit
from tools.qa.cdn_shelf import send
from tools.qa.fixtures import FixtureServer
from tools.qa.same_styles import CDN, LOAD_LIMIT_MS, MEASURING, wait_for_ports

#: 누르기 하나를 기다리는 시간. 화면이 뜨는 것은 LOAD_LIMIT_MS 까지 기다린다.
ACTION_LIMIT_MS = 10_000
#: 서버가 스위치 값을 기억하는 3초(`foms/platform/area_switch.py`)보다 조금 길게 쉰다.
REMEMBERED_SECONDS = 3.5
SWITCHES = "/admin/area-switches"


def signed_in(server: FixtureServer, who: str) -> Client:
    """그 계정으로 로그인한 연결. 못 들어가면 RuntimeError."""
    client = Client(server.base_url, PC_UA)
    if not client.login(*server.login_for(who)):
        raise RuntimeError(f"로그인 실패 {who} {server.tree}")
    return client


def open_context(pw: Any, server: FixtureServer, who: str, size: str) -> Any:
    """로그인한 새 브라우저. 부트스트랩과 글꼴 말고는 바깥 주소를 막는다. 다 쓰면 `context.browser.close()` 로 닫는다."""
    from tools.qa.mockup_extract import make_context

    wait_for_ports()
    context = make_context(pw, size)
    context.set_default_navigation_timeout(LOAD_LIMIT_MS)
    context.set_default_timeout(ACTION_LIMIT_MS)
    carry_cookies(context, signed_in(server, who))
    context.route("**/*", lambda route: _let_through(route, server.base_url))
    return context


def carry_cookies(context: Any, client: Client) -> None:
    """로그인한 것을 브라우저에 옮긴다."""
    context.add_cookies([{"name": name, "value": value, "url": client.base} for name, value in client.cookies.items()])


def _let_through(route: Any, base: str) -> None:
    url = route.request.url
    if url.startswith((base, "data:", "blob:", *CDN)) and not url.startswith(tuple(base + path for path in MEASURING)):
        send(route)
    else:
        route.abort()


def still_page(context: Any, clock: str) -> Any:
    """시계와 움직임을 멈춘 빈 화면."""
    page = context.new_page()
    page.clock.set_fixed_time(datetime.datetime.fromisoformat(clock))
    page.emulate_media(reduced_motion="reduce")
    return page


def shows_new_code(html: str, area: str, new_mark: str) -> bool:
    """그 구역의 새 코드가 그린 화면인지. `new_mark` 는 새 화면에만 있는 글이다.

    비어 있으면 새 화면만 부르는 묶음 파일 `dist/<구역>.js` 를 찾는다. 파일 이름은 _ 대신 - 로 쓰기도 한다.
    """
    marks = (new_mark,) if new_mark else (f"dist/{area}.js", f"dist/{area.replace('_', '-')}.js")
    return any(mark in html for mark in marks)


def chosen_mode(html: str, area: str) -> str:
    """스위치 화면에서 그 구역에 골라져 있는 값(old · admin · all). 그 구역이 없으면 빈 글."""
    form = html.partition(f'name="area" value="{area}"')[2].partition("</form>")[0]
    found = re.search(r'value="(\w+)"[^>]*aria-current="true"', form)
    return found[1] if found else ""


class AreaSwitch:
    """관리 화면의 구역 스위치. 바꾼 뒤 정말 그쪽 화면이 나오는지 확인한다."""

    def __init__(self, boss: Client, area: str, page_path: str, new_mark: str | None, viewer: Client | None = None) -> None:
        """Args:
            boss: 관리자로 로그인한 연결.
            area: 구역 이름.
            page_path: 그 구역의 화면 주소.
            new_mark: 새 화면에만 있는 글. 비우면 묶음 파일로 알아본다(`shows_new_code`). None 이면 스위치 화면에 적힌 값만 본다.
            viewer: 관리자가 볼 수 없는 화면이면, 그 화면을 볼 수 있는 계정의 연결.
        """
        self.boss, self.area, self.page_path, self.new_mark = boss, area, page_path, new_mark
        self.viewer = viewer or boss

    def turn(self, mode: str, rest: Callable[[float], Any] = time.sleep) -> None:
        """스위치를 바꾸고 서버가 새 값을 읽을 때까지 쉰다. 바뀌지 않으면 RuntimeError.

        Args:
            mode: old · admin · all.
            rest: 쉬는 방법(초). 화면을 열어 둔 채라면 그 화면이 멈추지 않게 화면의 기다리기를 준다.
        """
        code, _, _ = self.boss.send(Visit("", SWITCHES, "POST", form={"area": self.area, "mode": mode}))
        rest(REMEMBERED_SECONDS)
        if code not in (302, 303) or not self._took(mode):
            mark = "스위치 화면에 적힌 값" if self.new_mark is None else self.new_mark or f"dist/{self.area}.js"
            raise RuntimeError(f"구역 스위치가 {mode} 로 바뀌지 않았습니다(응답 {code}). 새 화면에만 있어야 할 글은 "
                               f"'{mark}' 입니다. 다른 글로 알아보려면 표의 new_mark 에 적어 주세요")

    def _took(self, mode: str) -> bool:
        if self.new_mark is None:
            return chosen_mode(self.boss.send(Visit("", SWITCHES))[2], self.area) == mode
        return shows_new_code(self.viewer.send(Visit("", self.page_path))[2], self.area, self.new_mark) == (mode != "old")
