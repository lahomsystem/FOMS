"""주문 고치기 화면의 네이버 창과 실측 화면의 발송 띠에서 누르고 저장하는 일들.

    python -X utf8 tools/qa/same_actions.py naver_dock --data naver_ingest …      부르는 법은 same_actions.py 맨 위
"""
from __future__ import annotations

from tools.qa.behave.naver_moves import say_no, send
from tools.qa.behave.tab import Look, Run, Tab
from tools.qa.page_text import Screen

DOCK = "#erpNaverDockPane, #erpNaverDockDrawer"
STRIP = ".erp-naver-dispatch"
#: 칩이 글을 넣어 주는 주문 칸.
ITEMS = ".erp-item-row"
FAB = "#erpNaverDockFab"
CHECK = "[data-naver-dock-check]"
DONE = "[data-naver-dock-done]"
MEASURE = "/erp/measurement"
LOOK = Look(page="/edit/5", screen=Screen(whole=(DOCK, STRIP), texts=(DOCK, STRIP, ITEMS), history=True, storage="naver"),
            quiet=("/api/notices", "notif"), headers=True, rest=700)


def open_dock(tab: Tab, order: int) -> None:
    """그 주문을 열고, 창이 접혀 있는 화면이면 편다."""
    tab.go(f"/edit/{order}", f"주문 {order}")
    if tab.visible(FAB).count():
        tab.click(FAB)


def chips(tab: Tab) -> None:
    """칩을 하나씩 눌러 칸에 넣고, 이미 글이 있는 칸은 물음에 답한다."""
    open_dock(tab, 5)
    for target in ("color", "spec_width", "product_name"):
        tab.click(f"[data-naver-dock-target={target}]")
    tab.click("[data-naver-dock-target=color]", name="같은 칩을 다시 누름")
    tab.snap("단추 글이 돌아옴", 1800)


def fill_all(tab: Tab) -> None:
    """한꺼번에 넣는다. 물음을 취소하면 그 칸은 그대로 둔다. 본품이 둘인 주문은 단추가 막혀 있다."""
    open_dock(tab, 5)
    tab.click("[data-naver-dock-fill-all]")
    tab.snap("단추 글이 돌아옴", 2400)
    say_no(tab)
    tab.click("[data-naver-dock-fill-all]", name="물음에 아니오")
    tab.click("[data-naver-dock-target=product_name]", name="칩 물음에 아니오")
    open_dock(tab, 12)


def finish(tab: Tab, order: int) -> None:
    """아직 켜지 않은 표시를 모두 켜고, 단추가 열리면 확인을 마친 뒤 다시 연다."""
    open_dock(tab, order)
    for nth in range(tab.visible(CHECK).count()):
        if not tab.visible(CHECK).nth(nth).is_checked():
            tab.click(CHECK, nth)
    if tab.visible(DONE).count() and tab.visible(DONE).first.is_enabled():
        tab.click(DONE, ms=1200)
    open_dock(tab, order)


def marks(tab: Tab) -> None:
    """옮겨 적었다는 표시를 켜고 끄고, 모두 켠 뒤 확인을 마친다."""
    open_dock(tab, 5)
    tab.click(CHECK)
    tab.click(CHECK, name="다시 끔")
    for order in (5, 15):
        finish(tab, order)


def phone_marks(tab: Tab) -> None:
    """휴대폰: 창을 펴서 모두 켜고 확인을 마친다."""
    for order in (6, 12):
        finish(tab, order)


def assign(tab: Tab) -> None:
    """추가 상품을 어느 본품에 넣을지 고른다."""
    open_dock(tab, 15)
    for nth in (1, 2, 0):
        tab.pick("[data-naver-dock-assign]", nth)
    open_dock(tab, 15)


def not_saved(tab: Tab) -> None:
    """저장하지 못하면 표시와 고른 것이 처음으로 돌아간다."""
    refused = '{"success": false, "data": null, "error": "안 됨"}'
    for status, body in ((500, refused), (0, "")):
        open_dock(tab, 15)
        tab.answer("**/dock-state", status, body)
        tab.click(CHECK, name=f"표시 {status}")
        tab.pick("[data-naver-dock-assign]", 1, name=f"본품 {status}")
        tab.real_answer("**/dock-state")


def drawer(tab: Tab) -> None:
    """창을 열고 단추와 글쇠로 닫고, 줄의 빈 곳을 눌러 표시한다."""
    open_dock(tab, 5)
    tab.click("[data-naver-dock-close]")
    tab.click(FAB, name="다시 엶")
    tab.key("Escape")
    tab.click(FAB, name="또 엶")
    row = tab.visible("[data-naver-dock-row]").first
    row.click(position={"x": 3, "y": 3})
    tab.snap("줄의 빈 곳을 누름")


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
    *(Run("admin", "pc", act) for act in (chips, fill_all, not_saved, assign, marks, strip_fails, strip)),
    *(Run("admin", "tablet", act) for act in (drawer, chips)),
    *(Run("cs_manager", "pc", act) for act in (marks, strip)),
    Run("accounting", "pc", marks),
    *(Run("admin", "phone", act) for act in (drawer, fill_all, phone_marks, strip)),
]
