"""네이버 화면에서 되풀이하는 일. 네이버 구역의 옛 코드를 지울 때 `naver*.py` 를 모두 함께 지운다."""
from __future__ import annotations

import datetime
from typing import Any

from tools.qa.behave.tab import Look, Tab
from tools.qa.page_text import Screen

DESK = "/admin/naver-ingest/triage"
HISTORY = "/admin/naver-ingest/triage?tab=all"
#: 작업대의 뿌리와 그 밖에 뜨는 창.
DESK_ROOT = ".naver-workbench"
WINDOWS = ".modal.show, dialog[open]"
CLOSE = ".modal.show [data-bs-dismiss=modal]"
#: 보낸 일이 끝났는지 몇 초마다 묻는 주소. 묻는 횟수는 돌릴 때마다 다르다.
WAITING = "/triage/fulfillment-state"
#: 위쪽 메뉴의 높이를 재어 적어 둔 값. 글꼴이 다 뜨기 전에 쟀는지에 따라 1~2픽셀이 엇갈린다.
UNSEEN = ("--wb-nav-h", "class", "style", "hidden")
DESK_LOOK = Look(page=DESK, screen=Screen(whole=(DESK_ROOT, WINDOWS), texts=(DESK_ROOT, WINDOWS), unseen=UNSEEN, styled=True, history=True, storage="naver|wb"),
                 quiet=("/api/notices", "notif"), headers=True, rest=700)


def house(link_id: int) -> str:
    """그 집을 연 작업대 주소."""
    return f"{DESK}?tab=work&link_id={link_id}"


def move_clock(tab: Tab, seconds: int) -> None:
    """멈춰 둔 화면의 시계를 처음 시각에서 `seconds` 초 뒤로 옮긴다. 막 열린 시트는 이만큼 지나야 안의 단추를 받는다."""
    tab.page.clock.set_fixed_time(datetime.datetime.fromisoformat(tab.clock) + datetime.timedelta(seconds=seconds))


def send(tab: Tab, target: str, name: str = "", ms: int | None = None) -> None:
    """보내는 단추를 누르고, 화면을 새로 받으면 다 뜬 뒤에 적는다. 몇 초마다 되묻는 읽기의 수는 돌릴 때마다 달라 보지 않는다."""
    if tab.press(target, ms=ms):
        tab.page.wait_for_function("() => document.body && document.readyState === 'complete'", timeout=60_000)
        tab.snap(name or f"보냄 {target}", merge="")


def say_no(tab: Tab) -> None:
    """이 탭에서 다음부터 뜨는 확인 창을 모두 취소한다. 새 탭을 열면 다시 불러야 한다."""
    def refuse(dialog: Any) -> None:
        tab.note("취소한 물음", f"{dialog.type} {dialog.message}")
        dialog.dismiss()

    tab.page.remove_listener("dialog", tab._accept_dialog)
    tab.page.on("dialog", refuse)
