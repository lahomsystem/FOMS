"""승인 대기 · 다시 확인 · 변경 이력(새 화면)에서 하는 일. 저장하는 단추까지 누른다.

한 서버의 자료를 차례로 쓰므로, 읽기만 하는 일을 앞에 두고 제안을 써 버리는 일은 뒤에 둔다.
"""
from __future__ import annotations

from tools.qa.behave.knowledge import LOOK, NEW_ADMIN, NEW_LEAD, PAGE, runs, visit, write
from tools.qa.behave.tab import Tab

__all__ = ["LOOK", "RUNS"]

INBOX = f"{PAGE}?tab=inbox"
ACT = "[data-ds-inbox-cards] [data-ds-act={}]"
BIN = "[data-ds-bin-open={}]"
BACK = "[data-ds-inbox-back]"
UNDO = "[data-ds-inbox-undo-do]"


def bins(tab: Tab) -> None:
    """세 상자를 열고 닫고, 저장하지 않는 단추를 누른다."""
    visit(tab, INBOX)
    for name in ("content", "decide", "rules"):
        tab.click(BIN.format(name))
        tab.click_each("[data-ds-inbox-cards] summary", 3)
        tab.click(BACK)
    tab.click(BIN.format("content"))
    for act in ("ask-edit", "reject"):
        tab.click(ACT.format(act))


def lead_bins(tab: Tab) -> None:
    """팀장에게 오는 것은 제 묶음의 새 지식뿐이다."""
    visit(tab, INBOX)
    tab.click(BIN.format("content"))
    tab.click("[data-ds-inbox-cards] summary")
    tab.click(BACK)


def phone_look(tab: Tab) -> None:
    """휴대폰에서 카드를 펴고, 더 보고, PC 에서 처리할 것을 편다."""
    visit(tab, INBOX)
    tab.click("[data-ds-phone-toggle]")
    tab.click("[data-ds-phone-more]")
    tab.click("[data-ds-phone-pc-toggle]")


def broken(tab: Tab) -> None:
    """저장이 거절되거나 연결이 끊겼을 때의 글."""
    visit(tab, f"{INBOX}&bin=content")
    for name, status, body in (("거절된", 409, '{"success": false, "error": "다른 분이 먼저 처리했습니다."}'), ("끊긴", 0, "")):
        tab.answer("**/api/brain/proposals/*/apply", status, body)
        tab.click(ACT.format("apply"), name=f"{name} 저장", ms=1500)
        tab.real_answer("**/api/brain/proposals/*/apply")


def releases(tab: Tab) -> None:
    visit(tab, f"{PAGE}?tab=releases")
    tab.click_each("[data-ds-releases] .f-push", 3, ms=700)
    tab.click("[data-ds-releases-next]")
    tab.click("[data-ds-releases-prev]")


def phone_apply(tab: Tab) -> None:
    """휴대폰에서 예를 누른다."""
    visit(tab, INBOX)
    tab.click("[data-ds-act=apply]", ms=1500)
    tab.reload()


def apply_cards(tab: Tab) -> None:
    """예를 누르고, 글을 고쳐 저장한다."""
    visit(tab, f"{INBOX}&bin=content")
    tab.click(ACT.format("apply"), ms=1500)
    tab.click(ACT.format("ask-edit"))
    if write(tab, "[data-ds-inbox-cards] [data-ds-edit=text]", "고쳐 적은 시험 글이다."):
        tab.click(ACT.format("apply"), name="고친 글로 저장", ms=1500)


def refuse_cards(tab: Tab) -> None:
    """아니요를 누르고 까닭을 적어 거절한 뒤 되돌린다."""
    visit(tab, f"{INBOX}&bin=content")
    tab.click(ACT.format("reject"))
    if write(tab, "[data-ds-inbox-cards] [data-ds-reject-note]", "시험으로 적은 까닭"):
        tab.click(ACT.format("reject-send"), ms=1500)
    tab.click(UNDO, ms=1800)
    tab.click(ACT.format("ask-unsure"), ms=1200)
    visit(tab, f"{INBOX}&bin=content", "되돌린 뒤 다시 열기")


def decide_cards(tab: Tab) -> None:
    """엇갈린 것에 맞는 말을 직접 적고, 하나는 보류한다."""
    visit(tab, f"{INBOX}&bin=decide")
    tab.click("[data-ds-inbox-cards] [data-ds-answer=direct]")
    if write(tab, "[data-ds-inbox-cards] [data-ds-answer-text=direct]", "직접 적은 맞는 말이다."):
        tab.click("[data-ds-inbox-cards] [data-ds-answer=direct-save]", ms=1500)
    tab.click(ACT.format("later"), ms=1500)


def rules(tab: Tab) -> None:
    """둘 가운데 하나를 고르고, 무리로 묶인 것을 모두 맞다고 한 뒤 되돌린다."""
    visit(tab, f"{INBOX}&bin=rules")
    tab.click(ACT.format("pick"), ms=1500)
    tab.click("[data-ds-group-act=no]", ms=900)
    visit(tab, f"{INBOX}&bin=rules", "다시 연 규칙")
    tab.click("[data-ds-group-act=yes]", ms=1800)
    tab.click(UNDO, ms=1800)


def bulk(tab: Tab) -> None:
    """간단한 제안을 한꺼번에 승인한다."""
    visit(tab, INBOX)
    tab.click("[data-ds-inbox-bulk]", ms=2500)
    tab.reload()


def learned(tab: Tab) -> None:
    """AI 가 배운 것을 고치고, 보았다고 하고, 되돌린다."""
    visit(tab, f"{PAGE}?tab=learned")
    tab.click("[data-learned-act=edit]")
    if write(tab, "[data-learned-editor] textarea", "배운 글을 고쳐 적었다."):
        tab.click("[data-learned-act=fix]", ms=1500)
    tab.click("[data-learned-act=seen]", ms=1300)
    tab.click("[data-learned-act=undo]", ms=700)
    tab.click("[data-learned-act=undo-sure]", ms=1500)


def recheck(tab: Tab) -> None:
    """연결을 그대로 두거나 끊고, 글이 아직 맞는지 답한다."""
    visit(tab, f"{PAGE}?tab=recheck")
    for target in ("[data-link-answer=keep]", "[data-recheck-ok]", "[data-link-answer=close]"):
        tab.click(target, ms=1300)


RUNS = [
    *runs(NEW_ADMIN, "phone", phone_look), *runs(NEW_ADMIN, "tablet", bins), *runs(NEW_ADMIN, "pc", bins, broken, releases),
    *runs(NEW_LEAD, "pc", lead_bins), *runs(NEW_ADMIN, "phone", phone_apply),
    *runs(NEW_ADMIN, "pc", refuse_cards, apply_cards, decide_cards, rules, bulk, learned, recheck),
    *runs(NEW_ADMIN, "phone", recheck)]
