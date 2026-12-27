"""구역 스위치를 바꾸는 순간, 그 화면을 열어 둔 탭에서 옛 스크립트와 새 스크립트가 겹치지 않는지 본다.

    python -X utf8 tools/qa/switch_moment.py completion [--as admin] [--size pc]

서버 하나를 띄우고 스위치만 바꾼다. 네 가지를 본다: 다른 화면에 갔다 온 탭과 그 자리에 있던 탭에서 저마다 옛 → 새, 새 → 옛.
스위치를 바꾼 탭과 바꾸지 않은 탭에서 똑같이 눌러(`tools/qa/profiles/<구역>.py` 의 `presses`) 화면 · 모양 · 보낸 요청 · 오류를 견준다.
그 자리에 있던 탭은 누르다가 화면을 새로 받기도 한다. 그래서 장면마다 옛 화면이나 새 화면 가운데 하나와 통째로 같은지 본다.
종료 코드: 0 모두 같음 · 1 다른 것이 있음 · 2 서버가 못 뜨거나 스위치가 안 바뀜.
"""
from __future__ import annotations

import argparse
import sys
import time
from dataclasses import dataclass
from itertools import zip_longest
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tools.qa.area_profiles import DAY, SIZES, AreaProfile, profile_of  # noqa: E402
from tools.qa.behave.tab import SCENE, Look, Tab  # noqa: E402
from tools.qa.compare_server import CLOCK_ENV  # noqa: E402
from tools.qa.fixture_browser import AreaSwitch, open_context, signed_in  # noqa: E402
from tools.qa.fixtures import FixtureServer  # noqa: E402
from tools.qa.same_actions import Record, judge, scenes_of  # noqa: E402
from tools.qa.same_styles import LOAD_LIMIT_MS  # noqa: E402

OLD, NEW = "old", "all"
KOREAN = {OLD: "옛 코드", NEW: "새 코드"}
#: 화면과 상관없이 제때 도는 요청.
QUIET = ("notif", "/api/notices", "/api/foms/")
#: 셸이 실리는 화면이면 셸이 준비될 때까지 기다린다. 관리 화면처럼 셸이 없는 곳은 여느 링크처럼 통째로 옮겨 간다.
READY = "() => !document.querySelector('script[src*=\"runtime/erp-shell\"]') || !!(window.FOMS_ERP_SHELL && window.FOMS_ERP_SHELL.navigateByShell)"
LEAVE = "to => { if (window.FOMS_ERP_SHELL) window.FOMS_ERP_SHELL.navigateByShell(to); else location.href = to; }"
WHOLE = "to => { location.href = to; }"
TOUCH = "() => document.dispatchEvent(new Event('pointermove'))"
ARRIVED = "([path, root, inside]) => document.readyState === 'complete' && location.pathname === path && !!document.querySelector(root) === inside"


@dataclass
class Bench:
    """서버 하나와 그 스위치. 볼 때마다 새 브라우저에서 탭을 연다."""

    pw: Any
    server: FixtureServer
    profile: AreaProfile
    switch: AreaSwitch
    who: str
    size: str

    def open(self, mode: str) -> Tab:
        """스위치를 그쪽으로 돌리고 화면을 연다. 화면이 처음 열릴 때 심는 쿠키(기기 종류)까지 갖춘 탭에서 시작하려고 두 번 연다."""
        self.switch.turn(mode)
        look = Look(page=self.profile.page, screen=self.profile.screen(), quiet=QUIET, rest=900)
        tab = Tab(open_context(self.pw, self.server, self.who, self.size), self.server.base_url, DAY, look)
        for _ in range(2):
            tab.new_page(self.profile.page, ms=1800)
        return tab

    def hop(self, tab: Tab, to: str, how: str = LEAVE) -> str:
        """차림표를 누른 것처럼 옮기고, 셸이 본문만 갈아 끼웠는지 화면을 통째로 읽었는지 돌려준다."""
        tab.page.wait_for_function(READY, timeout=LOAD_LIMIT_MS)
        tab.page.evaluate(how, to)
        tab.page.wait_for_function(ARRIVED, arg=[to, self.profile.root, to == self.profile.page], timeout=LOAD_LIMIT_MS)
        tab.page.wait_for_timeout(3000)
        return "본문만 바뀜" if tab.page.evaluate("window.__same === 1") else "통째로 읽음"

    def finish(self, tab: Tab) -> Record:
        """지금부터 누르며 적은 것만 남긴다."""
        tab.forget()
        tab.log.clear()
        tab.snap("처음")
        self.press_all(tab)
        tab.context.browser.close()
        return Record(tab.log, tab.saw_area)

    def press_all(self, tab: Tab) -> None:
        for step in self.profile.presses_for(self.size):
            tab.do(step)

    def stayed(self, first: str, then: str) -> Record:
        """쓰고 있는 탭에서 스위치를 바꾸고 그 자리에서 누른다. 가만히 둔 탭은 스스로 새로 읽으므로 먼저 한 번 만진다."""
        tab = self.open(first)
        tab.page.evaluate(TOUCH)
        self.turn_beside(tab, first, then)
        return self.finish(tab)

    def came_back(self, first: str, then: str, how: str = LEAVE) -> tuple[Record, str]:
        """누르다가 다른 화면에 간 사이 스위치를 바꾸고, `how` 로 돌아와서 다시 누른다. (기록, 돌아온 길)"""
        tab = self.open(first)
        self.press_all(tab)
        tab.page.evaluate("window.__same = 1")  # 화면을 통째로 다시 읽으면 사라지는 표시
        self.hop(tab, self.profile.away)
        self.turn_beside(tab, first, then)
        way = self.hop(tab, self.profile.page, how)
        return self.finish(tab), way

    def turn_beside(self, tab: Tab, first: str, then: str) -> None:
        """탭을 열어 둔 채 스위치를 바꾼다. 쉬는 동안 탭이 멈추지 않게 탭의 기다리기를 쓴다."""
        if then != first:
            self.switch.turn(then, rest=lambda seconds: tab.page.wait_for_timeout(seconds * 1000))


def whole_scenes(got: Record, before: Record, after: Record) -> Record:
    """장면마다 바꾼 뒤의 화면과 통째로 같으면 그것을, 아니면 바꾸기 전의 화면을 골라 견줄 기록을 만든다."""
    sides = zip_longest(*(scenes_of(one.lines) for one in (got, before, after)), fillvalue=("없음", []))
    (_, start), *scenes = [new if seen == new[1] else old for (_, seen), old, new in sides]
    return Record([*start, *(line for name, rows in scenes for line in (SCENE + name, *rows))], before.saw_area)


def compare(bench: Bench, show: int) -> int:
    """스위치를 바꾼 탭을 바꾸지 않은 탭과 견주고 다른 것의 수를 돌려준다."""
    turns, bad = ((OLD, NEW), (NEW, OLD)), 0
    usual = {mode: bench.came_back(mode, mode) for mode in (OLD, NEW)}
    for first, then in turns:
        got, way = bench.came_back(first, then)
        want, usual_way = usual[then]
        if way != usual_way:  # 통째로 읽었으면, 스위치를 바꾸지 않고 통째로 읽어 돌아온 탭과 견준다(쿠키와 저장해 둔 값은 남아 있다)
            want, _ = bench.came_back(then, then, WHOLE)
        bad += judge(f"다른 화면에 갔다 옴 · {KOREAN[first]} → {KOREAN[then]} · {way}", [(want, got)], show)
    still = {mode: bench.stayed(mode, mode) for mode in (OLD, NEW)}
    for first, then in turns:
        got = bench.stayed(first, then)
        bad += judge(f"그 자리에 있음 · {KOREAN[first]} → {KOREAN[then]}", [(whole_scenes(got, still[first], still[then]), got)], show)
    return bad


def main(argv: list[str] | None = None) -> int:
    from playwright.sync_api import sync_playwright

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("area", metavar="구역")
    ap.add_argument("--as", dest="who", default="admin")
    ap.add_argument("--size", default="pc", choices=SIZES)
    ap.add_argument("--show", type=int, default=14)
    args = ap.parse_args(argv)
    started = time.monotonic()
    try:
        profile = profile_of(args.area)
        with FixtureServer(profile.fixture, env={CLOCK_ENV: DAY}) as server, sync_playwright() as pw:
            switch = AreaSwitch(signed_in(server, "admin"), args.area, profile.page, profile.new_mark)
            bad = compare(Bench(pw, server, profile, switch, args.who, args.size), args.show)
    except (LookupError, RuntimeError) as err:
        print(err)
        return 2
    print(f"\n비교 4 · 다름 {bad} · {(time.monotonic() - started) / 60:.0f}분")
    return int(bad > 0)


if __name__ == "__main__":
    raise SystemExit(main())
