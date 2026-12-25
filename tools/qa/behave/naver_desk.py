"""네이버 작업대를 읽는 일들: 거르기 · 찾기 · 집 열기 · 고르기 · 물음에 '아니요'. 저장하고 보내는 일은 `naver_act.py` 에 있다.

    python -X utf8 tools/qa/same_actions.py naver_desk --data naver_ingest …      부르는 법은 same_actions.py 맨 위
"""
from __future__ import annotations

from tools.qa.behave.naver_moves import DESK, DESK_LOOK, house, move_clock, say_no
from tools.qa.behave.tab import Run, Tab

LOOK = DESK_LOOK
ROW = ".wb-row"
TABS = tuple(f'.wb-tab[data-tab="{name}"]' for name in ("all", "work"))
CHIPS = tuple(f'.wb-chip[data-filter="{name}"]' for name in ("place", "rel", "claim", "all"))
SORTS = tuple(f'.wb-sort[data-sort="{name}"]' for name in ("due", "new"))
SEEK, SEEK_RUN = "#wb-seek-q", "#wb-seek-run"


def press_all(tab: Tab, targets: tuple[str, ...]) -> None:
    for target in targets:
        tab.click(target)


def lists(tab: Tab) -> None:
    """탭 · 거르기 · 정렬을 바꾼다."""
    tab.go(DESK)
    press_all(tab, TABS)
    press_all(tab, CHIPS)
    press_all(tab, SORTS)
    tab.back()
    tab.forward()
    tab.reload()


def find(tab: Tab) -> None:
    """목록에서 찾는다. 고른 집이 찾기에서 빠지면 고른 것도 풀린다."""
    tab.go(DESK)
    box = tab.visible("#wb-find").first
    for word in ("시험손님", "시험손님가", "0000", " 손님 ", "없는이름", "<b>", ""):
        box.fill(word)
        tab.snap(f"찾기 {word!r}")
    box.press_sequentially("시험손", delay=20)
    tab.snap("한 글자씩")
    tab.click(CHIPS[0], name="찾은 채로 거르기")
    tab.click(CHIPS[3], name="찾은 채로 모두")


def open_houses(tab: Tab) -> None:
    """집을 차례로 열고 뒤로 · 앞으로 간다."""
    tab.go(DESK)
    for nth in (1, 3, 0, 5):
        tab.click(ROW, nth)
    tab.back()
    tab.back("뒤로 두 번")
    tab.forward()
    tab.reload()
    for link_id in (1, 2, 13, 14, 19, 85, 95, 97):
        tab.go(house(link_id), f"집 {link_id}")
    tab.go(house(999999), "없는 집")
    tab.go(f"{DESK}?tab=work&link_id=abc", "잘못 적은 집")


def unfold(tab: Tab) -> None:
    """접힌 묶음을 폈다 접고 글자 크기를 바꿨다 되돌린다."""
    tab.go(DESK)
    for target in ("summary.wb-ghost__head", ".wb-partial > summary", ".wb-origins > summary", "#wb-bulkdispatch > summary"):
        tab.click(target)
        tab.click(target, name=f"다시 누름 {target}")
    for target in ("#wb-fs-up", "#wb-fs-up", "#wb-fs-down"):
        tab.click(target)
    tab.reload("키운 채로 새로고침")
    tab.click("#wb-fs-down")


def pick_houses(tab: Tab) -> None:
    """한꺼번에 처리할 집을 고르고 푼다."""
    tab.go(DESK)
    for nth in (0, 1, 0):
        tab.click(".wb-pick", nth)
    tab.click("#wb-bulk-clear")
    tab.click("#wb-pick-all")
    tab.visible("#wb-find").first.fill("없는이름")
    tab.snap("고른 채로 찾기")
    tab.visible("#wb-find").first.fill("")
    tab.snap("찾기 비움")
    tab.click("#wb-pick-all", name="다시 모두 고름")
    tab.click("#wb-pick-all", name="모두 풂")


def seek(tab: Tab) -> None:
    """이 결제를 붙일 우리 주문을 찾는다."""
    tab.go(house(1))
    for word in ("시험손님가", "없는이름", "1", ""):
        tab.visible(SEEK).first.fill(word)
        tab.click(SEEK_RUN, name=f"붙일 주문 찾기 {word!r}")
    tab.visible(SEEK).first.fill("시험손님")
    tab.key("Enter", on=SEEK)


def refuse(tab: Tab) -> None:
    """물어보는 단추마다 '아니요'. 아무것도 보내지 않아야 한다."""
    say_no(tab)
    tab.go(DESK)
    if tab.visible("#wb-refresh-all").count():
        tab.click("#wb-refresh-all")
    tab.click("summary.wb-ghost__head")
    tab.click(".wb-ghost-discard")
    tab.click("#wb-bulkdispatch > summary")
    tab.click("[data-naver-bulk-dispatch-run]")
    for link_id in (85, 97):
        tab.go(house(link_id), f"집 {link_id}")
        tab.click("#wb-detach")
    tab.go(house(1), "집 1")
    tab.visible(SEEK).first.fill("시험손님")
    tab.click(SEEK_RUN)
    tab.click(".wb-seek-attach")


def broken(tab: Tab) -> None:
    """옆 창을 받지 못할 때."""
    tab.go(DESK)
    for status in (500, 403, 0):
        tab.answer("**/triage/pane**", status, "<p>안 됨</p>", "text/html")
        tab.click(ROW, 2, name=f"집 열기 {status}")
        tab.real_answer("**/triage/pane**")
        tab.go(DESK, "다시 처음")


def phone_lists(tab: Tab) -> None:
    tab.go(DESK)
    press_all(tab, TABS)
    press_all(tab, CHIPS)
    press_all(tab, SORTS)
    tab.click("#wb-alerts-toggle")
    tab.click("#wb-alerts-toggle", name="다시 누름 #wb-alerts-toggle")
    tab.visible("#wb-find").first.fill("시험손님")
    tab.snap("찾기")
    tab.page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
    tab.snap("끝까지 내림")
    tab.click("#wb-totop")


def phone_layers(tab: Tab) -> None:
    """주문 층을 열어 앞뒤로 넘기고, 뒤로 가기와 돌려 보기로 닫는다."""
    tab.go(DESK)
    tab.click(ROW, 1)
    for target in ("#wb-layer-next", "#wb-layer-next", "#wb-layer-prev", ".wb-mno__sum"):
        tab.click(target)
    tab.back()
    tab.forward()
    tab.click("#wb-pane-back")
    tab.click(ROW, 2)
    tab.resize(1280, 800, "넓게 돌림")
    tab.resize(390, 844, "다시 좁게")
    tab.go(house(14), "집 14")
    tab.click("#wb-pane-back")


def phone_sheets(tab: Tab) -> None:
    """시트를 열어 바로 누르면 받지 않고, 조금 뒤에 누르면 받는다. 물음에는 '그만두기'."""
    tab.go(house(14))
    for close in ("#wb-more-close", "#wb-more-dismiss"):
        tab.click("#wb-more-open")
        tab.click(close)
    tab.click("#wb-more-open")
    tab.key("Escape")
    tab.go(house(1), "집 1")
    tab.click("#wb-more-open")
    tab.click('#wb-more-list [data-proxy-for="wb-refresh"]', name="바로 누름")
    move_clock(tab, 2)
    tab.click('#wb-more-list [data-proxy-for="wb-refresh"]', name="조금 뒤 누름")
    tab.click("#wb-ask-cancel")


RUNS = [
    *(Run("admin", "pc", act) for act in (lists, find, open_houses, unfold, pick_houses, seek, refuse, broken)),
    *(Run("admin", "tablet", act) for act in (lists, open_houses)),
    *(Run("cs_manager", "pc", act) for act in (open_houses, seek, refuse)),
    Run("accounting", "pc", lists),
    *(Run("admin", "phone", act) for act in (phone_lists, phone_layers, phone_sheets)),
    Run("cs_manager", "phone", phone_layers),
]
