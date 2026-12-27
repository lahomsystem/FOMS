"""알림 창 · 급한 알림 · 관리자 알림 보내기에서 하는 일들. 알림의 옛 코드를 지울 때 함께 지운다.

    python -X utf8 tools/qa/same_actions.py alerts --data alerts …      부르는 법은 same_actions.py 맨 위
"""
from __future__ import annotations

import json

from tools.qa.behave.notice_tab import URGENT, arrive, close_urgent, still
from tools.qa.behave.tab import Look, Run, Tab
from tools.qa.page_text import Screen

PAGE = "/erp/dashboard"
LOOK = Look(page=PAGE, screen=Screen(
    whole=("#erp-mobile-notification-sheet", "#fomsUrgentCallModal", "#foms-urgent-alert", "#notification-panel", ".container.mt-4"),
    texts=("body",), unseen=("class", "style"), styled=True, history=True), quiet=("favicon",))
BELL = "[data-foms-notif-open]:visible"
SHEET = "#erp-mobile-notification-sheet"
CALL = "[data-foms-urgent-open]:visible"
PEOPLE = "[data-foms-urgent-target]"
SEND = "[data-foms-urgent-send]"
ANSWER = json.dumps({"success": False, "error": "지금은 처리하지 못했습니다"}, ensure_ascii=False)


def _open(tab: Tab, path: str = PAGE) -> None:
    still(tab)
    arrive(tab, path)
    close_urgent(tab)
    tab.click(BELL, name="종 열기", ms=1500)


def bell(tab: Tab) -> None:
    """읽음과 지우기를 한 줄씩 하고, 닫았다가 다시 열어 남은 것을 본다."""
    _open(tab)
    tab.click("[data-foms-notif-read-item]:visible", name="한 줄 읽음", ms=1200)
    tab.click("[data-foms-notif-archive-item]:visible", name="한 줄 지움", ms=1200)
    tab.click(f"{SHEET} .btn-close", name="닫기", ms=900)
    tab.click(BELL, name="다시 열기", ms=1500)


def bell_all(tab: Tab) -> None:
    """모두 읽음과 모두 지우기를 차례로 누르고 새로 연다."""
    _open(tab)
    tab.click("[data-foms-notif-read-all]", name="모두 읽음", ms=1500)
    tab.click("[data-foms-notif-archive-all]", name="모두 지우기", ms=1500)
    arrive(tab)
    tab.click(BELL, name="다시 열기", ms=1500)


def bell_row(tab: Tab) -> None:
    """줄을 눌러 그 주문으로 갔다가 돌아온다."""
    _open(tab)
    tab.click("[data-foms-notif-item]:visible", 0, name="첫 줄 열기", ms=3500)
    tab.back(ms=2500)


def bell_refused(tab: Tab) -> None:
    """서버가 거절하면 줄이 그대로 남아야 한다. 목록을 못 받은 때의 글도 본다."""
    _open(tab)
    for path in ("**/erp/api/notifications/*/read", "**/erp/api/notifications/*/archive", "**/erp/api/notifications/read-all"):
        tab.answer(path, 500, ANSWER)
    tab.click("[data-foms-notif-read-item]:visible", name="읽음이 거절됨", ms=1200)
    tab.click("[data-foms-notif-archive-item]:visible", name="지우기가 거절됨", ms=1200)
    tab.click("[data-foms-notif-read-all]", name="모두 읽음이 거절됨", ms=1200)
    tab.click(f"{SHEET} .btn-close", name="닫기", ms=900)
    tab.answer("**/erp/api/notifications*", 500, ANSWER)
    tab.click(BELL, name="목록을 못 받음", ms=1500)


def bell_focus(tab: Tab) -> None:
    """알림에서 들어온 주소는 종 목록을 펼치고 그 줄을 보인다."""
    still(tab)
    arrive(tab, PAGE)
    close_urgent(tab)
    arrive(tab, f"{PAGE}?open_notif=14", name="있는 알림")
    tab.click(f"{SHEET} .btn-close", name="닫기", ms=900)
    arrive(tab, f"{PAGE}?open_notif=99999", name="없는 알림")


def push_steps(tab: Tab) -> None:
    """이 기기에서 알림을 켜는 단추. 견주기 브라우저는 알림을 허락하지 않으니 거절된 때의 안내를 본다."""
    _open(tab)
    tab.click_each("[data-foms-push-cta] button:visible", 3, ms=1500)


def urgent_shown(tab: Tab) -> None:
    """들어오자마자 뜨는 급한 알림. Esc 로는 닫히지 않고, 확인을 눌러야 닫힌다."""
    still(tab)
    arrive(tab, PAGE)
    tab.key("Escape", name="Esc", ms=600)
    tab.key("Tab", name="Tab", ms=300)
    tab.answer("**/erp/api/notifications/*/ack", 500, ANSWER)
    tab.click(URGENT, 0, name="확인이 거절됨", ms=1200)
    tab.real_answer("**/erp/api/notifications/*/ack")
    close_urgent(tab)
    arrive(tab)


def urgent_call(tab: Tab) -> None:
    """주문을 붙이고 두 사람을 골라 보낸다. 고른 사람을 빼 보기도 한다."""
    still(tab)
    arrive(tab, PAGE)
    close_urgent(tab)
    tab.click(CALL, name="급한 호출 열기", ms=1500)
    tab.click_each("[data-foms-urgent-team]", 4, ms=300)
    tab.click("[data-foms-urgent-team]", 0, name="첫 팀")
    tab.click(PEOPLE, 0, name="한 사람")
    tab.click(PEOPLE, 1, name="또 한 사람")
    tab.click("[data-foms-urgent-remove]", 0, name="고른 사람 빼기")
    tab.click("[data-foms-urgent-order-add]", name="주문 붙이기")
    tab.page.locator("[data-foms-urgent-order-q]").fill("홍길동")
    tab.snap("주문 찾기", 1500)
    tab.page.locator("[data-foms-urgent-order-q]").fill("없는 글자열")
    tab.snap("찾는 주문이 없음", 1500)
    tab.page.locator("[data-foms-urgent-order-q]").fill("010")
    tab.snap("전화로 찾기", 1500)
    tab.click("[data-foms-urgent-order-hit]", 0, name="주문 고르기")
    tab.page.locator("[data-foms-urgent-message]").fill("지금 확인해 주세요")
    tab.click(SEND, name="보내기", ms=2500)


def urgent_call_refused(tab: Tab) -> None:
    """보내기가 거절되면 창이 남고 까닭이 보인다. 닫았다 열면 처음으로 돌아간다."""
    still(tab)
    arrive(tab, PAGE)
    close_urgent(tab)
    tab.click(CALL, name="급한 호출 열기", ms=1500)
    tab.click(PEOPLE, 0, name="한 사람")
    tab.page.locator("[data-foms-urgent-message]").fill("시험")
    tab.answer("**/urgent-call*", 429, ANSWER)
    tab.click(SEND, name="거절됨", ms=1500)
    tab.click("[data-foms-urgent-sound-test]", name="소리 시험", ms=1500)
    tab.click("#fomsUrgentCallModal .btn-close", name="닫기", ms=900)
    tab.click(CALL, name="다시 열기", ms=1500)


def send_notice(tab: Tab) -> None:
    """관리자가 알림을 보낸다. 받는 사람 칸을 바꿔 가며 세 번 보낸다."""
    still(tab)
    arrive(tab, "/admin/notifications")
    close_urgent(tab)
    tab.click("#send-btn", name="빈 채로 보내기")
    tab.page.locator("#noti-title").fill("시험 알림")
    tab.page.locator("#noti-message").fill("첫 줄\n둘째 줄")
    tab.click("#send-btn", name="모두에게", ms=2000)
    tab.click("#tt-team", name="팀으로")
    tab.page.locator("#noti-title").fill("팀 알림")
    tab.pick("#noti-team", 1)
    tab.click("#noti-urgent", name="급한 알림")
    tab.click("#send-btn", name="팀에 보내기", ms=2000)
    tab.click("#tt-user", name="사람으로", ms=1200)
    tab.page.locator("#noti-title").fill("한 사람 알림")
    tab.click("#send-btn", name="고르지 않고 보내기", ms=1500)
    tab.pick("#noti-users", 0)
    tab.click("#send-btn", name="한 사람에게", ms=2000)


LOOKS = (bell_focus, bell_refused, bell_row, push_steps)
SAVES = (bell, bell_all)
#: 가로로 든 태블릿 화면에는 급한 호출 단추가 없다.
CALLS = (urgent_call, urgent_call_refused)
#: 자료는 묶음마다 되돌아가지 않는다. 그래서 크기마다 다른 사람이 하고, 급한 알림 창은 아직 아무도 확인하지 않은 맨 처음에 본다.
WHO = {"pc": "sales", "tablet": "sales_tablet", "phone": "sales_phone"}
RUNS = [
    *(Run(who, size, act) for size, who in WHO.items() for act in (urgent_shown, *LOOKS, *SAVES)),
    *(Run(WHO[size], size, act) for size in ("pc", "phone") for act in CALLS),
    *(Run("admin", size, send_notice) for size in ("pc", "phone")),
]
