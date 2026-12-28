"""통합 검색 구역에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 검색의 옛 코드를 지울 때 함께 지운다.

검색 창은 휴대폰 머리에서만 열린다. PC 와 태블릿은 창을 휴대폰만큼 줄여 여는 장면을 `behave/search.py` 가 본다.
"""
from __future__ import annotations

from urllib.parse import quote

from tools.qa.area_profiles import FIRST, NEW_YEAR, ApiRun, AreaProfile, BehaveRun, Get, ScreenRun, Shot
from tools.qa.page_steps import Step, click, key

API = "/api/foms/search"
BOX = "#foms-search-overlay"
TAB = f"{BOX} .foms-search-overlay__tab"
OPEN, CLOSE = click("[data-foms-search-open]"), click("[data-foms-search-close]")
#: 창이 열리면 칸에 바로 글을 쓸 수 있다. 숫자는 주문 번호와 전화에 걸린다.
TYPE_NUMBER = (key("1"), key("4"), key("6"))
#: 누구의 것도 아닌 흔한 글자. 한 글자 · 초성 · 주소 · 번호 · 없는 말.
COMMON_WORDS = ("서울", "김", "ㄱㅅ", "ㄱ", "#1", "0000", "아파트", "없는말없는말", "")


def stage_addresses(_get: Get) -> list[str]:
    """흔한 말을 자료 답과 조각 답으로 묻는다."""
    return [f"{address}?q={quote(word)}" for word in COMMON_WORDS for address in (API, f"{API}/fragment")]


def stage_steps(_get: Get, size: str) -> list[Step]:
    """검색 창은 휴대폰에서만 연다."""
    return [OPEN, *TYPE_NUMBER, click(TAB, 1), click(TAB, 0), CLOSE] if size == "phone" else [key("Escape")]


PROFILE = AreaProfile(
    page="/erp/dashboard",
    root=BOX,
    windows="dialog[open]",
    unseen=("class", "style", "hidden"),
    fixture="board",
    tests="search.txt",
    away="/admin",  # 검색 창은 셸이 있는 화면이면 어디에나 있어, 창이 없는 관리 화면으로 떠난다
    api=(
        ApiRun("read", "search_read.txt"),
        ApiRun("read-new-year", "search_read.txt", NEW_YEAR),
        ApiRun("read-pg", "search_read.txt", pg=True)),
    screens=(ScreenRun("hand", "search_screens_phone.txt", ("phone",)),),
    behave=(
        BehaveRun("words", "search", ("admin-phone-words", "admin-phone-keys", "sales-phone-words")),
        BehaveRun("leave", "search", ("leave", "from_history", "refused")),
        BehaveRun("others", "search", ("own_orders", "narrowed"))),
    phone_shots=(
        FIRST,
        Shot("open", "검색 창", (OPEN,)),
        Shot("found", "번호로 찾음", TYPE_NUMBER),
        Shot("tab", "둘째 묶음", (click(TAB, 1),))),
    presses=(key("Escape"),),
    phone_presses=(OPEN, *TYPE_NUMBER, click(TAB, 1), key("ArrowDown"), CLOSE, OPEN, key("Escape")),
    stage_addresses=stage_addresses,
    stage_steps=stage_steps)
