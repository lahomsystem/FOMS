"""기사 쉬는 날에서 하는 일들. 쉬는 날의 옛 코드를 지울 때 함께 지운다.

    python -X utf8 tools/qa/same_actions.py dayoff --data shipment …      부르는 법은 same_actions.py 맨 위

신청은 시공팀 휴대폰에서, 처리는 관리자의 일정판(PC · 휴대폰)과 출고 설정에서 한다.
RUNS 는 서버 하나를 이어서 쓴다. 기다리는 신청을 하나씩 나눠 쓰므로 단추는 신청 번호로 고른다.
"""
from __future__ import annotations

from tools.qa.behave.ship_board_wait import all_settled
from tools.qa.behave.tab import Look, Run, Tab
from tools.qa.page_text import Screen

BOARD, SETTINGS = "/erp/shipment", "/erp/shipment-settings?tab=workers"
WORK = "/erp/construction/dashboard"
MENU, OPENER = ".erp-mobile-shell-header__menu", "[data-foms-dayoff-open]"
WINDOWS = ("[data-fdo-pop]", "[data-fdo-layer]", "[data-fdo-admin-settings]", "[data-fdo-admin-bar]")
#: 새 화면은 줄 안에 쓴 모양을 클래스로 옮긴다. 그래서 표시는 빼고 눈에 보이는 모양으로 견준다.
LOOK = Look(
    page=BOARD,
    screen=Screen(whole=(*WINDOWS, OPENER), texts=("main",), history=True, styled=True,
                  unseen=("class", "style", "hidden")),
    # 시공 화면의 틀이 틈날 때 미리 받아 두는 일정판과 브라우저가 찾는 탭 그림은 때가 그때그때 다르고 쉬는 날의 요청도 아니다.
    quiet=(f"{BOARD}?date=", "/favicon.ico"),
)
MINE, DESK = "**/api/construction/dayoff", "**/api/shipment/dayoff"
REFUSED = '{"success":false,"error":"거절 <b>글</b>"}'
GO, MEMO, REASON, SEND = "[data-fdo-go]", "[data-fdo-memo]", "[data-fdo-reason]", "[data-fdo-send-reject]"
#: 시공도 신청도 없는 날. 비교 시각에서 이레가 지난 뒤라 고를 수 있다.
FREE_DAY = "2026-12-27"


def day(date: str) -> str:
    return f'[data-fdo-d="{date}"]'


def refused_and_cut(tab: Tab, api: str, act) -> None:
    """한 번은 거절하고 한 번은 끊은 뒤 서버의 답으로 되돌린다."""
    for status, body in ((409, REFUSED), (0, "")):
        tab.answer(api, status, body)
        act()
        tab.real_answer(api)


def ask_window(tab: Tab) -> None:
    """신청 창: 주소로 열기 · 닫는 길 셋 · 달 넘기기 · 고를 수 없는 날 · 고르지 않고 보내기."""
    tab.go(f"{WORK}?dayoff=1")
    tab.key("Escape")
    tab.click(MENU)
    tab.click(f"#erp-mobile-menu-drawer {OPENER}", name="차림표에서 엶", ms=1500)
    # 머리줄(48px)과 창 사이의 어두운 자리다. 머리줄을 누르면 창이 닫히지 않는다.
    tab.page.mouse.click(190, 74)
    tab.snap("바깥 누름")
    # 시공 첫 화면은 두 번째로 열 때부터 나온다. 창 너비를 첫 번째에 쿠키로 적어 두기 때문이다.
    tab.go(WORK)
    tab.click(".fld-listlink--dayoff", name="첫 화면에서 엶", ms=1200)
    tab.click(GO, name="고르지 않고 보냄")
    tab.click(day("2026-12-18"), name="이레 안의 날")
    for step in ("1", "1", "-1", "-1"):
        tab.click(f'[data-fdo-mon="{step}"]')
    tab.click("[data-fdo-mine]", ms=1200)
    tab.click("[data-fdo-new]", ms=1200)
    tab.click("[data-fdo-mine]", ms=1200)
    tab.click("[data-fdo-back]")


def ask(tab: Tab) -> None:
    """쉬는 날 신청: 고르기 · 빼기 · 한 달 네 번 알림 · 거절 · 끊김 · 보내기 · 취소."""
    tab.go(f"{WORK}?dayoff=1")
    for date in (FREE_DAY, FREE_DAY, FREE_DAY, "2026-12-31"):
        tab.click(day(date))
    tab.page.locator(MEMO).fill(" 집안일 <b>있음</b> ")
    refused_and_cut(tab, MINE, lambda: tab.click(GO, name="안 되는 신청", ms=1200))
    tab.click(GO, ms=1800)
    tab.click("[data-fdo-mine]", ms=1200)
    tab.click("[data-fdo-cancel]", ms=1800)
    # 다시 보낸 신청은 뒤에서 관리자가 처리한다.
    tab.click("[data-fdo-new]", ms=1200)
    tab.click(day(FREE_DAY), name="다시 고름")
    tab.click(GO, name="다시 보냄", ms=1800)
    tab.reload("신청이 남았는지")


def ask_busy_day(tab: Tab) -> None:
    """이미 시공이 잡힌 날을 신청한다. 그날의 기다리는 신청을 먼저 취소해야 고를 수 있다."""
    tab.go(f"{WORK}?dayoff=1")
    tab.click("[data-fdo-mine]", ms=1200)
    tab.click('[data-fdo-cancel="2"]', ms=1800)
    tab.click("[data-fdo-new]", ms=1200)
    tab.click(day("2026-12-28"), name="시공 잡힌 날")
    tab.click(GO, ms=1800)
    tab.click("[data-fdo-mine]", ms=1200)


def unread(tab: Tab) -> None:
    """신청 목록을 읽지 못했을 때."""
    tab.answer(MINE, 500, REFUSED)
    tab.go(f"{WORK}?dayoff=1")
    tab.click("[data-fdo-mine]", ms=1200)
    tab.real_answer(MINE)
    tab.go(f"{WORK}?dayoff=1", "읽을 수 있게 된 뒤 다시 엶")
    tab.click("[data-fdo-mine]", name="읽을 수 있게 된 뒤 내 신청", ms=1200)


def refuse(tab: Tab, number: int) -> None:
    """돌려보내기: 닫기 · 까닭 없이 보내기 · 까닭 고르기 · 거절당함 · 보내기."""
    tab.click(f'[data-fdo-reject="{number}"]')
    tab.page.mouse.click(190, 20)
    tab.snap("거절 창 바깥 누름")
    tab.click(f'[data-fdo-reject="{number}"]')
    tab.key("Escape")
    tab.click(f'[data-fdo-reject="{number}"]')
    tab.click(SEND, name="까닭 없이 보냄")
    tab.click("[data-fdo-chip]", 1)
    refused_and_cut(tab, f"{DESK}/*/reject", lambda: tab.click(SEND, name="안 되는 거절", ms=1200))
    tab.page.locator(REASON).fill("그날은 <b>일손</b>이 모자랍니다")
    tab.click(SEND, ms=1800)


def desk_pc(tab: Tab) -> None:
    """일정판 머리의 처리 창: 여닫기 · 승인 · 거절."""
    opener, yes = "[data-fdo-admin-open]", '[data-fdo-approve="1"]'
    tab.go(BOARD)
    tab.click(opener)
    tab.click("[data-fdo-pop-close]")
    tab.click(opener)
    tab.key("Escape")
    tab.click(opener)
    tab.page.mouse.click(300, 700)
    tab.snap("바깥 누름")
    if not tab.visible(yes).count():
        tab.click(opener)
    refused_and_cut(tab, f"{DESK}/*/approve", lambda: tab.click(yes, name="안 되는 승인", ms=1200))
    tab.click(yes, ms=1800)
    refuse(tab, 3)
    tab.reload("처리한 것이 남았는지")


def desk_phone(tab: Tab) -> None:
    """휴대폰의 처리 화면: 지난 신청 펼치기 · 거절."""
    tab.go(BOARD)
    tab.click("[data-fdo-admin-bar]")
    tab.click("[data-fdo-admin-back]")
    tab.click("[data-fdo-admin-bar]")
    tab.click("[data-fdo-past]", ms=1200)
    tab.click("[data-fdo-past]", name="지난 신청 접음", ms=1200)
    tab.click("[data-fdo-reject]")
    tab.click("[data-fdo-chip]")
    tab.click(SEND, ms=1800)


def desk_settings(tab: Tab) -> None:
    """출고 설정의 시공자 탭: 지난 신청 · 승인. 승인하면 화면을 새로 읽는다."""
    tab.go(SETTINGS)
    tab.click("[data-fdo-past]", ms=1200)
    tab.click("[data-fdo-admin-settings] [data-fdo-approve]", ms=3500)


RUNS = all_settled([
    # 읽기만 하는 묶음을 먼저 둔다.
    Run("installer", "phone", ask_window),
    Run("installer", "phone", unread),
    # 여기부터 저장한다.
    Run("installer", "phone", ask),
    Run("as_installer", "phone", ask_busy_day),
    Run("admin", "pc", desk_pc),
    Run("shipper", "phone", desk_phone),
    Run("admin", "pc", desk_settings),
])
