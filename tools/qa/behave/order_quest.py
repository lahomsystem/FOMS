"""대시보드와 주문 상세의 할 일 단추. 할 일의 옛 코드를 지울 때 함께 지운다.

    python -X utf8 tools/qa/same_actions.py order_quest --data orders …      부르는 법은 same_actions.py 맨 위
"""
from __future__ import annotations

from tools.qa.behave.tab import Look, Run, Tab
from tools.qa.page_text import Screen

LIST = "/erp/dashboard?view=queue"
ROOT, REASON = ".erp-pro", "[data-foms-reason-sheet]"
LOOK = Look(page=LIST, quiet=("notif", "/api/notices", "favicon", "pending-", "/api/erp-actions/badge"), rest=900, screen=Screen(
    whole=(REASON,), texts=(ROOT, REASON, ".toast.show", ".toast"), history=True, styled=True, unseen=("class", "style", "hidden")))
CARD = "button.erp-queue-card__quest-approve, button.erp-queue-card__quest-retransition"
APPROVE_URL = "**/api/orders/*/quest/approve"


def refused(tab: Tab) -> None:
    """서버가 막은 때와 끊긴 때."""
    tab.go(LIST)
    for status, body in ((409, '{"success": false, "message": "아직 할 일이 남음", "code": "BLOCKED"}'), (500, '{"success": false}'), (0, "")):
        tab.answer(APPROVE_URL, status, body)
        tab.click(CARD, name=f"답이 {status or '끊김'} 일 때", ms=2500)
        tab.real_answer(APPROVE_URL)


def approving(tab: Tab) -> None:
    """카드에서 승인하고 제자리로 돌아온다."""
    tab.go(LIST)
    tab.click(CARD, name="승인", ms=4500)
    tab.click(CARD, nth=1, name="다음 카드 승인", ms=4500)


RUNS = [Run("admin", "phone", refused), Run("admin", "phone", approving), Run("sales", "phone", approving), Run("cs_manager", "phone", approving)]
