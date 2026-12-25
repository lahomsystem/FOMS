"""명세서 목록 · 명세서 한 장 · 옵션 채우기 · 빼는 폭 단추에서 하는 일들. 명세서 구역의 옛 코드를 지울 때 함께 지운다.

    python -X utf8 tools/qa/same_actions.py partner_bills --data partner_work …      부르는 법은 same_actions.py 맨 위
"""
from __future__ import annotations

from tools.qa.behave.partner_steps import PICKERS, QUIET, back, choose_options, move, named, reply_to_prompt, visit, write
from tools.qa.behave.tab import Look, Run, Tab
from tools.qa.page_text import Screen

PAGE = "/erp/partner-statements"
ROOTS = ("[data-ps-root]", "[data-pse-root]", "[data-pof-root]", "[data-pwp-root]")
LOOK = Look(page=PAGE, screen=Screen(whole=(*ROOTS, *PICKERS), texts=(*ROOTS, *PICKERS), history=True, styled=True, unseen=("class", "style", "hidden")), quiet=QUIET)
ACTIONS = "[data-pse-actions]"
GROUPS = "[data-pse-groups]"
OPTIONS = ".foms-pse__optfix"
MONEY = "[data-pay-form]"
SHEETS_API = "**/api/partner-statements/**"


def icon(title: str) -> str:
    """줄에 붙은 그림 단추."""
    return f'{GROUPS} button[aria-label="{title}"]'


def board(tab: Tab) -> None:
    """목록에서 찾고, 알림으로 들어온 줄을 짚고, 명세서를 만들어 연다."""
    visit(tab, PAGE, "처음")
    for word in ("손님", "가", "없는 말", ""):
        write(tab, "[data-ps-search]", word)
        tab.snap(f"찾기 {word or '지움'}")
    visit(tab, f"{PAGE}?order=9", "알림으로 들어온 주문")
    move(tab, '[data-ps-pending] tr[data-ps-order="9"] button', "명세서 만들기")
    back(tab)
    move(tab, '[data-ps-pending] tr[data-ps-order="10"] button', "초안 열기")
    back(tab)
    move(tab, "[data-ps-issued] .foms-ps__btn", "발행함에서 보기")
    back(tab)
    move(tab, "[data-ps-fill-list] .foms-ps__btn", "옵션 채우기로")


def payments(tab: Tab) -> None:
    """입금을 적고 지우고 장부를 받는다. 틀린 금액은 막힌다."""
    visit(tab, PAGE, "처음")
    for nth in (1, 0):
        tab.pick("[data-pay-org]", nth)
    for title, amount, memo in (("금액 없이 적기", "", ""), ("글자 금액", "글자", ""), ("입금 적기", "100,000", "시험 입금")):
        write(tab, f'{MONEY} [name="amount"]', amount)
        write(tab, f'{MONEY} [name="memo"]', memo)
        tab.click(f"{MONEY} [type=submit]", name=title, ms=1000)
    tab.pick("[data-pay-statements]", 1)
    write(tab, f'{MONEY} [name="amount"]', "50000")
    tab.click(f"{MONEY} [type=submit]", name="명세서를 골라 적기", ms=1000)
    tab.click(named("[data-pay-list]", "지우기"), name="이유 없이 지우기")
    reply_to_prompt(tab, "잘못 적음")
    tab.click(named("[data-pay-list]", "지우기"), name="이유 적고 지우기", ms=1000)
    tab.download("[data-pay-export]", "장부 받기")


def draft(tab: Tab) -> None:
    """초안의 단가 · 금액을 고쳐 저장하고 발행한다."""
    visit(tab, f"{PAGE}/1", "초안")
    for nth in range(2):
        tab.click("[data-pse-drawings] button", nth)
    tab.click(named(ACTIONS, "발행"), name="빈 금액이 있는 채로 발행", ms=1000)
    tab.click(icon("단가 고치기"), name="단가 고치기")
    price, reason = f"{GROUPS} .foms-pse__amount", f"{GROUPS} .foms-pse__reason"
    write(tab, price, "77000")
    tab.click(named(ACTIONS, "발행"), name="저장하지 않고 발행")
    tab.click(named(ACTIONS, "저장"), name="이유 없이 저장", ms=1000)
    write(tab, reason, "시험으로 고침")
    tab.click(named(ACTIONS, "저장"), name="이유 적고 저장", ms=1000)
    write(tab, f"{GROUPS} .foms-pse__custom .foms-pse__amount", "30000")
    tab.click(named(ACTIONS, "저장"), name="커스텀 금액 저장", ms=1000)
    tab.click(named(ACTIONS, "다시 계산"), ms=1000)
    tab.click(named(ACTIONS, "발행"), name="발행", ms=1200)
    tab.reload()


def width(tab: Tab) -> None:
    """줄의 가로를 줄인다. 단추로 넣고, 손으로 적고, 되돌린다."""
    visit(tab, f"{PAGE}/6", "수정본 초안")
    tab.click(icon("가로 고치기"), name="가로 고치기 펴기")
    tab.click(f"{GROUPS} .foms-pse__chip", name="빼는 폭 단추", ms=1200)
    for title, minus, reason in (("손으로 적기", "120", "몰딩"), ("너무 넓게 빼기", "99999", "몰딩"), ("이유 없이 빼기", "60", "")):
        write(tab, '[data-pse-w="reason"]', reason)
        write(tab, '[data-pse-w="minus"]', minus)
        tab.key("Tab", title, ms=1200)
    tab.click(named(GROUPS, "빼지 않음"), ms=1200)
    tab.click(icon("가로 고치기"), name="가로 고치기 접기")


def options(tab: Tab) -> None:
    """명세서에서 확정 옵션을 고치고 다시 계산한다."""
    visit(tab, f"{PAGE}/6", "수정본 초안")
    tab.click(icon("옵션 고치기"), name="옵션 고치기 열기", ms=900)
    tab.click(named(OPTIONS, "그만두기"))
    tab.click(icon("옵션 고치기"), name="옵션 고치기 다시 열기", ms=900)
    tab.click(f"{OPTIONS} .pp-optline__qty button", 1, name="수 늘리기")
    tab.click(f"{OPTIONS} .pp-optline__qty button", 0, name="수 줄이기")
    choose_options(tab, f"{OPTIONS} .pp-optmore", "커스텀")
    save = named(OPTIONS, "옵션 저장 · 다시 계산")
    tab.click(save, name="커스텀을 비운 채 저장")
    write(tab, f"{OPTIONS} .pp-optline--custom .pp-optline__memo", "시험 커스텀")
    write(tab, f"{OPTIONS} .foms-pse__reason", "협력사와 통화")
    tab.click(save, name="옵션 저장", ms=1200)


def issued(tab: Tab) -> None:
    """발행본의 문의에 답하고, 수정본을 만들고, 취소한다."""
    visit(tab, f"{PAGE}/2", "발행본")
    replies = "[data-pse-questions] input"
    tab.page.locator(replies).last.fill("")
    tab.click("[data-pse-questions] button:text-is('답 보내기')", name="빈 답 보내기", ms=1000)
    tab.page.locator(replies).last.fill("확인했습니다")
    tab.click("[data-pse-questions] button:text-is('답 보내기')", name="답 보내기", ms=1000)
    tab.click(named(ACTIONS, "수정본 만들기"), name="이유 없이 수정본")
    reply_to_prompt(tab, "단가를 다시 정함")
    move(tab, named(ACTIONS, "수정본 만들기"), "수정본 만들기")
    move(tab, named(ACTIONS, "초안 지우기"), "수정본 초안 지우기")
    visit(tab, f"{PAGE}/3", "완납한 발행본")
    tab.click(named(ACTIONS, "취소"), name="이유 없이 취소")
    reply_to_prompt(tab, "시험 취소")
    tab.click(named(ACTIONS, "취소"), name="취소", ms=1200)


def fill(tab: Tab) -> None:
    """옵션이 빈 주문을 채운다. 덜 고르면 막힌다."""
    visit(tab, f"{PAGE}/orders/2/options", "옵션 채우기")
    save, item = "[data-pof-save]", ".foms-pof__item"
    for nth in range(2):
        opener = f"{item}:nth-child({nth + 1})"
        tab.click(save, name="덜 고르고 저장")
        tab.click(f"{opener} .foms-pof__base", name="단가표 제품 창")
        write(tab, ".ppp__search", "슬라이딩" if nth else "없는 제품")
        tab.snap("제품 찾기")
        write(tab, ".ppp__search", "")
        for column in (1, 2, 3):
            tab.click(f'.ppp__col[data-col="{column}"] .ppp-item', name=f"{column}째 칸 고르기")
        tab.click(save, name="옵션 없이 저장")
        choose_options(tab, f"{opener} .pp-optmore", "옵션 없음" if nth else "커스텀")
        if not nth:
            write(tab, f"{opener} .pp-optline--custom .pp-optline__memo", "시험 커스텀")
    move(tab, save, "저장")


def presets(tab: Tab) -> None:
    """빼는 폭 단추를 더하고 지운다. 이름이 비면 막힌다."""
    visit(tab, f"{PAGE}/width-presets", "빼는 폭 단추")
    tab.click("[data-pwp-add]", name="단추 더하기")
    tab.click("[data-pwp-save]", name="빈 채로 저장", ms=1000)
    tab.page.locator("[data-pwp-name]").last.fill("시험 단추")
    tab.page.locator("[data-pwp-minus]").last.fill("45")
    tab.click("[data-pwp-save]", name="저장", ms=1000)
    tab.click("[data-pwp-rows] .foms-ps__btn--danger", name="첫 단추 지우기")
    tab.click("[data-pwp-save]", name="지우고 저장", ms=1000)
    tab.pick("[data-pwp-org]", 1, ms=1500)


def broken(tab: Tab) -> None:
    """겹친 저장과 끊긴 연결에서 뜨는 글."""
    visit(tab, f"{PAGE}/11", "출고일 없는 초안")
    save = named(ACTIONS, "저장")
    tab.answer(SHEETS_API, 409, '{"success": false, "data": null, "error": "그사이 다른 사람이 고쳤습니다."}')
    tab.click(save, name="겹친 저장", ms=900)
    tab.answer(SHEETS_API, 0, "")
    tab.click(save, name="연결이 끊긴 저장", ms=900)
    tab.real_answer(SHEETS_API)
    tab.click(named(ACTIONS, "발행"), name="출고일 없이 발행", ms=1000)
    move(tab, named(ACTIONS, "초안 지우기"), "초안 지우기")


def bulk(tab: Tab) -> None:
    """금액이 다 찬 주문을 한꺼번에 발행한다."""
    visit(tab, PAGE, "처음")
    tab.click("[data-ps-bulk]", name="한꺼번에 발행", ms=1800)
    tab.reload()


def narrow_screens(tab: Tab) -> None:
    """휴대폰에서 네 화면을 열고 앞의 단추를 누른다."""
    visit(tab, PAGE, "처음")
    write(tab, "[data-ps-search]", "손님")
    tab.snap("찾기")
    visit(tab, f"{PAGE}/6", "수정본 초안")
    tab.click(icon("가로 고치기"), name="가로 고치기 펴기")
    tab.click(icon("옵션 고치기"), name="옵션 고치기 열기", ms=900)
    visit(tab, f"{PAGE}/orders/1/options", "옵션 채우기")
    tab.click(".foms-pof__base", name="단가표 제품 창")
    tab.click(".ppp__close", name="제품 창 닫기")
    visit(tab, f"{PAGE}/width-presets", "빼는 폭 단추")
    tab.click("[data-pwp-add]", name="단추 더하기")


RUNS = [
    Run("cs", "pc", board), Run("cs", "pc", payments), Run("cs", "pc", draft), Run("cs", "pc", width),
    Run("cs", "pc", options), Run("cs", "pc", issued), Run("cs", "pc", fill), Run("cs", "pc", presets),
    Run("cs", "pc", broken), Run("admin", "tablet", bulk), Run("cs", "phone", narrow_screens),
]
