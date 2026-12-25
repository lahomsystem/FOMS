"""주문 현황에 실린 AI 제안: 칩 · 숫자 · 태블릿 상세 상자. AI 제안함의 옛 코드를 지울 때 함께 지운다.

    python -X utf8 tools/qa/same_actions.py order_inbox --data orders …      부르는 법은 same_actions.py 맨 위

승인과 거절은 되돌릴 수 없어 장면마다 다른 주문을 쓴다. 승인 대기 화면은 회사 지식 구역의 것이라 넘어가는 주소까지만 본다.
"""
from __future__ import annotations

from urllib.parse import quote

from tools.qa.behave.tab import Look, Run, Tab
from tools.qa.page_text import Screen

PAGE = "/erp/dashboard"
BOX = "[data-graft-box]"
CHIP = "[data-graft-slot]:not([hidden])"
MARKS = ("[data-graft-badge]", "[data-graft-tile]")
#: 네이버 수집 숫자는 이 구역 것이 아니고 받는 때도 그때그때 다르다. 탭 그림은 브라우저가 알아서 부른다.
LOOK = Look(page=PAGE, rest=1200, quiet=("/admin/naver-ingest/triage/pending-count", "/favicon.ico"), screen=Screen(
    whole=(BOX, "[data-graft-slot]", *MARKS), texts=(BOX, "[data-graft-slot]", *MARKS), history=True, styled=True))
APPROVE, REFUSE = '[data-graft-act="approve"]', '[data-graft-act="reject-open"]'
BADGE, OPEN = "**/api/erp-actions/badge", "**/api/erp-actions/open*"


def queue(stage: str) -> str:
    """그 단계의 주문만 모은 주소. 단계는 화면에 보이는 이름이다."""
    return f"{PAGE}?stage={quote(stage)}&view=queue"


def found(order_id: int) -> str:
    """그 주문이 첫 쪽에 나오는 주소."""
    return f"{PAGE}?focus_order={order_id}"


def open_box(tab: Tab, order_id: int) -> None:
    """태블릿에서 그 주문의 상세를 열어 제안 상자를 본다."""
    tab.go(found(order_id), f"{order_id} 주문 현황")
    tab.click(f'tr[data-order-id="{order_id}"] td >> nth=2', name=f"{order_id} 상세 열기", ms=2500)


def chips(tab: Tab) -> None:
    """칩과 숫자가 채워진 모양, 칩을 누르면 가는 곳."""
    tab.go(PAGE)
    for stage in ("시공", "주문접수"):
        tab.go(queue(stage), f"{stage} 칩")
    tab.click(CHIP, name="칩 누르기", ms=2500)
    tab.back(ms=4500)


def marks(tab: Tab) -> None:
    """위 아이콘 · 레일 · 휴대폰 칸을 누르면 승인 대기로 간다."""
    tab.go(PAGE)
    tab.click("[data-graft-badge]:not([hidden]) a, a[data-graft-badge]:not([hidden]), [data-graft-tile]:not([hidden])",
              name="승인 대기로", ms=2500)
    tab.back(ms=2500)


def not_shown(tab: Tab) -> None:
    """볼 수 없는 사람에게는 아무것도 보이지 않는다."""
    tab.go(PAGE)
    tab.go(queue("시공"), "제안이 있는 주문")
    tab.reload()


def no_answer(tab: Tab) -> None:
    """숫자와 칩을 묻는 요청이 틀어졌을 때."""
    for pattern, name in ((BADGE, "숫자"), (OPEN, "칩")):
        for status, body in ((500, '{"success": false, "error": "오류"}'), (200, "<html>"), (0, "")):
            tab.answer(pattern, status, body)
            tab.go(queue("시공"), f"{name} 답이 {status or '끊김'} {body[:6]}")
            tab.real_answer(pattern)


def box_open_close(tab: Tab) -> None:
    """상자마다 다른 단추(승인 · 고쳐서 · 주문에서 처리)와 거절 까닭 펴고 접기."""
    tab.go(PAGE)
    for order_id in (19, 37, 8, 3, 2, 9, 6, 29, 5):
        open_box(tab, order_id)
    tab.click(REFUSE, name="거절 까닭 펴기")
    tab.click(REFUSE, name="거절 까닭 접기")
    tab.click(f"{BOX} a", name="고쳐서", ms=4500)


def decide_refused(tab: Tab) -> None:
    """승인과 거절이 막혔을 때: 상자의 글."""
    tab.go(PAGE)
    open_box(tab, 19)
    for status, body in ((500, '{"success": false, "error": "승인하지 못함"}'), (200, "<html>"), (0, ""),
                         (400, '{"success": false, "error": "안 됨", "data": {"reason": "까닭이 있음"}}')):
        tab.answer("**/proposals/*/approve", status, body)
        tab.click(APPROVE, name=f"승인 답이 {status or '끊김'} {body[:30]}")
        tab.real_answer("**/proposals/*/approve")
    tab.click(REFUSE)
    tab.answer("**/proposals/*/reject", 500, '{"success": false, "error": "거절하지 못함"}')
    tab.click('[data-graft-act="reject"]', name="거절이 500 일 때")
    tab.real_answer("**/proposals/*/reject")
    tab.answer("**/proposals/*/approve", 409,
               '{"success": false, "error": "이미 처리됨", "data": {"code": "ACTION_NOT_OPEN"}}')
    tab.click(APPROVE, name="이미 처리된 제안")
    tab.real_answer("**/proposals/*/approve")


def changed_since(tab: Tab) -> None:
    """제안 뒤에 주문이 바뀌었으면 승인 단추를 거둔다."""
    tab.go(PAGE)
    open_box(tab, 19)
    tab.answer("**/proposals/*/approve", 409,
               '{"success": false, "error": "주문이 바뀜", "data": {"code": "ACTION_BASE_CHANGED"}}')
    tab.click(APPROVE, name="주문이 바뀐 제안")
    tab.real_answer("**/proposals/*/approve")


def approving(tab: Tab) -> None:
    """승인: 메모 달기 · 단계 넘기기는 되고, 알림톡과 AI 수준이 0 인 일은 막힌다. 누른 뒤 다시 연 모양까지."""
    tab.go(PAGE)
    for order_id in (19, 37, 6, 5):
        open_box(tab, order_id)
        tab.click(APPROVE, name=f"{order_id} 승인", ms=2500)
        open_box(tab, order_id)


def refusing(tab: Tab) -> None:
    """거절: 까닭 하나를 눌러 끝낸다."""
    tab.go(PAGE)
    for order_id, nth in ((8, 0), (3, 2), (9, 4)):
        open_box(tab, order_id)
        tab.click(REFUSE)
        tab.click('[data-graft-act="reject"]', nth, name=f"{order_id} 거절", ms=2500)
    open_box(tab, 8)


RUNS = [
    *(Run("admin", size, do) for size in ("pc", "tablet", "phone") for do in (chips, marks)),
    Run("viewer", "pc", not_shown), Run("viewer", "tablet", not_shown), Run("freelancer", "pc", not_shown),
    Run("sales", "pc", chips), Run("admin", "pc", no_answer), Run("admin", "phone", no_answer),
    Run("admin", "tablet", box_open_close), Run("sales", "tablet", box_open_close), Run("admin", "tablet", decide_refused),
    Run("admin", "tablet", changed_since), Run("admin", "tablet", approving),
    Run("sales", "tablet", refusing)]
