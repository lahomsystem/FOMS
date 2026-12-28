"""AS 화면: 셸로 화면을 옮겨 다닐 때, 저장이 실패할 때, 읽기만 하는 사람. 묶음은 `as_board.py` 가 부른다."""
from __future__ import annotations

from tools.qa.behave.as_board_steps import CHART, LIST, SUBMIT, TEXT, only, opened, set_value, write
from tools.qa.behave.tab import Tab

#: (이름, 상태, 본문). 상태 0 은 연결이 끊긴 것이다.
REFUSALS = (("거절", 200, '{"success":false,"message":"시험 거절 <b>","error":"시험 거절 <b>"}'),
            ("오류", 500, '{"success":false}'), ("글 아님", 200, "<p>"), ("끊김", 0, ""))
VISIT = '.erp-as-dashboard .editable-date-as[data-field="as_visit_date"]'
OTHER = "a[href^='/erp/shipment'], a[href^='/erp/completion'], a[href^='/erp/dashboard']"
BACK = "a[href='/erp/as'], a[href^='/erp/as?']"


def pc_refused(tab: Tab) -> None:
    """저장할 때마다 서버가 거절하거나 끊긴다."""
    for name, status, body in REFUSALS:
        only(tab, "홍길동방문")
        tab.answer("**/api/**", status, body)
        set_value(tab, VISIT, "2026-12-24", f"{name}: 날짜", 1500)
        tab.click(".as-blueprint-checkbox", name=f"{name}: 도면 표시", ms=1200)
        tab.click(".as-photos-btn", name=f"{name}: 사진 창", ms=1500)
        tab.real_answer("**/api/**")


def pc_record_refused(tab: Tab) -> None:
    """기록 창이 안 오거나, 기록을 더할 때 거절한다."""
    for name, status, body in REFUSALS:
        only(tab, "홍길동방문")
        tab.answer("**/erp/as/timeline/**", status, body)
        tab.click(".as-tl-cell__expand", name=f"{name}: 기록 펼침", ms=1500)
        tab.real_answer("**/erp/as/timeline/**")
        opened(tab, "홍길동방문", 1)
        write(tab, TEXT, "안 들어갈 글")
        tab.answer("**/api/**", status, body)
        tab.click(SUBMIT, name=f"{name}: 기록 더함", ms=1500)
        tab.real_answer("**/api/**")


def pc_shell(tab: Tab) -> None:
    """셸로 다른 화면에 갔다가 돌아와 같은 것을 다시 누른다."""
    only(tab, "이영희협력")
    tab.click(".erp-as-avail-chip")
    tab.click(OTHER, name="창을 연 채 다른 화면으로", ms=2500)
    tab.key("Escape")
    tab.click(BACK, name="AS 로 돌아옴", ms=3000)
    tab.back(ms=2500)
    tab.forward(ms=2500)
    tab.click(".as-tl-cell__expand", ms=1500)
    write(tab, TEXT, "돌아와서 적음")
    tab.click(SUBMIT, name="돌아와서 더함", ms=1500)
    tab.click(f"{CHART} .as-timeline__more")


def pc_readonly(tab: Tab) -> None:
    """읽기만 하는 사람이 기록 창을 편다."""
    opened(tab, "홍길동기록", 19)
    tab.click(".as-photos-btn", ms=1500)


ACTS = (pc_refused, pc_record_refused, pc_shell)
__all__ = ["ACTS", "LIST", "pc_readonly"]
