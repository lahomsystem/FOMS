"""주문 단계를 바꾸는 창에서 하는 일들. 단계 바꾸기의 옛 코드를 지울 때 함께 지운다.

    python -X utf8 tools/qa/same_actions.py order_stage --data orders …      부르는 법은 same_actions.py 맨 위
"""
from __future__ import annotations

from tools.qa.behave.tab import Look, Run, Tab
from tools.qa.page_text import Screen

WINDOW, STAGE = "#erpStageOverrideModal", "#erp-workflow-stage"
LOOK = Look(page="/edit/8", quiet=("notif", "/api/notices", "favicon", "pending-", "/api/erp-actions/badge"), rest=900, screen=Screen(
    whole=(WINDOW,), texts=(WINDOW, ".toast.show", ".alert"), history=True, styled=True, unseen=("class", "style", "hidden")))
OPEN, SEND, REASON = "[data-erp-stage-override-open]", "#erp-stage-override-submit", "#erp-stage-override-reason"
SURE, TO = "#erp-stage-override-confirm", "#erp-stage-override-to"
FOLD = "#erp-mobile-collapse-order-toggle"
OVERRIDE_URL = "**/workflow/stage-override"


def open_sheet(tab: Tab) -> None:
    """주문 8 을 연다. 휴대폰은 단추가 접힌 칸 안에 있어 먼저 편다."""
    tab.go("/edit/8")
    fold = tab.page.locator(FOLD)
    if fold.count() and fold.is_visible() and not tab.page.locator(OPEN).first.is_visible():
        tab.click(FOLD, name="접힌 칸 펴기", ms=1500)


def choosing(tab: Tab) -> None:
    """갈 단계를 하나씩 골라 안내 글을 보고, 덜 채운 채 보낸다."""
    open_sheet(tab)
    tab.click(OPEN, name="강제로 바꾸기", ms=1800)
    for turn in range(1, 10):
        tab.pick(TO, turn, f"{turn}째 단계", 500)
    tab.click(SEND, name="까닭 없이 보내기")
    tab.visible(REASON).first.fill("단계를 잘못 눌렀어요")
    tab.click(SEND, name="확인 표시 없이 보내기")
    tab.key("Escape", "닫기", 1200)
    tab.click(OPEN, name="다시 열기", ms=1800)


def moving(tab: Tab) -> None:
    """막힌 답, 끊긴 답, 제대로 바꾸기."""
    open_sheet(tab)
    tab.click(OPEN, name="강제로 바꾸기", ms=1800)
    tab.pick(TO, 2, "단계 고르기", 500)
    tab.visible(REASON).first.fill("단계를 잘못 눌렀어요")
    tab.click(SURE, name="확인 표시")
    for status, body in ((409, '{"success": false, "error": "그사이 바뀜"}'), (0, "")):
        tab.answer(OVERRIDE_URL, status, body)
        tab.click(SEND, name=f"답이 {status or '끊김'} 일 때", ms=2000)
        tab.real_answer(OVERRIDE_URL)
    tab.click(SEND, name="바꾸기", ms=5000)


def straight(tab: Tab) -> None:
    """단계 칸에서 바로 고르고 그만두면 칸이 되돌아온다."""
    open_sheet(tab)
    for turn in (2, 4, 1):
        tab.pick(STAGE, turn, f"{turn}째로 바로 고름", 2000)
        tab.key("Escape", "그만두기", 1500)


RUNS = [
    *(Run("admin", "pc", do) for do in (choosing, moving, straight)),
    Run("admin", "phone", moving), Run("sales", "pc", straight)]
