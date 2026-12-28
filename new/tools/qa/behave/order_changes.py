"""주문의 바뀐 내역에서 하는 일들. 바뀐 내역의 옛 코드를 지울 때 함께 지운다.

    python -X utf8 tools/qa/same_actions.py order_changes --data orders …      부르는 법은 same_actions.py 맨 위
"""
from __future__ import annotations

from tools.qa.behave.tab import Look, Run, Tab
from tools.qa.page_text import Screen

ROOT = ("[data-role='container']", "#change-reason-stats")
#: 주문서가 처음 열릴 때 한꺼번에 부르는 것들은 앞뒤가 돌 때마다 바뀐다. 주문 고치기 견주기에서 본다.
PAGE_LOADS = ("/structured", "/attachments", "/api/wdcalculator/")
LOOK = Look(page="/edit/31", quiet=("notif", "/api/notices", "favicon", "pending-", "/api/erp-actions/badge", *PAGE_LOADS), rest=900, screen=Screen(
    whole=ROOT, texts=(*ROOT, ".toast.show", ".alert"), history=True, styled=True, unseen=("class", "style", "hidden")))
HISTORY_TAB, RESTORE = "#change-history-tab", ".foms-change-set button"
LIST_URL, STATS_URL, RESTORE_URL = "**/api/orders/*/field-changes*", "**/change-reason-stats*", "**/restore*"


def reading(tab: Tab) -> None:
    """바뀐 내역 탭을 연다. 기록이 없는 주문과 서버가 못 준 때도 본다."""
    for path in ("/edit/31", "/edit/1"):
        tab.go(path)
        tab.click(HISTORY_TAB, name=f"바뀐 내역 {path}", ms=2000)
    for status, body in ((500, '{"success": false, "error": "읽지 못함"}'), (0, "")):
        tab.answer(LIST_URL, status, body)
        tab.go("/edit/31")
        tab.click(HISTORY_TAB, name=f"답이 {status or '끊김'} 일 때", ms=2000)
        tab.real_answer(LIST_URL)


def restoring(tab: Tab) -> None:
    """되돌리기: 까닭을 비우고, 그만두고, 막히고, 되돌린다."""
    tab.go("/edit/31")
    tab.click(HISTORY_TAB, name="바뀐 내역", ms=2000)
    tab.click(RESTORE, name="되돌리기 펼치기")
    tab.click('[data-role="restore-form"] .btn-primary', name="까닭 없이")
    tab.click('[data-role="restore-form"] .btn-outline-secondary', name="그만두기")
    tab.click(RESTORE, name="다시 펼치기")
    tab.visible('[data-role="restore-form"] input').first.fill("잘못 고침")
    tab.answer(RESTORE_URL, 409, '{"success": false, "error": "그사이 바뀜"}')
    tab.click('[data-role="restore-form"] .btn-primary', name="막힐 때 되돌리기", ms=2000)
    tab.real_answer(RESTORE_URL)
    tab.click('[data-role="restore-form"] .btn-primary', name="되돌리기", ms=2500)


def counting(tab: Tab) -> None:
    """바꾼 까닭 모음 화면: 기간 바꾸기와 못 읽은 때."""
    tab.go("/admin/change-reasons")
    tab.pick('[data-role="days"]', 0, "첫 기간", 1500)
    tab.pick('[data-role="days"]', 2, "셋째 기간", 1500)
    tab.answer(STATS_URL, 500, '{"success": false, "error": "세지 못함"}')
    tab.pick('[data-role="days"]', 1, "못 읽을 때", 1500)
    tab.real_answer(STATS_URL)


RUNS = [Run("admin", "pc", reading), Run("admin", "pc", restoring), Run("admin", "pc", counting), Run("sales", "pc", reading), Run("admin", "phone", reading)]
