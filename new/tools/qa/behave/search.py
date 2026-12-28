"""통합 검색 창에서 하는 일들. 검색 구역의 옛 코드를 지울 때 함께 지운다.

    python -X utf8 tools/qa/same_actions.py search --data board …      부르는 법은 same_actions.py 맨 위

검색 단추는 휴대폰 머리에 있다. PC 에서는 창을 휴대폰만큼 줄여 머리를 꺼낸다.
주문 이름과 전화는 `tools/qa/fixtures/board.py` 가 넣은 것이다.
"""
from __future__ import annotations

from tools.qa.behave.board_steps import patient
from tools.qa.behave.tab import Look, Run, Tab
from tools.qa.page_text import Screen

HOME, HISTORY = "/erp/dashboard", "/erp/history/"
BOX = "#foms-search-overlay"
INPUT, OPEN = "#foms-search-input", "[data-foms-search-open]"
RESULT, ALL_RESULTS = "[data-search-result]", "[data-search-history-fallback]"
RECENT = "[data-foms-search-recent-term]"
LOOK = Look(page=HOME, screen=Screen(whole=(BOX,), texts=(BOX,), history=True, storage="foms[._]search",
                                    unseen=("class", "style", "hidden"), styled=True),
            quiet=("/api/notices", "notif", "favicon"))
#: 한 글자 · 두 글자 · 초성 · 전화 뒤 네 자리 · 주문 번호 · 주소 · 없는 말 · 지난 주문만 걸리는 말
WORDS = ("시", "가나", "ㄱㄴ", "7788", "#146", "부산 언덕길", "없는말없는말", "하나뿐시험", "<b>")


def write(tab: Tab, word: str) -> None:
    """칸을 통째로 바꿔 쓴다. 답을 받아 그린 뒤에 적는다."""
    tab.page.locator(INPUT).fill(word)
    tab.snap(f"찾는 말 {word!r}", 400)


@patient
def words(tab: Tab) -> None:
    """검색어마다 답을 보고 묶음을 바꿔 본다."""
    tab.go(HOME)
    tab.click(OPEN)
    for word in WORDS:
        write(tab, word)
    write(tab, "시험")
    for nth in (1, 2, 3, 0):
        tab.click(f"{BOX} .foms-search-overlay__tab", nth)
    tab.click("[data-foms-search-clear]")
    write(tab, "   ")
    tab.click("[data-foms-search-close]")
    tab.click(OPEN, name="다시 열면 비어 있음")
    tab.key("Escape")


@patient
def keys(tab: Tab) -> None:
    """화살표로 고르고 Enter 로 연다. 고른 것이 없으면 이력 화면으로 간다."""
    tab.go(HOME)
    tab.click(OPEN)
    write(tab, "시험")
    for key in ("ArrowDown", "ArrowDown", "ArrowUp", "ArrowUp", "ArrowUp"):
        tab.key(key)
    tab.key("Enter", "고른 결과 열기")
    tab.back()
    tab.click(OPEN)
    write(tab, "하나뿐시험")
    tab.key("Enter", "고른 것 없이 Enter")
    tab.back()
    tab.click(OPEN)
    tab.key("Enter", "빈 칸에서 Enter")


@patient
def leave(tab: Tab) -> None:
    """결과를 눌러 나가면 최근 찾은 말이 남는다. 여섯 번째부터는 오래된 것이 빠진다."""
    tab.go(HOME)
    for word in ("가나", "ㄱㄴ", "7788", "부산", "시험손님", "가나", "146"):
        tab.click(OPEN)
        write(tab, word)
        tab.click(RESULT)
        tab.go(HOME)
    tab.click(OPEN)
    tab.click(RECENT, 1)
    tab.back()
    tab.click(OPEN)
    write(tab, "시험")
    tab.click(ALL_RESULTS)
    tab.back()
    tab.click(OPEN)
    tab.snap("최근 찾은 말")


@patient
def from_history(tab: Tab) -> None:
    """이력 화면에서 열어도 같다."""
    tab.go(HISTORY)
    tab.click(OPEN)
    write(tab, "시험지난단계DRAWING")
    tab.click(RESULT)
    tab.back()
    tab.click(OPEN)
    write(tab, "제주")
    tab.click(ALL_RESULTS)


@patient
def own_orders(tab: Tab) -> None:
    """시공팀과 프리랜서는 자기 주문만 나온다. 시공팀은 Enter 로 이력에 가지 않는다."""
    tab.go(HOME)
    if not tab.page.locator(OPEN).count():
        tab.go("/m/construction")
    tab.click(OPEN)
    for word in ("시험", "가나", "시험프리", "6655"):
        write(tab, word)
    write(tab, "시험")
    tab.key("Enter")


@patient
def refused(tab: Tab) -> None:
    """답이 고장이거나 비었을 때, 로그인이 풀렸을 때."""
    address = "**/api/foms/search/fragment**"
    tab.go(HOME)
    tab.click(OPEN)
    write(tab, "시험")
    for status, body in ((500, "고장"), (403, "막힘"), (200, ""), (200, "<p>엉뚱한 글</p>")):
        tab.answer(address, status, body, "text/html")
        write(tab, f"가나 {status}{len(body)}")
    tab.real_answer(address)
    write(tab, "가나")


@patient
def narrowed(tab: Tab) -> None:
    """PC 에서 창을 줄여 검색 창을 열고, 연 채로 다시 편다."""
    tab.go(HOME)
    tab.resize(390, 844, "휴대폰만큼 줄임")
    tab.click(OPEN)
    write(tab, "가나")
    tab.resize(1440, 900, "연 채로 폄")
    write(tab, "ㄱㄴ")
    tab.click(f"{BOX} .foms-search-overlay__tab", 1)
    tab.key("ArrowDown")
    tab.key("Escape")


RUNS = [
    *(Run("admin", "phone", act) for act in (words, keys, leave, from_history, refused)),
    Run("sales", "phone", words), Run("installer", "phone", own_orders), Run("freelancer", "phone", own_orders),
    Run("admin", "pc", narrowed), Run("viewer", "pc", narrowed), Run("admin", "tablet", narrowed),
]
