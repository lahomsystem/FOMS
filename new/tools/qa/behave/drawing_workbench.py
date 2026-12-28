"""도면 작업실에서 하는 일들. 판 · 목록 · 요청 서랍 · 태블릿 갤러리 · 휴대폰 목록. 도면 작업실의 옛 코드를 지울 때 함께 지운다.

    python -X utf8 tools/qa/same_actions.py drawing_workbench --data drawing      부르는 법은 same_actions.py 맨 위
"""
from __future__ import annotations

from tools.qa.behave.drawing_late_answer import hold_answer, let_go
from tools.qa.behave.tab import Look, Run, Tab
from tools.qa.page_text import Screen

#: `?list=1` 만으로는 판이 뜬다. 거르거나 차례를 고른 주소라야 목록이 뜬다.
BENCH, LIST, OTHER = "/erp/drawing-workbench", "/erp/drawing-workbench?sort=-updated_at", "/erp/dashboard"
ROW, CARD, QUEUE = ".erp-workbench-row", ".foms-drawing-gallery-card[data-order-id]", ".mobile-order-card[data-href]"
SINGLE, BATCH = "#singleAssignModal", "#batchAssignModal"
VIEWER = "#global-image-viewer"


def _open(tab: Tab, path: str, name: str = "처음") -> None:
    """주소를 열고, 뒤늦게 받아 오는 서랍까지 다 뜬 뒤에 적는다."""
    tab.page.goto(tab.base + path, wait_until="load")
    tab.snap(name, 2600)


def _through_shell(tab: Tab, path: str, name: str) -> None:
    """새로 읽지 않고 셸의 메뉴로 옮겨 간다."""
    tab.click(f'a[href^="{path}"]', name=name, ms=3000)


# 날짜 판

def board_views(tab: Tab) -> None:
    """단계 · 내 일 · 날짜 기준을 켜고 끈다."""
    _open(tab, BENCH)
    tab.click_each("[data-st2]", 6)
    tab.click_each("[data-st2]", 6)
    tab.click("[data-b4-mine]")
    tab.click("[data-b3mine]")
    tab.click("[data-k=dl]")
    tab.reload()


def board_days_and_cards(tab: Tab) -> None:
    """날마다 눌러 카드를 고르고 오른쪽 칸을 본다."""
    _open(tab, BENCH)
    tab.click_each("[data-b4-strip] [data-day]", 12)
    for day, name in (("later", "그 뒤"), ("none", "날짜 없음")):
        tab.click(f"[data-b4-strip] [data-day={day}]", name=name)
        tab.click_each("[data-o4]", 8)
    if tab.page.locator("[data-b4-prodonly]").count():
        tab.click("[data-b4-prodonly]", name="생산 중만")


def board_search(tab: Tab) -> None:
    """이름으로 거르고, 끝난 주문을 찾고, 지운다."""
    _open(tab, BENCH)
    for word in ("AS", "CLAUDE-TEST", "없는이름", ""):
        tab.page.fill("[data-b4-q]", word)
        tab.snap(f"찾기 '{word}'", 1500)
    tab.key("Enter", on="[data-b4-q]")


def board_assign(tab: Tab) -> None:
    """판에서 담당을 정하는 창을 열어 저장한다."""
    _open(tab, BENCH)
    for nth in range(tab.page.locator("[data-b4-strip] [data-day]").count()):
        tab.press("[data-b4-strip] [data-day]", nth, ms=200)
        if tab.page.locator("[data-assign]").count():
            break
    tab.click("[data-assign]", name="담당 정하기", ms=1200)
    tab.click(f"{SINGLE} .list-group-item input", name="첫 사람 고르기")
    tab.click("#btn-save-single-assign", name="저장", ms=4000)


# 목록

def list_picks(tab: Tab) -> None:
    """줄을 고르고, 모두 고르고, 모두 푼다."""
    _open(tab, LIST)
    tab.click_each(".order-checkbox", 3)
    tab.click("#select-all")
    tab.click("#select-all", name="모두 고르기 한 번 더")
    tab.click(".order-checkbox", 1)
    tab.click("text=선택 해제")
    tab.click(ROW, 0, name="줄 누르기", ms=7000)
    tab.back("뒤로 가기", 2600)


def list_filters(tab: Tab) -> None:
    """거르는 칸을 켜고, 상태를 고르고, 찾고, 차례를 바꾼다."""
    _open(tab, LIST)
    for name in ("unread", "due_today", "include_confirmed"):
        tab.click(f".auto-submit-checkbox[name={name}]", name=f"{name} 켜기", ms=3000)
        _open(tab, LIST, "다시 목록")
    tab.pick("form.erp-pro-filter-form select[name=status]", 2)
    tab.page.fill("form.erp-pro-filter-form input[name=q]", "CLAUDE")
    tab.click("form.erp-pro-filter-form button[type=submit]", name="찾기", ms=3000)
    tab.click('thead a[href*="sort="]', 1, name="상태 차례", ms=3000)
    tab.back("뒤로 가기", 2600)


def list_mine(tab: Tab) -> None:
    """내 것만 켜면 목록이 아니라 날짜 판이 뜬다."""
    _open(tab, LIST)
    tab.click(".auto-submit-checkbox[name=mine]", name="내 것 켜기", ms=4000)
    tab.back("뒤로 가기", 2600)


def list_assign_one(tab: Tab) -> None:
    """주문 하나의 담당을 정하고, 닫았다가 다른 주문을 연다."""
    _open(tab, LIST)
    tab.click('button[title="담당자 변경"]', 0, name="첫 줄 담당 창", ms=1200)
    tab.click(f"{SINGLE} .btn-secondary", name="취소", ms=900)
    tab.click('button[title="담당자 변경"]', 2, name="셋째 줄 담당 창", ms=1200)
    tab.click(f"{SINGLE} .list-group-item input", 1, name="둘째 사람 고르기")
    tab.click("#btn-save-single-assign", name="저장", ms=4000)


def list_assign_many(tab: Tab) -> None:
    """고르지 않고 저장하고, 둘을 골라 한꺼번에 정한다."""
    _open(tab, LIST)
    tab.click(".order-checkbox", 0)
    tab.click(".order-checkbox", 3)
    tab.click("text=일괄", name="한꺼번에 정하는 창", ms=1200)
    tab.click("#btn-save-batch-assign", name="사람 없이 저장", ms=1500)
    tab.click(f"{BATCH} .list-group-item input", 0, name="첫 사람 고르기")
    tab.click("#btn-save-batch-assign", name="저장", ms=4000)


def list_leave_and_return(tab: Tab) -> None:
    """담당 창을 열어 본 뒤 다른 화면에 다녀와, 다른 주문의 담당을 정한다. 묶음이 다시 도는 자리다."""
    _open(tab, LIST)
    tab.click('button[title="담당자 변경"]', 0, name="첫 줄 담당 창", ms=1200)
    tab.click(f"{SINGLE} .btn-secondary", name="취소", ms=900)
    _through_shell(tab, OTHER, "현황판으로")
    tab.back("작업실로 돌아옴", 2000)
    tab.click('button[title="담당자 변경"]', 4, name="다섯째 줄 담당 창", ms=1200)
    tab.click(f"{SINGLE} .list-group-item input", 0, name="첫 사람 고르기")
    tab.click("#btn-save-single-assign", name="저장", ms=4000)


def list_leave_while_saving(tab: Tab) -> None:
    """담당을 저장하고 답이 오기 전에 현황판으로 옮긴다. 늦게 온 답이 옮겨 간 화면을 건드리는지 본다."""
    _open(tab, LIST)
    tab.click('button[title="담당자 변경"]', 2, name="셋째 줄 담당 창", ms=1200)
    tab.click(f"{SINGLE} .list-group-item input", 1, name="둘째 사람 고르기")
    hold_answer(tab, "/assign-draftsman")
    tab.click("#btn-save-single-assign", name="저장을 누르고 답을 기다림", ms=1200)
    tab.page.evaluate("path => document.querySelector(`a[href^='${path}']`).click()", OTHER)
    tab.snap("답이 오기 전에 현황판으로", 3000)
    let_go(tab, "답이 늦게 온 뒤")


def shell_to_order(tab: Tab) -> None:
    """현황판을 열고 셸로 작업실에 들어와 주문 하나로 간다. 작업실을 바로 열었을 때와 문서에 남는 CSS 가 다르다."""
    _open(tab, OTHER)
    _through_shell(tab, BENCH, "작업실로")
    tab.click("[data-b4-strip] [data-day=later]", name="그 뒤")
    for nth in range(tab.page.locator("[data-o4]").count()):
        tab.press("[data-o4]", nth, ms=200)
        if tab.page.locator("a.act[data-a]").count():
            break
    tab.click("a.act[data-a]", 0, name="주문으로", ms=7000)


def board_leave_and_return(tab: Tab) -> None:
    """판의 보기를 바꾼 채 다른 화면에 다녀와 이어서 누른다."""
    _open(tab, BENCH)
    tab.click("[data-k=dl]")
    tab.click("[data-st2]", 1)
    _through_shell(tab, OTHER, "현황판으로")
    _through_shell(tab, BENCH, "작업실로")
    tab.click("[data-st2]", 2)
    tab.click_each("[data-b4-strip] [data-day]", 4)


# 요청 서랍

def drawer(tab: Tab) -> None:
    """서랍을 열어 거르고, 확인하고, 요청을 눌러 옮겨 간다."""
    _open(tab, LIST)
    tab.click("[data-dwrd-tab]", ms=1200)
    tab.click_each("[data-dwrd-chips] button", 6, 300)
    tab.click("[data-dwrd-chips] button", 0, name="첫 칩으로")
    for option in ("unseen", "open", "mine"):
        tab.click(f".dwrd-sw:has([data-dwrd-opt={option}])", name=f"{option} 켜기", ms=300)
        tab.click(f".dwrd-sw:has([data-dwrd-opt={option}])", name=f"{option} 끄기", ms=300)
    tab.click("[data-dwrd-dismiss]", 0, name="봤다고 하기", ms=2000)
    tab.click("[data-dwrd-close]")
    tab.click("[data-dwrd-tab]", name="다시 열기", ms=1500)
    tab.click("[data-dwrd-open]", 0, name="첫 요청", ms=7000)


# 태블릿 갤러리

def gallery_views(tab: Tab) -> None:
    """카드 크기를 바꾸고, 거르고, 더 보기로 넘어간다."""
    _open(tab, BENCH)
    tab.click_each("[data-foms-gallery-size]", 3)
    tab.reload()
    tab.click(".foms-drawing-kpi", 1, ms=3000)
    tab.click(".foms-drawing-workshop__autofilter[name=pending]", name="확정 대기만", ms=3000)
    tab.pick(".foms-drawing-workshop__sort", 1, ms=3000)


def gallery_pick(tab: Tab) -> None:
    """고르기를 켜 여러 장을 고르고 담당을 정한다."""
    _open(tab, BENCH)
    tab.click("[data-foms-drawing-bulk-assign]", name="고르기 켜기")
    for nth in (0, 1, 2, 1):
        tab.click(CARD, nth)
    tab.click("[data-foms-drawing-bulk-assign]", name="고른 것에 정하기", ms=1500)


def gallery_sheet(tab: Tab) -> None:
    """카드를 눌러 관리 창을 연다."""
    _open(tab, BENCH)
    tab.click(".foms-drawing-gallery-card__meta", 0, name="첫 카드", ms=1500)
    _open(tab, BENCH, "다시 처음")
    tab.click(".foms-drawing-gallery-card__meta", 3, name="넷째 카드", ms=1500)
    _open(tab, BENCH, "또 처음")
    tab.click("[data-foms-drawing-viewer]", 0, name="그림 누르기", ms=1500)
    tab.key("Escape")


def gallery_review(tab: Tab) -> None:
    """확정 대기 도면을 크게 보며 건너뛰고, 돌려보내고, 확정한다."""
    _open(tab, f"{BENCH}?status=TRANSFERRED")
    tab.click("[data-foms-drawing-viewer]", 0, name="크게 보기", ms=1500)
    tab.click(f"{VIEWER} [data-act=skip]", name="건너뛰기", ms=900)
    tab.click(f"{VIEWER} [data-act=revise]", name="돌려보내기")
    tab.click(f"{VIEWER} [data-act=send]", name="까닭 없이 보내기")
    tab.click(f"{VIEWER} [data-chip]", 1, name="까닭 고르기")
    tab.click(f"{VIEWER} [data-act=cancel]", name="그만두기")
    tab.click(f"{VIEWER} [data-act=revise]", name="다시 돌려보내기")
    tab.click(f"{VIEWER} [data-chip]", 0, name="다른 까닭")
    tab.click(f"{VIEWER} [data-act=send]", name="보내기", ms=2000)
    tab.click(f"{VIEWER} [data-act=confirm]", name="고객컨펌", ms=2000)


# 휴대폰

def phone_queue(tab: Tab) -> None:
    """칩으로 거르고, 서랍에서 고르고, 찾고, 카드를 눌러 옮겨 간다."""
    _open(tab, BENCH)
    tab.click("[data-erp-drawing-mobile-controls] .foms-chip", 2, ms=3000)
    tab.click(".erp-drawing-mobile-controls__filter-btn", name="거르기 서랍", ms=900)
    tab.pick("#erp-drawing-filter-status", 1, ms=4000)
    tab.click(".erp-drawing-mobile-controls__filter-btn", name="서랍 다시", ms=900)
    tab.click(".erp-drawing-mobile-filter-form input[name=unread]", ms=300)
    tab.click(".erp-drawing-mobile-filter-form button[type=submit]", name="적용", ms=3000)
    tab.page.fill("#erp-drawing-mobile-q", "CLAUDE")
    tab.key("Enter", name="찾기", ms=1500, on="#erp-drawing-mobile-q")
    _open(tab, BENCH, "다시 처음")
    tab.click(QUEUE, 1, name="카드 누르기", ms=4000)
    tab.back("뒤로 가기", 2600)


def phone_assign(tab: Tab) -> None:
    """카드의 담당 단추로 창을 열어 저장한다."""
    _open(tab, BENCH)
    tab.click(".foms-drawing-queue-card__assignee", 0, name="담당 창", ms=1200)
    tab.click(f"{SINGLE} .list-group-item input", 0, name="첫 사람 고르기")
    tab.click("#btn-save-single-assign", name="저장", ms=4000)


def phone_more(tab: Tab) -> None:
    """바닥까지 내려 다음 묶음을 받는다."""
    _open(tab, BENCH)
    for turn in range(2):
        tab.page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        tab.snap(f"바닥까지 {turn + 1}", 1500)


# 옛 화면은 태그에 누를 때 할 일을 적었고, 새 화면은 이름만 적어 두고 스크립트가 듣는다. 눌러서 나온 결과로 견준다.
PRESSED_BY = ("onclick", "onchange", "data-dw-assign-order", "data-dw-assign-picked", "data-dw-pick", "data-dw-pick-all",
              "data-dw-pick-none", "data-dw-stay")
LOOK = Look(page=BENCH, screen=Screen(
    whole=(".erp-pro", ".dwrd-root, [data-dwrd-root]", ".modal.show", VIEWER, "#erp-drawing-mobile-filter-drawer"), texts=(".erp-pro",),
    unseen=("class", "style", "hidden", *PRESSED_BY), styled=True, history=True), quiet=("/api/notices", "notif", "favicon"))
RUNS = [
    *(Run(who, "pc", act) for who in ("drawing", "sales") for act in (board_views, board_days_and_cards)),
    *(Run("drawing", "pc", act) for act in (board_search, list_picks, list_filters, list_mine, drawer, board_leave_and_return, shell_to_order)),
    *(Run("admin", "pc", act) for act in (list_picks, board_assign, list_assign_one, list_assign_many, list_leave_and_return, list_leave_while_saving)),
    Run("drawing", "tablet", board_days_and_cards),  # 도면팀은 태블릿에서도 판을 본다
    *(Run("sales", "tablet", act) for act in (gallery_views, gallery_pick, gallery_sheet, gallery_review)),
    *(Run(who, "phone", act) for who in ("drawing", "sales") for act in (phone_queue, phone_more)),
    Run("drawing", "phone", phone_assign),
]
