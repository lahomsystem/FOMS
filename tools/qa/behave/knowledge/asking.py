"""물어보기와 문장으로 고치기(새 화면)에서 하는 일."""
from __future__ import annotations

from tools.qa.behave.knowledge import LOOK, NEW_ADMIN, NEW_LEAD, PAGE, runs, visit, write
from tools.qa.behave.tab import Tab

__all__ = ["LOOK", "RUNS"]

ASK = f"{PAGE}?tab=ask"
REQUEST = f"{PAGE}/requests"
#: 답이 오고 글이 한 자씩 펴지기를 기다리는 시간.
ANSWER_MS = 2500


def _ask(tab: Tab, words: str) -> None:
    write(tab, "[data-ds-ask-input]", words)
    tab.click("[data-ds-ask-submit]", name=f"물음 {words}", ms=ANSWER_MS)


def ask(tab: Tab) -> None:
    """묻고, 이어 묻고, 도움이 됐는지 답하고, 새로 시작한다."""
    visit(tab, ASK)
    _ask(tab, "여닫이 문짝은 앞 공간이 얼마나 필요해?")
    tab.click("[data-feedback=helpful]", ms=1200)
    _ask(tab, "우주선은 어떻게 고쳐?")
    tab.click("[data-ds-ask-new]", ms=1200)
    tab.click("[data-ds-ask-pick]", ms=1200)


def ask_short(tab: Tab) -> None:
    """휴대폰에는 지난 질문 목록이 없다. 묻고 답만 본다."""
    visit(tab, ASK)
    _ask(tab, "여닫이 문짝은 앞 공간이 얼마나 필요해?")
    tab.click("[data-feedback=not_helpful]", ms=1200)
    _ask(tab, "우주선은 어떻게 고쳐?")


def ask_wrong(tab: Tab) -> None:
    """틀린 답이라고 알린다."""
    visit(tab, ASK)
    _ask(tab, "여닫이 문짝은 앞 공간이 얼마나 필요해?")
    tab.click("[data-feedback=wrong]", ms=1200)
    tab.reload()


def ask_broken(tab: Tab) -> None:
    """답을 받지 못했을 때."""
    tab.new_page(ASK)
    tab.answer("**/api/brain/chat/ask", 503, '{"success": false, "error": "지금은 답할 수 없습니다."}')
    _ask(tab, "문짝 규칙")
    tab.real_answer("**/api/brain/chat/ask")
    tab.answer("**/api/brain/chat/ask", 0, "")
    _ask(tab, "문짝 규칙")
    tab.real_answer("**/api/brain/chat/ask")
    tab.reload()


def ask_change(tab: Tab) -> None:
    """물어보기 칸에 적은 글을 고칠 내용으로 보낸다."""
    visit(tab, ASK)
    write(tab, "[data-ds-ask-input]", "도면 담당은 이제 나시험 님이다")
    tab.click("[data-ds-ask-change]", ms=ANSWER_MS)
    tab.reload()


def ask_settings(tab: Tab) -> None:
    """물어보기를 여는 단계를 바꾼다."""
    visit(tab, ASK)
    tab.click("[data-ds-ask-admin] summary", ms=600)
    tab.click("[data-ds-ask-settings] [type=submit]", ms=1500)


def request_new(tab: Tab) -> None:
    """고칠 내용을 문장으로 적어 보낸다."""
    visit(tab, f"{PAGE}?tab=inbox")
    write(tab, "[data-ds-req-text]", "도면 담당은 이제 나시험 님이다")
    tab.click("[data-ds-req-submit]", ms=ANSWER_MS)
    tab.reload()


def request_apply(tab: Tab) -> None:
    """한 줄을 빼고 나머지를 반영한 뒤 되돌린다."""
    visit(tab, f"{REQUEST}/3")
    tab.click("[data-ds-req-skip]", 1)
    tab.click("[data-ds-req-apply]", ms=1800)
    tab.reload("반영한 뒤 새로고침")
    tab.click("[data-ds-req-ask]")
    tab.click("[data-ds-req-no]")
    tab.click("[data-ds-req-ask]")
    tab.click("[data-ds-req-do]", ms=1800)


def request_answer(tab: Tab) -> None:
    """되물은 것에 답한다."""
    visit(tab, f"{REQUEST}/4")
    write(tab, "[data-ds-req-answer]", "여닫이 문짝입니다")
    tab.click("[data-ds-req-answer-send]", ms=ANSWER_MS)
    tab.reload()


def request_revert(tab: Tab) -> None:
    """반영했던 묶음을 되돌린다."""
    visit(tab, f"{REQUEST}/1")
    tab.click("[data-ds-req-ask]")
    tab.click("[data-ds-req-do]", ms=1800)


def request_discard(tab: Tab) -> None:
    """실패한 묶음을 버린다."""
    visit(tab, f"{REQUEST}/8")
    tab.click("[data-ds-req-ask]")
    tab.click("[data-ds-req-do]", ms=1800)


def request_each(tab: Tab) -> None:
    """목록에서 골라 들어가고, 상태가 다른 묶음을 하나씩 연다. 도는 중인 것은 몇 초마다 되물으므로 읽기 수는 보지 않는다."""
    visit(tab, f"{PAGE}?tab=requests")
    tab.click("[data-ds-req-id]", ms=1300)
    for number in (1, 2, 5, 6, 7, 8, 9, 999):
        tab.page.goto(f"{tab.base}{REQUEST}/{number}", wait_until="load")
        tab.snap(f"묶음 {number}", 1300, merge="")


RUNS = [
    *runs(
        NEW_ADMIN, "pc", ask, ask_wrong, ask_broken, ask_change, ask_settings, request_new, request_apply, request_answer,
        request_discard, request_each),
    *runs(NEW_ADMIN, "phone", ask_short, request_new, request_revert),
    *runs(NEW_LEAD, "pc", ask), *runs(NEW_LEAD, "pc", request_each)]
