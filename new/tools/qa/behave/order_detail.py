"""휴대폰 주문 상세와 라벨 · 주문 현황의 진행 시트. 휴대폰 주문 상세의 옛 코드를 지울 때 함께 지운다.

    python -X utf8 tools/qa/same_actions.py order_detail --data orders …      부르는 법은 same_actions.py 맨 위

전화 · 문자 · 지도 단추는 바깥으로 나가므로 누르지 않는다. 주소는 화면 목록의 견주기가 글자로 견준다.
"""
from __future__ import annotations

from urllib.parse import quote

from tools.qa.behave.tab import Look, Run, Tab
from tools.qa.page_text import Screen

ROOT, PREVIEW, LABEL = ".foms-detail-page-wrap", "#global-image-viewer", ".foms-label"
REASON, TIMELINE = "[data-foms-reason-sheet]", "#foms-order-timeline-sheet"
LOOK = Look(page="/erp/orders/6/mobile", screen=Screen(
    whole=(ROOT, PREVIEW, LABEL, REASON, TIMELINE), texts=(ROOT, PREVIEW, LABEL, REASON, TIMELINE, ".toast"), history=True, styled=True,
    unseen=("class", "style", "hidden", "onclick")))
ASSIGNEE, TEAM, AGAIN = ".erp-mobile-quest-approve-assignee", ".erp-mobile-quest-approve-team", ".erp-mobile-quest-retransition"
APPROVE_URL, PIECE_URL = "**/api/orders/*/quest/approve", "**/api/foms/fragment/order/*/timeline"
#: 단계를 넘기고 다시 그리기까지 넉넉한 시간.
LONG = 4000


def page(order_id: int) -> str:
    """그 주문의 휴대폰 상세 주소."""
    return f"/erp/orders/{order_id}/mobile"


def reading(tab: Tab) -> None:
    """제품 펼치기 · 요약 복사 · 지난 변경 · 고치기로 가기."""
    tab.go(page(26))
    tab.click(".foms-product-item__expand", name="제품 펼치기나 접기")
    tab.click(".foms-product-item__expand", name="한 번 더")
    tab.click("[data-copy-value]", name="요약 복사")
    tab.go(page(31), "바뀐 주문")
    tab.click("details.foms-detail-changelog > summary", name="지난 변경 펴기")
    tab.click("details.foms-detail-changelog > summary", name="지난 변경 접기")
    if tab.press('.foms-detail-sticky-cta a[href*="open=erp-order"]', ms=8000):
        # 고치기 화면은 칸 번호가 열 때마다 달라진다. 그 화면은 주문 고치기의 장면이 견주고, 여기서는 간 곳만 적는다.
        tab.note("고치기로 간 곳", tab.page.evaluate("() => location.pathname + location.search"))
        tab.forget()
    tab.back(ms=2500)


def pictures(tab: Tab) -> None:
    """첨부 묶음을 펴고 갈래를 바꾸고 그림을 크게 본다."""
    tab.go(page(55))
    tab.click("[data-foms-mobile-attach-panel-toggle]", name="첨부 펴기")
    tab.click("[data-foms-mobile-attach-tab]", 1, name="둘째 갈래")
    tab.click("[data-foms-mobile-attach-tab]", name="첫째 갈래")
    tab.click(f"{ROOT} [data-foms-attachment-preview]", name="그림 크게", ms=1500)
    tab.click("#global-viewer-close", name="그림 닫기", ms=1200)
    tab.click("[data-foms-mobile-attach-panel-toggle]", name="첨부 접기")


def label(tab: Tab) -> None:
    """라벨: 인쇄 단추는 인쇄 창을 부른다. 창은 띄우지 않고 부른 횟수만 적는다."""
    tab.go("/erp/orders/27/label", "라벨")
    tab.page.evaluate("() => { window.__printed = 0; window.print = () => { window.__printed += 1; }; }")
    tab.click("[data-foms-label-print]", name="인쇄")
    tab.note("인쇄를 부른 횟수", tab.page.evaluate("() => window.__printed"))
    tab.go("/erp/orders/23/label", "지방 주문의 라벨")
    tab.go("/erp/orders/999/label", "없는 주문의 라벨")


def timeline(tab: Tab) -> None:
    """주문 현황 카드에서 진행 시트를 열고 닫는다. 조각을 못 받았을 때도 본다."""
    tab.go(f"/erp/dashboard?stage={quote('시공')}&view=queue", "주문 현황")
    tab.click('[data-foms-tl-open="6"]', name="진행 보기", ms=1800)
    tab.click("[data-tl-toggle]", name="지난 일 펴기")
    tab.key("Escape", "글쇠로 닫기", 1200)
    for status, body in ((500, "오류"), (0, "")):
        tab.answer(PIECE_URL, status, body)
        tab.click('[data-foms-tl-open="6"]', name=f"조각이 {status or '끊김'} 일 때", ms=1800)
        tab.real_answer(PIECE_URL)
        tab.key("Escape", "글쇠로 닫기", 1200)


def approve_refused(tab: Tab) -> None:
    """승인이 막혔을 때의 알림."""
    tab.go(page(39))
    for status, body in ((500, '{"success": false, "message": "승인하지 못함"}'), (200, "<html>"), (0, ""),
                         (409, '{"success": false, "error": "먼저 바뀜", "code": "CONFLICT"}')):
        tab.answer(APPROVE_URL, status, body)
        tab.click(ASSIGNEE, name=f"승인 답이 {status or '끊김'} {body[:24]}", ms=1500)
        tab.real_answer(APPROVE_URL)


def override(tab: Tab) -> None:
    """관리자가 막힌 일을 까닭을 적고 넘긴다: 그만두기 · 까닭 없이 · 적고 넘기기."""
    tab.go(page(39))
    tab.answer(APPROVE_URL, 409, '{"success": false, "message": "순서가 남음", "code": "QUEST_INCOMPLETE"}')
    tab.click(ASSIGNEE, name="막혀서 까닭을 물음", ms=1500)
    tab.click(f"{REASON} button[data-foms-reason-close]", name="그만두기", ms=1200)
    tab.click(ASSIGNEE, name="다시 막힘", ms=1500)
    tab.click("[data-foms-reason-submit]", name="까닭 없이 확인")
    if tab.page.locator("[data-foms-reason-option]").count():
        tab.click("[data-foms-reason-option]", name="까닭 고르기")
    tab.page.locator("[data-foms-reason-detail]").fill("손님과 전화로 확인함")
    tab.real_answer(APPROVE_URL)
    tab.click("[data-foms-reason-submit]", name="까닭을 적고 확인", ms=LONG)


def approving(tab: Tab) -> None:
    """맡은 일을 마치고 다음 단계로 넘긴다. 단계만 남은 주문은 다시 넘긴다."""
    tab.go(page(38))
    tab.click(TEAM, name="38 팀 승인", ms=LONG)
    tab.go(page(37), "일은 끝났고 단계만 남은 주문")
    tab.click(AGAIN, name="37 다시 넘기기", ms=LONG)


RUNS = [
    *(Run("admin", "phone", do) for do in (reading, pictures, label, timeline)),
    *(Run("sales", "phone", do) for do in (reading, timeline)),
    Run("viewer", "phone", timeline), Run("admin", "pc", label), Run("admin", "tablet", reading),
    *(Run("admin", "phone", do) for do in (approve_refused, override, approving))]
