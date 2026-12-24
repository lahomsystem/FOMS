"""정산 화면의 네이버 정산 탭: 동기화를 부탁하고 끝날 때까지 지켜본다. 묶음은 `settlement.py` 의 RUNS 가 부른다.

화면은 2초마다 진행을, 10초마다 자료를 묻는다. 기다리지 않도록 시계를 열 배 빠르게 하고 서버의 답은 지어내서 준다.
정산 구역의 옛 코드를 지울 때 함께 지운다.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from tools.qa.behave.settlement_channel import CHANNEL, SUMMARY, SYNC, UNIT, YEAR, ledger
from tools.qa.behave.settlement_channel_answers import BOARD
from tools.qa.behave.tab import Tab

ASK, PROGRESS = "**/api/settlement/channel/sync", "**/api/settlement/channel/sync/progress"
#: 제때마다 되풀이해 묻는 주소.
POLL = "/sync/progress"
BACKFILL = "[data-settlement-ch-backfill-btn]"
QUEUED = {"success": True, "data": {"queued": True}}
FASTER = """() => {
  const wait = window.setTimeout; window.__waits = [];
  window.setTimeout = (work, ms, ...rest) => {
    if (ms === 2000 || ms === 10000) { window.__waits.push(ms); ms /= 10; }
    return wait(work, ms, ...rest);
  };
}"""


@dataclass
class Server:
    """동기화를 부탁받은 서버 흉내.

    Attributes:
        status, body: 부탁에 줄 답. 상태가 0 이면 끊는다.
        progress: 진행을 물을 때마다 차례로 줄 답. 마지막 것이 되풀이되고, None 은 끊김이다. 비우면 진짜 서버가 답한다.
        new_from: 자료를 몇 번째 물을 때부터 새 자료를 줄지. 0 이면 끝까지 그대로다.
        fails_from, failure: 자료를 몇 번째 물을 때부터 거절할지와 그 답(상태, 본문).
    """

    status: int = 200
    body: Any = None
    progress: tuple[Any, ...] = ()
    new_from: int = 0
    fails_from: int = 0
    failure: tuple[int, str] = (0, "")
    asked: bool = False
    reads: int = 0
    looks: int = 0

    def start(self, tab: Tab) -> None:
        """이 서버가 답하게 한다."""
        tab.page.route(BOARD, self._board)
        tab.page.route(ASK, self._ask)
        tab.page.route(PROGRESS, self._progress)

    def _ask(self, route: Any) -> None:
        self.asked = True
        _reply(route, self.status, QUEUED if self.body is None else self.body)

    def _progress(self, route: Any) -> None:
        if not self.progress:
            route.continue_()
            return
        body = self.progress[min(self.looks, len(self.progress) - 1)]
        self.looks += 1
        _reply(route, 200 if body else 0, body)

    def _board(self, route: Any) -> None:
        if not self.asked:
            route.continue_()
            return
        self.reads += 1
        if self.fails_from and self.reads >= self.fails_from:
            _reply(route, *self.failure)
        elif self.new_from and self.reads >= self.new_from:
            answer = json.loads(route.fetch().text())
            answer["data"]["sync"]["rev"] = f"새것{self.reads}"
            _reply(route, 200, answer)
        else:
            route.continue_()


def _reply(route: Any, status: int, body: Any) -> None:
    if status == 0:
        route.abort()
    else:
        route.fulfill(status=status, body=body if isinstance(body, str) else json.dumps(body), content_type="application/json")


def run_state(status: str, run_id: int = 7, progress: dict[str, Any] | None = None, **more: Any) -> dict[str, Any]:
    """진행을 물었을 때의 답. 화면이 `data` 를 두 번 꺼내 읽으므로 두 겹으로 싼다(진짜 서버의 답은 한 겹이라 진행이 늘 비어 보인다)."""
    return {"success": True, "data": {"success": True, "data": {"run_id": run_id, "status": status, "progress": progress, **more}}}


DAY = {"phase": "daily", "total_days": 45, "done_days": 12, "percent": 26, "current_date": "2026-11-20"}
RUNNING = run_state("RUNNING", progress=DAY)
FLAT_RUNNING = {"success": True, "data": {"run_id": 1, "status": "RUNNING", "progress": {"total_days": 10, "done_days": 5, "percent": 50}}}


def watch(tab: Tab, name: str, server: Server, *waits: int, backfill: bool = False) -> None:
    """동기화를 부탁하고 `waits`(밀리초)마다 적는다. `backfill` 이면 올해를 거슬러 채우는 단추를 누른다.

    자료를 되묻는 때(1초마다)와 적는 때가 겹치면 돌릴 때마다 달라지므로, `waits` 는 그 사이에 들도록 고른다.
    """
    tab.new_page(CHANNEL, server.start)
    if backfill:
        tab.press(YEAR)
    tab.page.evaluate(FASTER)
    tab.forget()
    tab.press(BACKFILL if backfill else SYNC, ms=60)
    tab.snap(f"{name} · 누름", 0, merge=POLL)
    for ms in waits:
        tab.snap(f"{name} · {ms} 뒤", ms, merge=POLL)
    tab.note("기다린 시간", sorted(set(tab.page.evaluate("window.__waits"))))


def sync_refused(tab: Tab) -> None:
    """부탁이 받아들여지거나, 바로 거절되거나, 엉뚱한 답이 온다."""
    watch(tab, "줄을 섬", Server(), 100, 1200)
    watch(tab, "이미 줄을 서 있음", Server(body={"success": True, "data": {"queued": False}}, new_from=2), 1500)
    watch(tab, "자료 없는 답", Server(body={"success": True}, new_from=1), 1400)
    for name, status, body in (("503", 503, {"success": False, "error": "대기열이 없습니다"}), ("500", 500, {"success": False, "error": "시험 오류"}),
                               ("끊김", 0, ""), ("글 아님", 502, "<html>"), ("막힘", 403, {"success": False})):
        watch(tab, name, Server(status, body), 1500)


def sync_board(tab: Tab) -> None:
    """부탁한 뒤 자료가 바뀔 때까지 열다섯 번 묻는다. 끝내 안 바뀌거나 자료를 못 받을 때도 본다."""
    watch(tab, "세 번째에 바뀜", Server(progress=(FLAT_RUNNING,), new_from=3), 3800)
    watch(tab, "끝까지 그대로", Server(), 20_000)
    watch(tab, "두 번째에 거절", Server(fails_from=2, failure=(500, '{"success":false,"error":"시험 오류"}')), 2700)
    watch(tab, "첫 번째에 끊김", Server(fails_from=1), 1700)


def sync_progress(tab: Tab) -> None:
    """진행 상태마다 머리말과 띠의 글이 바뀐다."""
    for name, state in (("날마다 받는 중", run_state("RUNNING", progress=DAY, elapsed_seconds=8)),
                        ("날을 모름", run_state("RUNNING", progress={**DAY, "current_date": None, "percent": 130})),
                        ("부가세 받는 중", run_state("RUNNING", progress={**DAY, "phase": "vat"}, elapsed_seconds=70)),
                        ("얼마나 했는지 모름", run_state("RUNNING"))):
        watch(tab, name, Server(progress=(state,)), 300, 900)


def sync_finished(tab: Tab) -> None:
    """지켜보던 동기화가 끝나거나 실패한다. 번호가 다른 것이 끝났을 때는 끝났다고 하지 않는다."""
    for name, last in (("성공", run_state("OK")), ("실패", run_state("FAILED", error="시험 까닭")), ("까닭 없는 실패", run_state("FAILED")),
                       ("한도 넘음", run_state("ABORTED_QUOTA")), ("번호가 다른 것이 끝남", run_state("OK", run_id=9))):
        watch(tab, name, Server(progress=(RUNNING, last)), 1400)
    watch(tab, "처음부터 다른 것이 끝나 있음", Server(progress=(run_state("OK", run_id=3),)), 1400)
    watch(tab, "성공했지만 자료를 못 받음", Server(progress=(RUNNING, run_state("OK")), fails_from=1, failure=(500, '{"success":false}')), 900)
    watch(tab, "진행을 못 물음", Server(progress=(None,)), 1400)


def sync_backfill(tab: Tab) -> None:
    """올해를 거슬러 채운다. 예순 번 물어도 그대로면 그만 지켜본다."""
    watch(tab, "거슬러 채움", Server(new_from=2), 200, 2600, backfill=True)
    watch(tab, "거슬러 채우기 거절", Server(503, {"success": False}), 700, backfill=True)
    watch(tab, "끝까지 그대로", Server(), 72_000, backfill=True)


def sync_meanwhile(tab: Tab) -> None:
    """지켜보는 동안 단위와 장부를 바꾸고 다른 탭으로 간다. 다른 탭에서도 계속 지켜본다. 자료를 몇 번 되물었는지는 보지 않는다."""
    watch(tab, "부탁함", Server(progress=(RUNNING,)), 100)
    tab.note("단추가 막혀 있음", tab.page.locator(SYNC).is_disabled())
    tab.page.locator(UNIT).select_option("week")
    tab.snap("지켜보며 단위를 바꿈", 1200, merge="")
    tab.press(ledger("commission"), ms=0)
    tab.snap("지켜보며 장부를 바꿈", 1200, merge="")
    tab.press(SUMMARY, ms=0)
    tab.snap("지켜보며 다른 탭으로", 1500, merge="")


SCENES = (sync_refused, sync_board, sync_progress, sync_finished, sync_backfill, sync_meanwhile)
