"""찾기 · 지식 카드(새 화면)에서 하는 일."""
from __future__ import annotations

from tools.qa.behave.knowledge import LOOK, NEW_ADMIN, NEW_LEAD, PAGE, runs, visit, write
from tools.qa.behave.tab import Tab

__all__ = ["LOOK", "RUNS"]

SEARCH, CARD = f"{PAGE}?tab=search", f"{PAGE}/items/common/door"
BOX = "[data-ds-search-input]"


def words(tab: Tab) -> None:
    """찾는 말을 바꿔 가며 찾는다."""
    visit(tab, SEARCH)
    for word in ("문짝", "환불", "없는말", "<b>", ""):
        tab.visible(BOX).first.fill(word)
        tab.key("Enter", f"찾기 {word!r}", 1300, on=BOX)


def filters(tab: Tab) -> None:
    """유형 · 묶음 · 브랜드로 거르고 쪽을 넘긴다."""
    visit(tab, SEARCH)
    tab.click("[data-ds-page-next]", ms=1200)
    tab.click("[data-ds-page-prev]", ms=1200)
    tab.click("[data-ds-chip-toggle]")
    tab.click("[data-ds-type]", ms=1200)
    tab.click("[data-ds-search-all]", ms=1200)
    for kind in ("type", "layer", "brand"):
        tab.pick(f"[data-ds-filter={kind}]", 1, ms=1200)
        tab.pick(f"[data-ds-filter={kind}]", 0, ms=1200)


def preview(tab: Tab) -> None:
    """표를 내려받고, 줄을 짚어 옆 칸에서 미리 보고, 지식 카드로 들어갔다 돌아온다."""
    visit(tab, SEARCH)
    tab.download("[data-ds-export]", "내보내기")
    tab.click("[data-ds-row-key]", 1, ms=1200)
    tab.click("[data-ds-preview-step]", ms=1200)
    tab.click("[data-ds-search-body] a.f-strong", 2, "지식 카드로", 1500)
    tab.back()


def card(tab: Tab) -> None:
    """탭 셋을 오가고 이웃 그림에서 고른다."""
    visit(tab, CARD)
    for name in ("history", "neighbours"):
        tab.click(f"[data-ds-item-tab={name}]", ms=1300)
    for target in ("[data-brain-nb-select]", "[data-brain-nb-depth='2']", "[data-brain-nb-kind]", "[data-brain-nb-kind]"):
        tab.click(target, ms=1000)
    tab.click("[data-ds-item-tab=main]")
    tab.click("[data-ds-item-open=neighbours]", ms=1000)
    tab.reload()


def _propose(tab: Tab, kind: str) -> None:
    """제안 칸을 열어 까닭을 적고 보낸다. 까닭을 비우면 보내지 않는다."""
    tab.click(f"[data-brain-propose-open={kind}]", ms=1100)
    if kind == "propose_edit":
        write(tab, "[data-brain-propose-form] [name=text]", "시험으로 고쳐 적은 글이다.")
    tab.click("[data-brain-propose-submit]", name=f"{kind} 까닭 없이 보내기")
    write(tab, "[data-brain-propose-form] [name=reason]", "시험으로 적은 까닭")
    tab.click("[data-brain-propose-submit]", name=f"{kind} 보내기", ms=2000)


def propose(tab: Tab) -> None:
    """고치기 · 사용 중지 · 지우기를 제안한다."""
    for kind in ("propose_edit", "propose_retire", "propose_delete"):
        visit(tab, CARD, f"{kind} 열기 전")
        _propose(tab, kind)


def other_cards(tab: Tab) -> None:
    """사용을 끝낸 것 · 다른 묶음 · 없는 지식 · 보기 범위가 다른 것."""
    for path in ("common/rule/old", "cs/situation", "drawing/rule", "common/discount", "common/nothing"):
        visit(tab, f"{PAGE}/items/{path}", path)


RUNS = [
    *runs(NEW_ADMIN, "pc", words, filters, preview, card, propose, other_cards),
    *runs(NEW_ADMIN, "tablet", preview), *runs(NEW_ADMIN, "phone", filters), *runs(NEW_ADMIN, "phone", card),
    *runs(NEW_LEAD, "pc", words), *runs(NEW_LEAD, "pc", propose), *runs(NEW_LEAD, "pc", other_cards)]
