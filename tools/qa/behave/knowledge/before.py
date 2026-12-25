"""접목판을 끈 사람이 보는 옛 화면에서 하는 일과, 회사 지식을 못 여는 직원이 보는 화면."""
from __future__ import annotations

from tools.qa.behave.knowledge import LOOK, NEW_ADMIN, OLD_ADMIN, OLD_LEAD, PAGE, runs, visit, write
from tools.qa.behave.tab import Tab

__all__ = ["LOOK", "RUNS"]

CARD = f"{PAGE}/items/common/door"
MORE = ".brain-page .dropdown-toggle"


def tabs(tab: Tab) -> None:
    """위쪽 탭과 '더 보기' 안의 탭을 모두 연다."""
    visit(tab, PAGE)
    for name in ("search", "ask", "inbox"):
        tab.click(f"[data-brain-tab={name}]", ms=1300)
    hidden = tab.page.locator(".brain-page .dropdown-menu [data-brain-tab]")
    for name in [one.get_attribute("data-brain-tab") for one in hidden.all()]:
        tab.click(MORE, ms=400)
        tab.click(f"[data-brain-tab={name}]", ms=1500)


def inbox(tab: Tab) -> None:
    """상자를 열고 닫은 뒤, 첫 상자에서 예와 나중에를 누른다."""
    visit(tab, f"{PAGE}?tab=inbox")
    for nth in range(tab.visible("[data-brain-bin-open]").count()):
        tab.click("[data-brain-bin-open]", nth, ms=900)
        tab.click("[data-brain-bin-back]", ms=900)
    tab.click("[data-brain-bin-open]", ms=900)
    tab.click("[data-brain-act=later]", ms=1500)
    tab.click("[data-brain-act=apply]", ms=1500)
    tab.reload()


def search(tab: Tab) -> None:
    visit(tab, f"{PAGE}?tab=search")
    for word in ("문짝", "없는말"):
        tab.visible("[data-brain-search-input]").first.fill(word)
        tab.key("Enter", f"찾기 {word!r}", 1500, on="[data-brain-search-input]")


def table(tab: Tab) -> None:
    """지식 표를 거르고 쪽을 넘긴다."""
    visit(tab, f"{PAGE}?tab=table")
    tab.click("[data-brain-page-next]", ms=1200)
    tab.click("[data-brain-page-prev]", ms=1200)
    tab.pick("[data-brain-filter=type]", 1, ms=1200)
    tab.pick("[data-brain-filter=layer]", 1, ms=1200)


def recheck(tab: Tab) -> None:
    visit(tab, f"{PAGE}?tab=recheck")
    tab.click("[data-recheck-ok]", ms=1300)
    tab.reload()


def onto(tab: Tab) -> None:
    visit(tab, f"{PAGE}?tab=onto")
    tab.click("[data-onto-kind=type]", 1, ms=1200)
    for pane in ("props", "links", "examples"):
        tab.click(f"[data-onto-pane={pane}]", ms=900)
    tab.click("[data-onto-open-table]", ms=1300)


def card(tab: Tab) -> None:
    visit(tab, CARD)
    for name in ("history", "neighbours", "main"):
        tab.click(f"#brain-card-{name}-btn", ms=1300)
    tab.click("[data-brain-propose-open=propose_edit]", ms=1100)


def ask(tab: Tab) -> None:
    """옛 물어보기에서 묻고, 도움이 됐다고 답한다."""
    visit(tab, f"{PAGE}/ask")
    if write(tab, "[data-brain-ask-input]", "여닫이 문짝은 앞 공간이 얼마나 필요해?"):
        tab.click("[data-brain-ask-submit]", ms=2500)
        tab.click("[data-feedback=helpful]", ms=1200)


def shut(tab: Tab) -> None:
    """회사 지식을 못 여는 직원이 주소로 들어왔을 때."""
    for path in (PAGE, CARD, f"{PAGE}/requests/3", f"{PAGE}/ask"):
        visit(tab, path, path)


RUNS = [
    *runs(OLD_ADMIN, "pc", tabs, inbox, search, table, recheck, onto, card, ask),
    *runs(OLD_ADMIN, "phone", tabs), *runs(OLD_ADMIN, "tablet", card), *runs(OLD_LEAD, "pc", tabs),
    *runs("sales", "phone", ask), *runs("sales", "pc", ask, shut), *runs("staff", "pc", shut),
    *runs(NEW_ADMIN, "pc", shut)]
