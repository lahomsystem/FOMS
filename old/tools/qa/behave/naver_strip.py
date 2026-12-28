"""실측 화면의 발송 띠에서 누르고 보내는 일들. 네이버로 갈 일은 준비물의 대기열이 받아 적기만 한다.

    python -X utf8 tools/qa/same_actions.py naver_strip --data naver_ingest …      부르는 법은 same_actions.py 맨 위
"""
from __future__ import annotations

from tools.qa.behave.naver_moves import say_no, send
from tools.qa.behave.tab import Look, Run, Tab
from tools.qa.page_text import Screen

STRIP = ".erp-naver-dispatch"
MEASURE = "/erp/measurement"
LOOK = Look(page=MEASURE, screen=Screen(whole=(STRIP,), texts=(STRIP,), unseen=("class", "style", "hidden"), styled=True, history=True, storage="naver"),
            quiet=("/api/notices", "notif"), headers=True, rest=700)


def strip(tab: Tab) -> None:
    """실측 화면의 띠를 펴서 물음에 아니오라고 한 뒤, 오늘 것을 모두 발송하고 실패한 집을 다시 보낸다."""
    tab.go(MEASURE)
    tab.click(f"{STRIP} > summary")
    say_no(tab)
    tab.click("[data-naver-bulk-dispatch-run]", name="물음에 아니오")
    tab.new_page(MEASURE)
    tab.snap("새 탭")
    tab.click(f"{STRIP} > summary")
    if tab.visible("[data-naver-dispatch-retry]").count():
        send(tab, "[data-naver-dispatch-retry]")
    send(tab, "[data-naver-bulk-dispatch-run]")


def strip_fails(tab: Tab) -> None:
    """발송을 보내지 못했을 때."""
    refused = '{"success": false, "data": null, "error": "지금은 <b>보낼</b> 수 없습니다."}'
    for status, body in ((409, refused), (500, "안 됨"), (0, "")):
        tab.go(MEASURE, f"실측 {status}")
        tab.click(f"{STRIP} > summary")
        tab.answer("**/admin/naver-ingest/**", status, body)
        send(tab, "[data-naver-bulk-dispatch-run]", f"보내지 못함 {status}")
        tab.real_answer("**/admin/naver-ingest/**")


RUNS = [
    *(Run("admin", "pc", act) for act in (strip_fails, strip)),
    Run("cs_manager", "pc", strip),
    Run("admin", "phone", strip),
]
